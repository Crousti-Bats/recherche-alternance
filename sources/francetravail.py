"""
Source : API « Offres d'emploi v2 » de France Travail (francetravail.io).

Fonctionnement :
1. On échange client ID + client secret contre un jeton (OAuth2, valable ~25 min).
2. On cherche les offres en alternance, département par département, mot-clé par mot-clé.
"""
import html
import os
import re
import time

import requests

URL_JETON = "https://entreprise.francetravail.fr/connexion/oauth2/access_token?realm=%2Fpartenaire"
URL_RECHERCHE = "https://api.francetravail.io/partenaire/offresdemploi/v2/offres/search"


def _obtenir_jeton(client_id, client_secret):
    reponse = requests.post(
        URL_JETON,
        data={
            "grant_type": "client_credentials",
            "client_id": client_id,
            "client_secret": client_secret,
            "scope": "api_offresdemploiv2 o2dsoffre",
        },
        timeout=30,
    )
    reponse.raise_for_status()
    return reponse.json()["access_token"]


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
    """Transforme une offre France Travail en offre au format commun du robot."""
    entreprise = brut.get("entreprise") or {}
    lieu = brut.get("lieuTravail") or {}
    origine = brut.get("origineOffre") or {}
    return {
        "id": f"ft-{brut['id']}",
        "source": "France Travail",
        "titre": brut.get("intitule", ""),
        "entreprise": entreprise.get("nom") or "Entreprise non précisée",
        "description_entreprise": entreprise.get("description", ""),
        "ville": lieu.get("libelle", ""),
        "description": brut.get("description", ""),
        "url": origine.get("urlOrigine")
        or f"https://candidat.francetravail.fr/offres/recherche/detail/{brut['id']}",
        "date_publication": (brut.get("dateCreation") or "")[:10],
        "date_debut": None,  # France Travail ne donne pas de date de début structurée
        "naf_code": brut.get("codeNAF") or "",
        "naf_libelle": brut.get("secteurActiviteLibelle") or "",
        "contrat": brut.get("typeContratLibelle") or brut.get("natureContrat") or "",
    }


def chercher(villes, mots_cles):
    client_id = os.getenv("FRANCE_TRAVAIL_CLIENT_ID")
    client_secret = os.getenv("FRANCE_TRAVAIL_CLIENT_SECRET")
    if not client_id or not client_secret:
        print("  [France Travail] clés absentes, source ignorée.")
        return []

    jeton = _obtenir_jeton(client_id, client_secret)
    entetes = {"Authorization": f"Bearer {jeton}", "Accept": "application/json"}

    offres = {}
    departements = sorted({d for v in villes.values() for d in v["departements"]})
    for mot in mots_cles:
        # L'API accepte jusqu'à 5 départements par requête.
        for i in range(0, len(departements), 5):
            params = {
                "motsCles": mot,
                "departement": ",".join(departements[i : i + 5]),
                "alternance": "true",
                "range": "0-149",
            }
            reponse = requests.get(URL_RECHERCHE, headers=entetes, params=params, timeout=30)
            time.sleep(0.2)  # l'API limite à quelques appels par seconde
            if reponse.status_code == 204:  # aucun résultat
                continue
            if reponse.status_code not in (200, 206):
                print(f"  [France Travail] erreur {reponse.status_code} pour « {mot} »")
                continue
            for brut in reponse.json().get("resultats", []):
                offre = _convertir(brut)
                offres[offre["id"]] = offre

    print(f"  [France Travail] {len(offres)} offres récupérées")
    return list(offres.values())
