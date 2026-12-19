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
        "url": offre["url"],
        "description": (offre["description"] or "")[:300] + "…",
        "color": _couleur(offre["note"]),
        "fields": champs,
        "footer": {"text": f"{offre['source']} · publiée le {offre['date_publication'] or '?'}"},
    }


def _poster(url, contenu):
    for _ in range(3):
        reponse = requests.post(url, json=contenu, timeout=30)
        if reponse.status_code == 429:  # trop de messages : Discord dit combien attendre
            time.sleep(reponse.json().get("retry_after", 2))
            continue
        reponse.raise_for_status()
        return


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

    # Discord accepte jusqu'à 10 « embeds » par message.
    for i in range(0, len(a_envoyer), 10):
        _poster(url, {"embeds": [_embed(o) for o in a_envoyer[i : i + 10]]})
        time.sleep(1)

    if reste > 0:
        _poster(url, {"content": f"… et **{reste}** autres nouvelles offres moins bien notées (voir le site)."})
    print(f"  [Discord] {len(a_envoyer)} offres envoyées")
