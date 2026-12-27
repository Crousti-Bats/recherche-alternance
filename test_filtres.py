"""
Tests du filtre anti-écoles et du score : python test_filtres.py
Ajoute ici les offres qui passent à travers le filtre, pour qu'il ne se refasse pas avoir.
"""
import sys

import filtres

sys.stdout.reconfigure(encoding="utf-8")


def offre(titre, entreprise, description="", naf="", naf_libelle=""):
    return {"titre": titre, "entreprise": entreprise, "description": description,
            "description_entreprise": "", "naf_code": naf, "naf_libelle": naf_libelle}


VRAIES_OFFRES = [
    offre("Alternant Administrateur Systèmes et Réseaux H/F", "Thales",
          "Au sein de l'équipe infrastructure, vous participerez au durcissement des serveurs Linux, "
          "à l'administration Active Directory et des firewalls Fortinet. Rythme 2 semaines entreprise.",
          naf="26.51A"),
    offre("Alternance - Analyste SOC", "Orange Cyberdefense",
          "Vous rejoindrez notre SOC : analyse des alertes SIEM Splunk, réponse à incident. Début septembre 2027.",
          naf="62.02A"),
    offre("Apprenti Ingénieur Sécurité Cloud", "Société Générale",
          "Sécurisation des environnements Azure et AWS, IAM, DevSecOps.", naf="64.19Z"),
    offre("Alternance technicien réseau", "Institut Paoli-Calmettes",
          "Gestion du réseau Cisco et des VPN de l'hôpital.", naf="86.10Z"),
]

OFFRES_ECOLES = [
    offre("Chargé(e) de Cybersécurité H/F - Alternance Paris", "EEMI",
          "Notre entreprise partenaire recherche un(e) Chargé(e) de Cybersécurité en alternance."),
    offre("Alternance – Juriste IT et Droit du Numérique", "Galileo Global Education",
          "MBA ESG Paris, école spécialisée dans les métiers du droit, recherche pour son entreprise collaboratrice un juriste."),
    offre("Devenez Administrateur Réseau en alternance !", "MyDigitalSchool",
          "Rejoins notre formation Bachelor, frais de scolarité pris en charge."),
    offre("Alternance Administrateur systèmes et réseaux", "Recrutement Alternance",
          "Notre école recherche pour l'une de nos entreprises partenaires un alternant. "
          "Formation 100% financée, test d'admission en ligne.", naf="85.59A"),
    offre("Technicien support informatique - alternance", "Campus Numérique Sud",
          "Nous t'accompagnons dans ta recherche d'entreprise. Inscription ouverte, places limitées."),
    offre("Alternance cybersécurité", "CFA Info Pro",
          "Contrat d'apprentissage en cybersécurité, SOC, SIEM."),
    offre("Administrateur réseau H/F", "Talents Tech",
          "Formation prise en charge, sans frais de scolarité. Nos entreprises partenaires recrutent.",
          naf_libelle="Formation continue d'adultes"),
    offre("Administrateur d'Infrastructures Sécurisées - Alternance H/F", "REDSUP",
          "Qui sommes-nous ? REDSUP est une école de formation en cybersécurité et réseaux informatiques."),
    offre("Alternance - Assistant Chef de Projet Digital H/F", "Talents Digitaux",
          "L'ENTREPRISE : on te propose une entreprise + une formation !"),
]

erreurs = 0
print("Vraies offres (doivent être gardées) :")
for o in VRAIES_OFFRES:
    points, raisons = filtres.detecter_ecole(o)
    score, mots = filtres.calculer_score(o)
    ok = points < filtres.SEUIL_EXCLUSION
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} suspicion={points} score={score:>3}  {o['titre']} ({o['entreprise']}) {raisons}")

print("\nOffres d'écoles (doivent être écartées) :")
for o in OFFRES_ECOLES:
    points, raisons = filtres.detecter_ecole(o)
    ok = points >= filtres.SEUIL_EXCLUSION
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} suspicion={points}  {o['titre']} ({o['entreprise']}) {raisons}")

print("\nScore (doit être au-dessus / en dessous du minimum) :")
import config
CAS_SCORE = [
    (offre("Alternance Administrateur systèmes et réseaux", "PME locale", "Gestion du parc."), True),
    (offre("Apprentissage Business Developer B2B - IA et cybersécurité", "Startup", "Prospection clients."), False),
    (offre("Alternance - Développeur/se Back Java", "ESN", "Systèmes d'infrastructure, exploitation."), False),
    (offre("Electricien(ne) en alternance F/H", "VINCI", "Travaux sur les réseaux électriques et systèmes de sécurité."), False),
    (offre("Correspondant administratif en alternance", "Commandement de la cyberdéfense", "Au sein du COMCYBER, gestion administrative."), False),
    (offre("Assistant Qualité en alternance", "Reel", "Suivi qualité, sécurité des procédés."), False),
    (offre("Agent de sécurité incendie en alternance", "Groupe X", "Rondes et sécurité incendie."), False),
    (offre("Alternance Architecte sécurité cloud", "Grand groupe", "Zero trust, IAM, EBIOS."), True),
]
stage = offre("Stage : sécurité réseau", "Entreprise", "Stage de 6 mois.")
ok = filtres.est_un_stage(stage)
erreurs += not ok
print(f"  {'OK ' if ok else 'ERREUR'} stage écarté : {stage['titre']}")
# Une offre 100 % sécurité doit atteindre 10/10
comcyber = offre("Apprentissage - Cybersécurité", "COMCYBER",
    "Forensic, red team / blue team, LID, homologation, audit de SI, Python, PowerShell, réseaux et systèmes.")
