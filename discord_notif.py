"""
Envoi des nouvelles offres dans un salon Discord, via un webhook.
Un webhook = une URL secrète : quiconque la connaît peut poster dans ton salon.
Elle se met donc dans le fichier .env (jamais dans le code).
"""
import os
import time

import requests

import config


def _couleur(note):
    if note >= 5:
        return 0x2ECC71  # vert : très pertinente
    if note >= 2.5:
        return 0xF1C40F  # jaune : intéressante
    return 0x95A5A6      # gris : à regarder


def _lien_web(url):
    """N'accepte que les liens http(s) : Discord refuse les autres et tout l'envoi échouerait."""
    url = str(url or "")
    return url if url.startswith(("https://", "http://")) else None


def _embed(offre):
    champs = [
        {"name": "Entreprise", "value": offre["entreprise"][:100], "inline": True},
        {"name": "Lieu", "value": (offre["ville"] or "?")[:100], "inline": True},
        {"name": "Note", "value": f"**{offre['note']}/10**", "inline": True},
    ]
    if offre["mots_trouves"]:
        champs.append({"name": "Mots-clés", "value": ", ".join(offre["mots_trouves"][:12])[:1000]})
    if offre.get("date_debut"):
        champs.append({"name": "Début", "value": offre["date_debut"], "inline": True})
    if offre.get("alerte_ecole"):
        champs.append({"name": "⚠️ Peut-être une école", "value": "; ".join(offre["alerte_ecole"])[:1000]})

    return {
        "title": offre["titre"][:250] or "Offre sans titre",
        "url": _lien_web(offre["url"]),
        "description": (offre["description"] or "")[:300] + "…",
        "color": _couleur(offre["note"]),
        "fields": champs,
        "footer": {"text": f"{offre['source']} · publiée le {offre['date_publication'] or '?'}"},
    }


def _poster(url, contenu):
    # Personne n'est jamais notifié (@everyone, @here…), même si une offre contient ce texte.
    contenu["allowed_mentions"] = {"parse": []}
    for _ in range(3):
        reponse = requests.post(url, json=contenu, timeout=30)
        if reponse.status_code == 429:  # trop de messages : Discord dit combien attendre
            time.sleep(min(float(reponse.headers.get("Retry-After", 2)), 30))
            continue
        reponse.raise_for_status()
        return
    reponse.raise_for_status()  # toujours bloqué après 3 essais : c'est un échec, pas un succès


def envoyer(nouvelles_offres):
    url = os.getenv("DISCORD_WEBHOOK_URL")
    if not url:
        print("  [Discord] webhook absent, rien n'est envoyé.")
        return
    if not nouvelles_offres:
        return

    offres = sorted(nouvelles_offres, key=lambda o: o["score"], reverse=True)
    a_envoyer = offres[: config.MAX_MESSAGES_PAR_PASSAGE]
    reste = len(offres) - len(a_envoyer)

    # Sécurité : en cas d'erreur, on n'affiche JAMAIS le message brut de « requests ».
    # Il contient l'adresse du webhook (= le mot de passe du salon), et les journaux
    # GitHub Actions d'un dépôt public sont visibles par tout le monde.
    try:
        # Discord accepte jusqu'à 10 « embeds » par message.
        for i in range(0, len(a_envoyer), 10):
            _poster(url, {"embeds": [_embed(o) for o in a_envoyer[i : i + 10]]})
            time.sleep(1)
        if reste > 0:
            _poster(url, {"content": f"… et **{reste}** autres nouvelles offres moins bien notées (voir le site)."})
    except requests.HTTPError as erreur:
        print(f"  [Discord] échec : erreur HTTP {erreur.response.status_code}")
        return
    except requests.RequestException as erreur:
        print(f"  [Discord] échec : {type(erreur).__name__} (détails masqués)")
        return
    print(f"  [Discord] {len(a_envoyer)} offres envoyées")


def alerte(message, silencieux=False):
    """Envoie un court message (panne Apify, passage du jour). Ne plante jamais le robot.
    silencieux=True : le message s'affiche dans le salon, mais sans notification.
    Renvoie True si Discord l'a bien reçu."""
    url = os.getenv("DISCORD_WEBHOOK_URL")
    if not url:
        return False
    contenu = {"content": message[:1900]}
    if silencieux:
        contenu["flags"] = 4096  # option « message silencieux » de Discord
    try:
        _poster(url, contenu)
    except requests.RequestException as erreur:
        print(f"  [Discord] message non envoyé : {type(erreur).__name__}")
        return False
    return True
