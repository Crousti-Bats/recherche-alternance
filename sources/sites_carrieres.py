"""
Source : sites carrières des entreprises (Thales, Orange, Société Générale…).

Méthode respectueuse, la même que celle des moteurs de recherche :
1. On lit le plan du site (sitemap), un fichier publié exprès pour les robots.
2. On garde les liens d'offres dont l'adresse contient un mot intéressant
   (alternance, sécurité, réseau…).
3. On ouvre seulement ces pages, une par une, et on lit la fiche structurée
   « JobPosting » (le format que Google lit pour Google Jobs).
4. On ne garde que les alternances situées en France.

Les pages déjà examinées sont mémorisées (data/pages_vues.json) pour ne
jamais les recharger : quelques requêtes par passage seulement.
"""
import html
import json
import re
import time
import zlib
from pathlib import Path
from urllib.parse import urlparse

import requests

from filtres import MOTS_ALTERNANCE

ENTETES = {"User-Agent": "Mozilla/5.0 (compatible; veille-alternance-perso; usage personnel)"}
FICHIER_VUES = Path(__file__).parent.parent / "data" / "pages_vues.json"
MAX_PAGES_PAR_SITE = 40   # pages d'offres ouvertes au maximum par site et par passage
PAUSE = 1.0               # secondes entre deux pages, pour ne pas surcharger les sites
TAILLE_MAX = 20 * 1024 * 1024  # sécurité : on ne télécharge jamais plus de 20 Mo par fichier

# Mots cherchés dans l'ADRESSE des offres (avant de les ouvrir).
MOTS_URL = re.compile(
    r"altern|apprenti|apprentice|work-?study|"
    r"cyber|secur|soc-|reseau|network|syst|infra|cloud|admin|devops|it-",
    re.I,
)
# Une offre n'est gardée que si elle parle d'alternance.
# (La règle MOTS_ALTERNANCE est définie une seule fois, dans filtres.py.)


def _telecharger(url):
    """Télécharge une page en limitant sa taille (protection contre un fichier
    géant ou une « bombe » gzip qui remplirait la mémoire)."""
    with requests.get(url, headers=ENTETES, timeout=40, stream=True) as reponse:
        reponse.raise_for_status()
        contenu = bytearray()
        for morceau in reponse.iter_content(64 * 1024):
            contenu += morceau
            if len(contenu) > TAILLE_MAX:
                raise ValueError("fichier trop gros")
    if url.endswith(".gz"):
        decompresseur = zlib.decompressobj(16 + zlib.MAX_WBITS)  # 16+ = format gzip
        contenu = decompresseur.decompress(contenu, TAILLE_MAX)
        if decompresseur.unconsumed_tail:
            raise ValueError("fichier décompressé trop gros")
    return bytes(contenu).decode("utf-8", "ignore")


def _meme_site(lien, reference):
    """Sécurité : un plan de site ne doit nous envoyer que vers son propre site, en https."""
    u = urlparse(lien)
    return u.scheme == "https" and u.netloc == urlparse(reference).netloc


def _liens_du_plan(url, profondeur=0):
    """Toutes les adresses d'un plan de site (suit les sous-plans)."""
    texte = _telecharger(url)
    liens = [html.unescape(l) for l in re.findall(r"<loc>\s*([^<\s]+)", texte)]
    liens = [l for l in liens if _meme_site(l, url)]
    if "<sitemapindex" in texte and profondeur < 2:
        tous = []
        for sous_plan in liens:
            tous += _liens_du_plan(sous_plan, profondeur + 1)
        return tous
    return liens


def _fiche_jobposting(page):
    """Extrait la fiche « JobPosting » (JSON-LD) d'une page d'offre."""
    for bloc in re.findall(r"<script[^>]*ld\+json[^>]*>(.*?)</script>", page, re.S):
        try:
            donnees = json.loads(bloc.strip())
        except json.JSONDecodeError:
            continue
        for element in donnees if isinstance(donnees, list) else [donnees]:
            if isinstance(element, dict) and element.get("@type") == "JobPosting":
                return element
    return None


