"""
Point d'entrée du robot.

    python main.py              -> cherche, filtre, envoie les nouveautés sur Discord
    python main.py --sans-discord -> pareil, sans rien envoyer (pour tester)

Les résultats sont enregistrés dans data/ :
  - offres.json   : les offres retenues (servira au site)
  - ecartees.json : les offres écartées comme « école », pour vérifier le filtre
"""
import json
import sys
from datetime import date
from pathlib import Path

from dotenv import load_dotenv

import config
import discord_notif
import filtres
from sources import alertes_email, apify, francetravail, labonnealternance, sites_carrieres

DOSSIER_DATA = Path(__file__).parent / "data"
FICHIER_OFFRES = DOSSIER_DATA / "offres.json"
FICHIER_ECARTEES = DOSSIER_DATA / "ecartees.json"
FICHIER_MESSAGE_DU_JOUR = DOSSIER_DATA / "message_du_jour.txt"  # date du dernier envoi


def charger(fichier):
    if fichier.exists():
        return json.loads(fichier.read_text(encoding="utf-8"))
    return {}


def sauver(fichier, donnees):
    DOSSIER_DATA.mkdir(exist_ok=True)
    fichier.write_text(json.dumps(donnees, ensure_ascii=False, indent=2), encoding="utf-8")


def chercher_apify():
    """Apify est payant. Chaque robot (LinkedIn, Indeed…) doit RÉUSSIR une fois par
    jour : s'il échoue, il est relancé au passage suivant (3 essais max par jour).
    Le suivi est dans data/apify_suivi.json. --apify force un lancement complet."""
    offres = apify.chercher(config.VILLES, forcer="--apify" in sys.argv)
    echecs = apify.nouveaux_echecs_definitifs()
    if echecs:
        discord_notif.alerte(
            f"⚠️ Apify : {', '.join(echecs)} a échoué {apify.MAX_ESSAIS_PAR_JOUR} fois aujourd'hui. "
            "Nouvel essai demain. Si ça se répète, regarde les journaux GitHub Actions."
        )
    return offres


def recuperer_toutes_les_offres():
    offres = []
    for nom, appel in [
        ("France Travail", lambda: francetravail.chercher(config.VILLES, config.MOTS_CLES_RECHERCHE)),
        ("La Bonne Alternance", lambda: labonnealternance.chercher(config.VILLES, config.CODES_ROME, config.RAYON_KM)),
        ("Sites carrières", lambda: sites_carrieres.chercher(config.SITES_CARRIERES, config.VILLES)),
        ("Alertes email", alertes_email.chercher),
        ("Apify", chercher_apify),
    ]:
        try:
            offres += appel()
        except Exception as erreur:  # une source en panne ne doit pas bloquer les autres
            print(f"  [{nom}] échec : {erreur}")
    return offres


def message_du_jour(nb_lues, nb_nouvelles):
    """Un message silencieux par jour, au premier passage, même sans nouvelle offre.
    Un jour sans message = le robot n'a pas tourné."""
    aujourdhui = date.today().isoformat()
    if FICHIER_MESSAGE_DU_JOUR.exists() and FICHIER_MESSAGE_DU_JOUR.read_text().strip() == aujourdhui:
        return
    a_refaire = apify.a_faire_aujourdhui()  # sites Apify qui n'ont pas encore réussi
    if nb_lues == 0:
        texte = "⚠️ Passage du jour : aucune offre lue, les sources ont sans doute un problème."
    else:
        pluriel = "s" if nb_nouvelles > 1 else ""
        texte = f"✅ Passage du jour OK : {nb_lues} offres lues, {nb_nouvelles} nouvelle{pluriel}."
    if a_refaire:
        texte += f" Pas encore réussi : {', '.join(a_refaire)} (nouvel essai au prochain passage)."
    # La date n'est notée que si Discord a bien reçu le message, sinon on réessaiera.
    if discord_notif.alerte(texte, silencieux=True):
        FICHIER_MESSAGE_DU_JOUR.write_text(aujourdhui)
        print("  [Discord] message du jour envoyé")


def main():
    sys.stdout.reconfigure(encoding="utf-8")  # accents corrects dans la console Windows
    load_dotenv()
    sans_discord = "--sans-discord" in sys.argv

    print("Recherche des offres…")
    brutes = recuperer_toutes_les_offres()

    connues = charger(FICHIER_OFFRES)
    ecartees = charger(FICHIER_ECARTEES)
    deja_vues = {filtres.cle_doublon(o) for o in connues.values()}

    nouvelles = []
    stats = {"école": 0, "score trop bas": 0, "date": 0, "doublon": 0, "stage": 0, "bac+5": 0, "pas une alternance": 0}

    for offre in brutes:
        if offre["id"] in connues or offre["id"] in ecartees:
            continue

        points, raisons = filtres.detecter_ecole(offre)
        if points >= filtres.SEUIL_EXCLUSION:
            offre["raisons_ecole"] = raisons
            ecartees[offre["id"]] = offre
            stats["école"] += 1
            continue

        if filtres.pas_une_alternance(offre):
            stats["pas une alternance"] += 1
            continue

        if filtres.est_un_stage(offre):
            stats["stage"] += 1
            continue

        if filtres.niveau_trop_haut(offre):
            stats["bac+5"] += 1
            continue

        if not filtres.date_compatible(offre):
            stats["date"] += 1
            continue

        offre["score"], offre["mots_trouves"] = filtres.calculer_score(offre)
        if offre["score"] < config.SCORE_MINIMUM:
            stats["score trop bas"] += 1
            continue

        offre["note"] = filtres.note_sur_10(offre["score"])

        cle = filtres.cle_doublon(offre)
        if cle in deja_vues:
            stats["doublon"] += 1
            continue
        deja_vues.add(cle)

        offre["alerte_ecole"] = raisons if points >= filtres.SEUIL_ALERTE else []
        offre["trouvee_le"] = date.today().isoformat()
        offre["statut"] = "nouvelle"
        connues[offre["id"]] = offre
        nouvelles.append(offre)

    print(f"\n{len(brutes)} offres lues -> {len(nouvelles)} nouvelles retenues")
    print("Écartées : " + ", ".join(f"{n} ({k})" for k, n in stats.items()))

    for o in sorted(nouvelles, key=lambda o: o["score"], reverse=True)[:10]:
        print(f"  [{o['note']:>4}/10] {o['titre'][:60]} — {o['entreprise'][:30]}")

    # On enregistre d'abord : même si Discord plante, les offres ne seront pas renvoyées.
    sauver(FICHIER_OFFRES, connues)
    sauver(FICHIER_ECARTEES, ecartees)

    if not sans_discord:
        discord_notif.envoyer(nouvelles)
        message_du_jour(len(brutes), len(nouvelles))


if __name__ == "__main__":
    main()
