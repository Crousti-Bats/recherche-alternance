"""
Source : LinkedIn, Indeed, Welcome to the Jungle et HelloWork via Apify (apify.com).

Apify fait tourner des robots (« actors ») qui récupèrent les offres publiques de
ces sites. On les lance avec ta clé APIFY_TOKEN et on récupère leurs résultats.

Garde-fous :
  - aucun compte LinkedIn n'est utilisé (offres publiques uniquement) ;
  - une seule recherche par site, pour toute la France, sur les dernières 24 h (LinkedIn, HelloWork)
    ou 3 jours (Indeed, WTTJ) ; 7 jours pour LinkedIn et HelloWork après un retard ;
  - nombre d'offres plafonné par site : le tout tient dans le crédit gratuit
    d'Apify (5 $/mois) si le robot lance Apify une fois par jour.
"""
import json
import os
import re
from datetime import date, datetime, timedelta, timezone
from html import unescape
from pathlib import Path

import requests

from filtres import MOTS_ALTERNANCE

URL_LANCER = "https://api.apify.com/v2/acts/{acteur}/run-sync-get-dataset-items"
URL_LIMITES = "https://api.apify.com/v2/users/me/limits"

# --- Budget : on ne doit JAMAIS dépasser les 5 $ mensuels gratuits -------------
BUDGET_MENSUEL_MAX = 4.50   # au-delà, Apify est sauté jusqu'au mois suivant (marge de 0,50 $)
PLAFOND_PAR_ROBOT = 0.10    # dépense maximale d'un robot par passage, imposée par Apify
MAX_ESSAIS_PAR_JOUR = 3     # un robot qui échoue est relancé au passage suivant, 3 fois max par jour

# Suivi du jour : quels robots ont RÉUSSI, combien d'essais pour chacun.
# Le robot tourne toutes les 2 h : un site en échec est donc retenté 2 h plus tard.
FICHIER_SUIVI = Path(__file__).parent.parent / "data" / "apify_suivi.json"


# Au-delà de ce délai depuis le dernier succès, une recherche « 24 h » laisserait un trou.
DELAI_RATTRAPAGE = timedelta(hours=25)


def _entree(recherche, suivi):
    """Paramètres du robot. Si son dernier succès est trop ancien (passage GitHub sauté,
    robot en échec la veille…), on élargit la recherche pour ne rater aucune offre."""
    dernier = suivi["derniers_succes"].get(recherche["site"])
    en_retard = not dernier or datetime.now(timezone.utc) - datetime.fromisoformat(dernier) > DELAI_RATTRAPAGE
    if en_retard and "rattrapage" in recherche:
        print(f"  [{recherche['site']}] dernier succès trop ancien : recherche élargie à 7 jours")
        return {**recherche["entree"], **recherche["rattrapage"]}
    return recherche["entree"]


def _lire_suivi():
    """Suivi du jour ; remis à zéro automatiquement quand on change de jour."""
    aujourdhui = date.today().isoformat()
    suivi = json.loads(FICHIER_SUIVI.read_text(encoding="utf-8")) if FICHIER_SUIVI.exists() else {}
    if suivi.get("date") != aujourdhui:
        # Les heures des derniers succès, elles, sont gardées d'un jour à l'autre.
        suivi = {"date": aujourdhui, "reussis": [], "essais": {}, "alertes": [],
                 "derniers_succes": suivi.get("derniers_succes", {})}
    suivi.setdefault("derniers_succes", {})
    return suivi


def _ecrire_suivi(suivi):
    FICHIER_SUIVI.write_text(json.dumps(suivi, ensure_ascii=False, indent=2), encoding="utf-8")


def a_faire_aujourdhui(forcer=False):
    """Les robots qui n'ont pas encore réussi aujourd'hui et qui ont encore des essais."""
    suivi = _lire_suivi()
    if forcer:
        return [r["site"] for r in RECHERCHES]
    return [
        r["site"] for r in RECHERCHES
        if r["site"] not in suivi["reussis"] and suivi["essais"].get(r["site"], 0) < MAX_ESSAIS_PAR_JOUR
    ]


def nouveaux_echecs_definitifs():
    """Sites qui ont épuisé leurs essais aujourd'hui sans réussir, pas encore signalés.
    (main.py les signale une seule fois sur Discord.)"""
    suivi = _lire_suivi()
    echecs = [
        r["site"] for r in RECHERCHES
        if r["site"] not in suivi["reussis"]
        and suivi["essais"].get(r["site"], 0) >= MAX_ESSAIS_PAR_JOUR
        and r["site"] not in suivi["alertes"]
    ]
    if echecs:
        suivi["alertes"] += echecs
        _ecrire_suivi(suivi)
    return echecs