def _adresse(fiche):
    lieux = fiche.get("jobLocation") or {}
    lieu = (lieux[0] if isinstance(lieux, list) and lieux else lieux) or {}
    return lieu.get("address") or {}


def _convertir(site, url, fiche):
    adresse = _adresse(fiche)
    contrat = fiche.get("employmentType") or ""
    if isinstance(contrat, list):
        contrat = ", ".join(contrat)
    texte_desc = re.sub(r"<[^>]+>", " ", html.unescape(fiche.get("description") or ""))
    return {
        "id": "site-" + re.sub(r"\W+", "-", url.split("//", 1)[-1])[:150],
        "source": f"Site carrières {site['nom']}",
        "titre": html.unescape(fiche.get("title") or ""),
        "entreprise": (fiche.get("hiringOrganization") or {}).get("name") or site["nom"],
        "description_entreprise": "",
        "ville": " ".join(filter(None, [adresse.get("postalCode"), adresse.get("addressLocality")])),
        "pays": adresse.get("addressCountry") or "",
        "description": re.sub(r"\s+", " ", texte_desc).strip(),
        "url": url,
        "date_publication": (fiche.get("datePosted") or "")[:10].replace("/", "-"),
        "date_debut": None,
        "naf_code": "",       # une entreprise sur son propre site n'est pas une école
        "naf_libelle": "",
        "contrat": contrat,
    }


def _en_france(offre):
    pays = offre["pays"]
    if isinstance(pays, dict):
        pays = pays.get("name", "")
    return str(pays).strip().lower() in ("", "fr", "fra", "france")


def _dans_mes_villes(offre, villes):
    """Garde l'offre si son code postal est dans un des départements, ou si la ville est citée."""
    departements = {d for v in villes.values() for d in v["departements"]}
    cp = re.search(r"\b(\d{5})\b", offre["ville"])
    if cp:
        return cp.group(1)[:2] in departements
    lieu = offre["ville"].lower()
    return any(nom.lower() in lieu for nom in villes) or "défense" in lieu or "sophia" in lieu


def chercher(sites, villes):
    vues = set(json.loads(FICHIER_VUES.read_text(encoding="utf-8"))) if FICHIER_VUES.exists() else set()
    offres = []

    for site in sites:
        try:
            liens = [l for plan in site["plans"] for l in _liens_du_plan(plan)]
        except Exception as erreur:
            print(f"  [{site['nom']}] plan du site illisible : {erreur}")
            continue
        candidats = [
            l for l in liens
            if re.search(site["motif_offre"], l) and MOTS_URL.search(l.rsplit("/", 1)[-1]) and l not in vues
        ]
        # Les adresses qui parlent déjà d'alternance passent en premier.
        candidats.sort(key=lambda l: not MOTS_ALTERNANCE.search(l.rsplit("/", 1)[-1]))
        trouvees = 0
        for url in candidats[:MAX_PAGES_PAR_SITE]:
            time.sleep(PAUSE)
            try:
                fiche = _fiche_jobposting(_telecharger(url))
            except Exception:
                continue  # page en erreur : on réessaiera au prochain passage
            vues.add(url)
            if not fiche:
                continue
            offre = _convertir(site, url, fiche)
            texte = " ".join([offre["titre"], offre["contrat"], offre["description"][:1500]])
            if MOTS_ALTERNANCE.search(texte) and _en_france(offre) and _dans_mes_villes(offre, villes):
                offres.append(offre)
                trouvees += 1
        reste = max(len(candidats) - MAX_PAGES_PAR_SITE, 0)
        print(f"  [{site['nom']}] {len(liens)} pages, {len(candidats)} à examiner"
              f"{f' ({reste} au prochain passage)' if reste else ''}, {trouvees} alternances")

    FICHIER_VUES.parent.mkdir(exist_ok=True)
    FICHIER_VUES.write_text(json.dumps(sorted(vues), ensure_ascii=False, indent=0), encoding="utf-8")
    return offres
