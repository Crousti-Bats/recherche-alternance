"""
Source : alertes email de LinkedIn, Indeed, Welcome to the Jungle et HelloWork.

Ces sites n'ont pas d'API ouverte, mais ils envoient des alertes email gratuites.
Le robot lit la boîte mail dédiée (Gmail, en IMAP), uniquement les emails de ces
sites reçus ces derniers jours, et en extrait les liens d'offres.

Les emails ne contiennent en général que le titre, l'entreprise et la ville :
la note sur 10 est donc calculée surtout à partir du titre.

Variables nécessaires (fichier .env et secrets GitHub) :
  EMAIL_ADRESSE        l'adresse Gmail dédiée aux alertes
  EMAIL_MOT_DE_PASSE   un « mot de passe d'application » Gmail (pas le vrai mot de passe)
"""
import email
import email.utils
import imaplib
import os
import re
from datetime import date, timedelta
from html import unescape
from html.parser import HTMLParser

SERVEUR_IMAP = "imap.gmail.com"
JOURS = 4  # on relit les emails des 4 derniers jours (les doublons sont ignorés)

# Pour chaque site : qui envoie l'email, et comment reconnaître un lien d'offre.
# Le groupe (…) de l'expression capture l'identifiant de l'offre.
SITES = {
    "LinkedIn": {
        "expediteur": "linkedin.com",
        "lien": re.compile(r"linkedin\.com/(?:comm/)?jobs/view/(\d+)"),
        "url": "https://www.linkedin.com/jobs/view/{}",
    },
    "Indeed": {
        "expediteur": "indeed",
        "lien": re.compile(r"indeed\.[a-z.]+/(?:rc/clk|pagead/clk|viewjob|m/viewjob)[^\"'\s]*?[?&]jk=([0-9a-f]+)"),
        "url": "https://fr.indeed.com/viewjob?jk={}",
    },
    "Welcome to the Jungle": {
        "expediteur": "welcometothejungle",
        "lien": re.compile(r"welcometothejungle\.com/(?:[a-z]{2}/)?companies/([\w-]+/jobs/[\w-]+)"),
        "url": "https://www.welcometothejungle.com/fr/companies/{}",
    },
    "HelloWork": {
        "expediteur": "hellowork",
        "lien": re.compile(r"hellowork\.com/fr-fr/emplois/(\d+)\.html"),
        "url": "https://www.hellowork.com/fr-fr/emplois/{}.html",
    },
}

# Textes de liens qui ne sont pas des titres d'offres.
TEXTES_GENERIQUES = re.compile(
    r"^(voir|postuler|candidature|view|apply|see|découvrir|en savoir|plus d'offres|voir l'offre|"
    r"voir toutes|easy apply|candidature simplifiée)", re.I
)


class _LecteurLiens(HTMLParser):
    """Parcourt le HTML d'un email : pour chaque lien, garde son adresse, son texte
    et le texte qui le suit (souvent l'entreprise et la ville)."""

    def __init__(self):
        super().__init__()
        self.liens = []          # [adresse, texte du lien, texte qui suit]
        self._dans_lien = None

    def handle_starttag(self, balise, attributs):
        if balise == "a":
            self._dans_lien = [dict(attributs).get("href") or "", "", ""]
            self.liens.append(self._dans_lien)

    def handle_endtag(self, balise):
        if balise == "a":
            self._dans_lien = None

    def handle_data(self, texte):
        texte = texte.strip()
        if not texte:
            return
        if self._dans_lien is not None:
            self._dans_lien[1] += " " + texte
        elif self.liens and len(self.liens[-1][2]) < 200:
            self.liens[-1][2] += " " + texte


def _html_du_message(message):
    for partie in message.walk():
        if partie.get_content_type() == "text/html":
            charset = partie.get_content_charset() or "utf-8"
            return partie.get_payload(decode=True).decode(charset, "ignore")
    return ""


def _offres_du_message(nom_site, site, contenu_html, date_email):
    lecteur = _LecteurLiens()
    lecteur.feed(contenu_html)

    par_offre = {}  # identifiant -> {"textes": [...], "contexte": "..."}
    for adresse, texte, apres in lecteur.liens:
        trouve = site["lien"].search(unescape(adresse))
        if not trouve:
            continue
        infos = par_offre.setdefault(trouve.group(1), {"textes": [], "contexte": ""})
        texte = " ".join(texte.split())
        if texte and not TEXTES_GENERIQUES.match(texte) and texte not in infos["textes"]:
            infos["textes"].append(texte)
        infos["contexte"] += " " + " ".join(apres.split())

    offres = []
    for identifiant, infos in par_offre.items():
        if not infos["textes"]:
            continue
        titre = infos["textes"][0]
        autres = " · ".join(infos["textes"][1:])
        offres.append({
            "id": f"mail-{nom_site.lower().replace(' ', '')}-{identifiant}"[:160],
            "source": f"{nom_site} (alerte email)",
            "titre": titre,
            # Dans les alertes, l'entreprise et la ville suivent le titre.
            "entreprise": autres[:80] or infos["contexte"].strip()[:80] or "voir l'annonce",
            "description_entreprise": "",
            "ville": infos["contexte"].strip()[:120],
            "description": (autres + " " + infos["contexte"]).strip(),
            "url": site["url"].format(identifiant),
            "date_publication": date_email,
            "date_debut": None,
            "naf_code": "",
            "naf_libelle": "",
            "contrat": "",
        })
    return offres


def chercher():
    adresse = os.getenv("EMAIL_ADRESSE")
    mot_de_passe = os.getenv("EMAIL_MOT_DE_PASSE")
    if not adresse or not mot_de_passe:
        print("  [Alertes email] identifiants absents, source ignorée.")
        return []

    depuis = (date.today() - timedelta(days=JOURS)).strftime("%d-%b-%Y")
    offres = {}
    with imaplib.IMAP4_SSL(SERVEUR_IMAP) as boite:
        boite.login(adresse, mot_de_passe)
        boite.select("INBOX", readonly=True)  # lecture seule : on ne modifie rien
        for nom_site, site in SITES.items():
            statut, ids = boite.search(None, f'(SINCE {depuis} FROM "{site["expediteur"]}")')
            if statut != "OK":
                continue
            nombre = 0
            for num in ids[0].split():
                _, donnees = boite.fetch(num, "(RFC822)")
                message = email.message_from_bytes(donnees[0][1])
                date_email = email.utils.parsedate_to_datetime(message["Date"]).date().isoformat()
                for offre in _offres_du_message(nom_site, site, _html_du_message(message), date_email):
                    offres[offre["id"]] = offre
                nombre += 1
            print(f"  [{nom_site}] {nombre} emails d'alerte lus")

    print(f"  [Alertes email] {len(offres)} offres extraites")
    return list(offres.values())
