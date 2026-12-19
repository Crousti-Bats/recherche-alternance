"""
Source : API de La Bonne Alternance (api.apprentissage.beta.gouv.fr).

C'est le service de l'État dédié à l'alternance. Il regroupe les offres déposées
directement par les entreprises et celles de nombreux sites partenaires.

On cherche autour de chaque ville (rayon en km) pour une liste de codes métier ROME.
"""
import html
import os
import re

import requests

URL_RECHERCHE = "https://api.apprentissage.beta.gouv.fr/api/job/v1/search"


def _convertir(brut):
    return _nettoyer(_convertir_brut(brut))


def _nettoyer(offre):
    """Remplace les « &amp; » par « & » et retire les balises HTML des textes."""
    for champ in ("titre", "entreprise", "description", "description_entreprise"):
        texte = html.unescape(offre[champ] or "")
        texte = re.sub(r"<[^>]+>", " ", texte)          # retire les balises <p>, <li>…
        offre[champ] = re.sub(r"\s+", " ", texte).strip()  # espaces multiples -> un seul
    return offre


def _convertir_brut(brut):
    """Transforme une offre La Bonne Alternance en offre au format commun du robot."""
    ident = brut.get("identifier") or {}
    lieu = brut.get("workplace") or {}
    offre = brut.get("offer") or {}
    contrat = brut.get("contract") or {}
    postuler = brut.get("apply") or {}
    naf = (lieu.get("domain") or {}).get("naf") or {}
    adresse = (lieu.get("location") or {}).get("address") or ""
    publication = offre.get("publication") or {}
    partenaire = ident.get("partner_label") or "La Bonne Alternance"

    return {
        "id": f"lba-{ident.get('id') or ident.get('partner_job_id')}",
        "source": f"La Bonne Alternance ({partenaire})",
        "titre": offre.get("title", ""),
        "entreprise": lieu.get("brand") or lieu.get("name") or lieu.get("legal_name") or "Entreprise non précisée",
        "description_entreprise": lieu.get("description") or "",
        "ville": adresse,
        "description": " ".join(
            filter(None, [offre.get("description"), " ".join(offre.get("desired_skills") or [])])
        ),
        "url": brut.get("lba_url") or postuler.get("url") or "https://labonnealternance.apprentissage.beta.gouv.fr",
        "date_publication": (publication.get("creation") or "")[:10],
        "date_debut": (contrat.get("start") or "")[:10] or None,
        "naf_code": naf.get("code") or "",
        "naf_libelle": naf.get("label") or "",
        "contrat": ", ".join(contrat.get("type") or []),
        # Niveau européen : 6 = Bac+3, 7 = Bac+5, 8 = doctorat
        "niveau": {"7": "bac+5", "8": "bac+5", "6": "bac+3"}.get(str((offre.get("target_diploma") or {}).get("european"))),
    }


def chercher(villes, codes_rome, rayon_km):
    cle = os.getenv("LBA_API_KEY")
    if not cle:
        print("  [La Bonne Alternance] clé absente, source ignorée.")
        return []

    entetes = {"Authorization": f"Bearer {cle}", "Accept": "application/json"}
    offres = {}
    for nom, ville in villes.items():
        params = {
            "latitude": ville["lat"],
            "longitude": ville["lon"],
            "radius": rayon_km,
            "romes": ",".join(codes_rome),
        }
        reponse = requests.get(URL_RECHERCHE, headers=entetes, params=params, timeout=60)
        if reponse.status_code != 200:
            print(f"  [La Bonne Alternance] erreur {reponse.status_code} pour {nom} : {reponse.text[:200]}")
            continue
        # « jobs » = vraies offres. On ignore « recruiters » (entreprises sans offre publiée).
        for brut in reponse.json().get("jobs", []):
            offre = _convertir(brut)
            offres[offre["id"]] = offre

    print(f"  [La Bonne Alternance] {len(offres)} offres récupérées")
    return list(offres.values())