ok = filtres.note_sur_10(filtres.calculer_score(comcyber)[0]) == 10
erreurs += not ok
print(f"  {'OK ' if ok else 'ERREUR'} 10/10 pour une offre 100 % sécurité : {comcyber['titre']}")
for o, doit_passer in CAS_SCORE:
    score, _ = filtres.calculer_score(o)
    ok = (score >= config.SCORE_MINIMUM) == doit_passer
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} score={score:>3}  {o['titre']}")

print("\nNiveau d'études (Bac+5 seul = écartée) :")
CAS_NIVEAU = [
    (offre("Alternance Ingénieur Cybersécurité", "Thales", "Formation visée : Master 2 ou école d'ingénieur (Bac+5)."), True),
    (offre("Alternance Administrateur réseau", "PME", "Profil : Bac+3 à Bac+5 en informatique."), False),
    (offre("Alternance SOC", "Orange", "Vous préparez un Bachelor cybersécurité."), False),
    (offre("Alternance Chef de projet", "ESN", "Méthodes agiles, rôle de Scrum Master."), False),
    (offre("Alternance technicien réseau", "PME", "Gestion du parc."), False),
    (dict(offre("Alternance admin sys", "LBA"), niveau="bac+5"), True),
    (dict(offre("Alternance admin sys", "LBA"), niveau="bac+3"), False),
]
for o, doit_ecarter in CAS_NIVEAU:
    ok = filtres.niveau_trop_haut(o) == doit_ecarter
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} {'écartée' if doit_ecarter else 'gardée '} : {o['titre']} — {o['description'][:50] or o.get('niveau')}")

print("\nVraie alternance ou non :")
CAS_ALT = [
    (dict(offre("Consultant Cybersécurité (F/H)", "Groupe SII",
                "Diplômé d'une école d'ingénieur, vous disposez d'une première expérience significative "
                "(alternance ou début de carrière) en système, réseaux, cybersécurité."), contrat="Full-time"), True),
    (dict(offre("Administrateur système et réseau Junior (H/F)", "Extia",
                "Bac+2 à Bac+5, expérience significative de 2 ans (alternance comprise)."), contrat="Full-time"), True),
    (offre("Alternance - Administrateur systèmes junior", "PME", "Contrat d'apprentissage, rythme 2 sem / 1 sem."), False),
    (dict(offre("Administrateur / Ingénieur Réseau N2 – MCO Mission à Lyon (IT) / Freelance", "EMATISS",
                "Années d'expérience comptabilisées après le diplôme et hors périodes d'alternance."),
          contrat="Courte durée, Temps plein, Contrat d'apprentissage, Indépendant / freelance"), True),
    (offre("Ingénieur réseau senior", "ESN", "CDI, 8 ans d'expérience, hors alternance."), True),
    (offre("Technicien réseau", "PME", "Poste en CDI, pas d'alternance possible."), True),
    (offre("Administrateur systèmes et réseaux", "PME", "Contrat d'apprentissage de 12 mois, rythme 2 semaines / 1 semaine."), False),
    (offre("Alternance - Analyste SOC", "Orange", "Rejoins notre SOC."), False),
    # « alternatives » n'est pas « alternance »
    (dict(offre("System Engineer", "Source One Technical Solutions",
                "Provide metrics and reports. Evaluate software alternatives; Research and install new systems."),
          contrat="Full-time"), True),
    (offre("Ingénieur sécurité", "ESN", "Contrat proposé : CDI. Outils d'apprentissage automatique."), True),
    (offre("Technicien réseau", "PME", "Contrat de professionnalisation de 12 mois."), False),
    (offre("Administrateur réseau", "PME", "Nous recherchons un alternant pour septembre."), False),
]
for o, doit_ecarter in CAS_ALT:
    o.setdefault("contrat", "")
    ok = filtres.pas_une_alternance(o) == doit_ecarter
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} {'écartée' if doit_ecarter else 'gardée '} : {o['titre'][:70]}")

print("\nDoublons entre sites :")
a = offre("Apprentissage - Cybersécurité", "French cyber command"); a["ville"] = "Toulon, Provence-Alpes-Côte d'Azur, France"
b = offre("Apprentissage - Cybersécurité H/F", "Comcyber"); b["ville"] = "83000 Toulon"
ok = filtres.cle_doublon(a) == filtres.cle_doublon(b)
erreurs += not ok
print(f"  {'OK ' if ok else 'ERREUR'} même offre reconnue sur LinkedIn et Indeed")

print("\nRattrapage Apify après un retard :")
from datetime import datetime, timedelta, timezone
from sources import apify
for heures, elargie in [(23, False), (34, True), (None, True)]:
    quand = {} if heures is None else {
        r["site"]: (datetime.now(timezone.utc) - timedelta(hours=heures)).isoformat() for r in apify.RECHERCHES}
    entrees = {r["site"]: apify._entree(r, {"derniers_succes": quand}) for r in apify.RECHERCHES}
    ok = (entrees["LinkedIn"]["datePosted"] == ("r604800" if elargie else "r86400")
          and entrees["HelloWork"]["daysPosted"] == ("7" if elargie else "1")
          and entrees["Indeed"]["datePosted"] == "3")
    erreurs += not ok
    print(f"  {'OK ' if ok else 'ERREUR'} dernier succès il y a {heures} h : recherche {'élargie' if elargie else 'normale'}")

print(f"\n{'Tous les tests passent' if not erreurs else f'{erreurs} erreur(s)'}")
sys.exit(1 if erreurs else 0)