# Une recherche par site. « max » = nombre maximum d'offres payées par passage.
RECHERCHES = [
    {
        "site": "LinkedIn",
        "acteur": "valig~linkedin-jobs-scraper",
        "entree": {
            "keywords": "alternance AND (réseau OR système OR cybersécurité OR sécurité OR SOC OR infrastructure OR cloud)",
            "location": "France",
            "datePosted": "r86400",   # dernières 24 h
            "limit": 100,
        },
        # Rattrapage après un retard (LinkedIn ne propose que 24 h ou 7 jours).
        # 200 offres x 0,0004 $ = 0,08 $ : sous le plafond de 0,10 $.
        "rattrapage": {"datePosted": "r604800", "limit": 200},
    },
    {
        "site": "Indeed",
        "acteur": "valig~indeed-jobs-scraper",
        "entree": {
            "country": "fr",
            "title": "alternance (réseau OR système OR cybersécurité OR sécurité OR SOC OR infrastructure)",
            "location": "France",
            "datePosted": "3",        # 3 jours
            "limit": 250,
        },
    },
    {
        "site": "Welcome to the Jungle",
        "acteur": "bebity~welcome-to-the-jungle-jobs-scraper",
        "entree": {
            "action": "get-jobs",
            "query": "informatique",
            "countryCode": "FR",
            "postedWithinDays": 3,
            "contractType": ["APPRENTICESHIP"],
            "includeDetails": True,
            "maxItems": 50,
        },
    },
    {
        "site": "HelloWork",
        "acteur": "blackfalcondata~hellowork-scraper",
        "entree": {
            "query": "alternance informatique",
            "country": "FR",
            "daysPosted": "1",
            "maxResults": 50,
            "maxPages": 3,
            "includeDetails": True,
        },
        # HelloWork : 24 h ou 7 jours. 80 offres x 0,001 $ = 0,09 $ : sous le plafond.
        "rattrapage": {"daysPosted": "7", "maxResults": 80, "maxPages": 5},
    },
]


def _texte(valeur):
    texte = re.sub(r"<[^>]+>", " ", unescape(str(valeur or "")))
    return re.sub(r"\s+", " ", texte).strip()


# Chaque robot nomme ses champs à sa façon : une fonction de lecture par site.
# Chacune renvoie (identifiant, titre, entreprise, lieu, description, url, date, contrat).
def _lire_linkedin(b):
    return (b.get("id"), b.get("title"), b.get("companyName"), b.get("location"),
            b.get("description"), b.get("url"), b.get("postedDate"), b.get("contractType"))


def _lire_indeed(b):
    lieu = b.get("location") or {}
    return (b.get("key"), b.get("title"), (b.get("employer") or {}).get("name"),
            f"{lieu.get('postalCode', '')} {lieu.get('city', '')}",
            (b.get("description") or {}).get("text"), b.get("url") or b.get("jobUrl"),
            b.get("datePublished"), ", ".join((b.get("jobTypes") or {}).values()))


def _lire_wttj(b):
    url = b.get("publicUrl") or ""
    organisation = b.get("organization") or {}
    bureau = b.get("office") or {}
    # La ville est à la fin de l'adresse : …/jobs/intitule_paris
    ville_url = url.rsplit("_", 1)[-1].replace("-", " ") if "_" in url else ""
    return (b.get("reference") or b.get("objectID"), b.get("name"),
            organisation.get("name") or organisation.get("slug", "").replace("-", " ").title(),
            " ".join(filter(None, [bureau.get("city"), ville_url, bureau.get("state")])),
            b.get("description") or b.get("profile") or "", url, b.get("published_at"),
            b.get("contract_type"))


def _lire_hellowork(b):
    return (b.get("jobId") or b.get("jobKey"), b.get("title"), b.get("company"),
            f"{b.get('locationPostalCode') or ''} {b.get('location') or ''}",
            b.get("descriptionText") or b.get("description"), b.get("canonicalUrl") or b.get("sourceUrl"),
            b.get("postedAt"), b.get("contractType"))


# Niveaux d'études indiqués par HelloWork (educationLevel) et WTTJ (education_level)
NIVEAUX = {"postgraduate degree": "bac+5", "bac_5": "bac+5", "bac_4": "bac+3",
           "bachelor degree": "bac+3", "bac_3": "bac+3"}


LECTEURS = {"LinkedIn": _lire_linkedin, "Indeed": _lire_indeed,
            "Welcome to the Jungle": _lire_wttj, "HelloWork": _lire_hellowork}


def _convertir(site, brut):
    identifiant, titre, entreprise, lieu, description, url, date_pub, contrat = LECTEURS[site](brut)
    return {
        "id": f"apify-{site.lower().replace(' ', '')}-{identifiant or url}"[:160],
        "source": f"{site} (Apify)",
        "titre": _texte(titre),
        "entreprise": _texte(entreprise) or "?",
        "description_entreprise": "",
        "ville": _texte(lieu),
        "description": _texte(description),
        "url": url or "",
        "date_publication": str(date_pub or "")[:10],
        "date_debut": None,
        "naf_code": "",
        "naf_libelle": "",
        "contrat": _texte(contrat),
        "niveau": NIVEAUX.get(str(brut.get("educationLevel") or brut.get("education_level") or "").lower()),
    }


def consommation_du_mois(cle):
    """Renvoie ce qui a déjà été dépensé ce mois-ci sur Apify, en dollars."""
    reponse = requests.get(URL_LIMITES, headers={"Authorization": f"Bearer {cle}"}, timeout=30)
    reponse.raise_for_status()
    return reponse.json()["data"]["current"]["monthlyUsageUsd"]


def lancer(recherche, cle, plafond_usd):
    """Lance un robot Apify et attend ses résultats (5 minutes maximum).
    maxTotalChargeUsd : Apify arrête le robot avant qu'il ne dépasse ce montant."""
    reponse = requests.post(
        URL_LANCER.format(acteur=recherche["acteur"]),
        headers={"Authorization": f"Bearer {cle}"},
        params={"timeout": 300, "maxTotalChargeUsd": round(plafond_usd, 3)},
        json=recherche["entree"],
        timeout=330,
    )
    reponse.raise_for_status()
    return reponse.json()


def chercher(villes, forcer=False):
    """Lance les robots Apify qui n'ont pas encore réussi aujourd'hui.
    forcer=True (option --apify) : les relance tous, même ceux déjà réussis."""
    sites = a_faire_aujourdhui(forcer)
    if not sites:
        print("  [Apify] tous les robots ont déjà réussi aujourd'hui (ou épuisé leurs essais).")
        return []
    cle = os.getenv("APIFY_TOKEN")
    if not cle:
        print("  [Apify] clé absente, source ignorée.")
        return []

    departements = {d for v in villes.values() for d in v["departements"]}
    noms_villes = [n.lower() for n in villes] + ["défense", "sophia", "boulogne", "nanterre", "villeurbanne", "ile de france", "île-de-france", "ile-de-france"]

    def dans_mes_villes(offre):
        lieu = offre["ville"].lower()
        cp = re.search(r"\b(\d{5})\b", lieu) or re.search(r"\((\d{2})\)", lieu)
        if cp:
            return cp.group(1)[:2] in departements
        return any(n in lieu for n in noms_villes)

    # Verrou n°1 : si le budget du mois est presque atteint, on ne lance rien.
    try:
        depense = consommation_du_mois(cle)
    except Exception as erreur:
        print(f"  [Apify] consommation illisible ({erreur}) : Apify sauté par prudence.")
        return []
    reste = BUDGET_MENSUEL_MAX - depense
    print(f"  [Apify] dépensé ce mois-ci : {depense:.2f} $ / limite {BUDGET_MENSUEL_MAX:.2f} $")
    if reste < PLAFOND_PAR_ROBOT:
        print("  [Apify] budget du mois atteint : Apify sauté jusqu'au mois prochain.")
        return []

    suivi = _lire_suivi()
    offres = []
    for recherche in RECHERCHES:
        site = recherche["site"]
        if site not in sites:
            continue
        # Verrou n°2 : chaque robot a un plafond de dépense, retiré du budget restant.
        plafond = min(PLAFOND_PAR_ROBOT, reste)
        if plafond < 0.02:
            print(f"  [{recherche['site']}] budget restant insuffisant, sauté.")
            continue
        reste -= plafond
        # L'essai est compté AVANT le lancement : même si tout plante, on ne dépassera
        # jamais MAX_ESSAIS_PAR_JOUR lancements (donc jamais plus de 0,30 $ par site et par jour).
        suivi["essais"][site] = suivi["essais"].get(site, 0) + 1
        _ecrire_suivi(suivi)
        essai = f"essai {suivi['essais'][site]}/{MAX_ESSAIS_PAR_JOUR}"
        suite = ("nouvel essai au prochain passage" if suivi["essais"][site] < MAX_ESSAIS_PAR_JOUR
                 else "plus d'essai aujourd'hui, on réessaiera demain")
        try:
            resultats = lancer({**recherche, "entree": _entree(recherche, suivi)}, cle, plafond)
        except Exception as erreur:
            print(f"  [{site}] échec Apify ({essai}) : {erreur} -> {suite}")
            continue
        # 0 résultat = le robot a sans doute été bloqué par le site : on réessaiera.
        if not resultats:
            print(f"  [{site}] 0 offre reçue ({essai}) : sans doute bloqué -> {suite}")
            continue
        if site not in suivi["reussis"]:
            suivi["reussis"].append(site)
        suivi["derniers_succes"][site] = datetime.now(timezone.utc).isoformat(timespec="seconds")
        _ecrire_suivi(suivi)
        gardees = [
            o for o in (_convertir(recherche["site"], r) for r in resultats)
            if o["titre"] and o["url"] and dans_mes_villes(o)
            and MOTS_ALTERNANCE.search(" ".join([o["titre"], o["contrat"], o["description"][:2000]]))
        ]
        offres += gardees
        print(f"  [{recherche['site']}] {len(resultats)} offres reçues, {len(gardees)} dans tes villes")
    return offres
