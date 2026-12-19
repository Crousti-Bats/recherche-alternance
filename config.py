"""
Configuration du robot : tout ce que tu voudras ajuster est ici.
Modifie les listes, relance le robot, et c'est tout.
"""

# --- Villes recherchées -------------------------------------------------------
# Pour chaque ville : département (France Travail) et coordonnées GPS
# (La Bonne Alternance cherche dans un rayon autour d'un point).
VILLES = {
    "Paris":     {"departements": ["75", "92", "93", "94"], "lat": 48.8566, "lon": 2.3522},
    "Lyon":      {"departements": ["69"], "lat": 45.7640, "lon": 4.8357},
    "Marseille": {"departements": ["13"], "lat": 43.2965, "lon": 5.3698},
    "Grenoble":  {"departements": ["38"], "lat": 45.1885, "lon": 5.7245},
    "Toulon":    {"departements": ["83"], "lat": 43.1242, "lon": 5.9280},
    "Nice":      {"departements": ["06"], "lat": 43.7102, "lon": 7.2620},
}
RAYON_KM = 30  # rayon de recherche autour de chaque ville

# --- Recherche -----------------------------------------------------------------
# Mots-clés envoyés à France Travail (une recherche par mot-clé).
MOTS_CLES_RECHERCHE = [
    "administrateur réseau",
    "administrateur système",
    "infrastructure",
    "cybersécurité",
    "sécurité informatique",
    "SOC",
    "DevSecOps",
    "cloud",
]

# Codes ROME (métiers) envoyés à La Bonne Alternance.
# Depuis la nomenclature ROME 4.0, les métiers de l'informatique sont éclatés
# sur toute la famille M18xx (M1801 admin sys/réseaux, M1886, M1855…).
# On prend toute la famille + I1401 (technicien informatique), et c'est le
# score de pertinence qui fait le tri ensuite.
CODES_ROME = [f"M18{i:02d}" for i in range(1, 100)] + ["I1401"]

# Si le TITRE ne contient aucun de ces mots, le poste n'est sans doute pas
# informatique (électricien, assistant administratif…) : son score est divisé par 2.
MOTS_TITRE_INFORMATIQUE = [
    "informatique", "it", "si", "ssi", "cyber", "cybersécurité", "sécurité", "security",
    "réseau", "système", "infrastructure", "infra", "cloud", "devops", "devsecops",
    "secops", "soc", "admin", "administrateur", "sysadmin", "linux", "windows",
    "telecom", "télécom", "datacenter", "pentest", "iam", "architecte", "architecture",
    "systems", "network", "engineer", "ingénieur", "technicien",
    "iso 27001", "rssi", "ebios", "grc", "homologation", "forensic",
]

# --- Score de pertinence ---------------------------------------------------------
# Chaque mot trouvé dans le titre ou la description ajoute (ou retire) des points.
# Le titre compte double. Objectif : security engineer.
POIDS_MOTS = {
    # --- 1. Cœur du métier security engineer / architect (+4 à +5) ---------------
    # Les postes où tu fais VRAIMENT de la sécurité : défense, attaque, détection.
    "sécurité": 4, "securite": 4, "cybersécurité": 5, "cybersecurite": 5,
    "cyber": 4, "security": 4, "ssi": 5, "sécurité des systèmes d'information": 5,
    "security engineer": 6, "ingénieur sécurité": 5, "ingenieur securite": 5,
    "architecte sécurité": 6, "architecte securite": 6, "security architect": 6,
    "architecture sécurité": 5, "architecture securite": 5, "sécurité by design": 4,
    "security by design": 4, "sécurité cloud": 5, "securite cloud": 5, "cloud security": 5,
    "soc": 4, "csirt": 5, "cert": 4, "siem": 4, "secops": 5, "devsecops": 5,
    "pentest": 5, "test d'intrusion": 5, "red team": 5, "blue team": 5, "purple team": 5,
    "forensic": 5, "forensique": 5, "réponse à incident": 5, "reponse a incident": 5,
    "incident de sécurité": 4, "threat": 4, "threat intelligence": 5, "threat hunting": 5,
    "lid": 4, "lutte informatique défensive": 5, "détection": 2, "detection": 2,
    "vulnérabilité": 4, "vulnerabilite": 4, "durcissement": 4, "hardening": 4,
    "iam": 4, "gestion des identités": 4, "pki": 3, "zero trust": 5,
    "cryptographie": 4, "chiffrement": 3, "segmentation": 3, "micro-segmentation": 4,
    "audit de sécurité": 4, "audit sécurité": 4, "audit de si": 3, "audit des systèmes d'information": 3,
    # --- 2. Gouvernance / risques : utile pour un architecte (+3) ----------------
    "homologation": 3, "iso 27001": 3, "anssi": 3, "ebios": 3, "analyse de risques": 3,
    "pssi": 3, "rssi": 3, "nis2": 3, "conformité": 1, "conformite": 1,
    # --- 3. Outils sécurité (+3) --------------------------------------------------
    "firewall": 3, "pare-feu": 3, "edr": 3, "xdr": 3, "ids": 3, "ips": 2, "waf": 3,
    "splunk": 3, "sentinel": 3, "qradar": 3, "wazuh": 3, "crowdstrike": 3,
    "fortinet": 3, "palo alto": 3, "stormshield": 3, "nessus": 3, "burp": 3,
    "bastion": 3, "proxy": 2, "vault": 2,
    # --- 4. Fondations : sans elles pas de security engineer (+1 à +2) -----------
    "réseau": 2, "reseau": 2, "système": 2, "systeme": 2, "infrastructure": 2,
    "architecture": 2, "linux": 2, "windows server": 2, "active directory": 3,
    "vmware": 1, "cisco": 2, "vpn": 2, "tcp/ip": 2, "routage": 2, "vlan": 2,
    "cloud": 2, "azure": 2, "aws": 2, "gcp": 2, "kubernetes": 2, "docker": 1,
    "ansible": 2, "terraform": 2, "devops": 1, "automatisation": 1,
    "python": 1, "powershell": 2, "bash": 1, "scripting": 1,
    "administrateur": 2, "technicien informatique": 1, "exploitation": 1,
    # --- 5. À éviter : postes qui ne mènent pas vers la sécurité -----------------
    "développeur": -4, "developpeur": -4, "developpeuse": -4, "software engineer": -4,
    "front-end": -4, "frontend": -4, "java": -2, "data": -2, "maitrise d'ouvrage": -3,
    "commercial": -8, "business developer": -8, "marketing": -5, "vente": -4,
    "stage": -8, "stagiaire": -8,
    "support n1": -4, "helpdesk": -3, "hotline": -4, "data analyst": -3,
    "assistant": -3, "assistante": -3, "administratif": -4, "administrative": -4,
    "électricien": -8, "electricien": -8, "électricienne": -8, "assistant qualité": -6, "assistant qualite": -6,
    # « sécurité » hors informatique (HSE, incendie, gardiennage…)
    "hse": -8, "qhse": -8, "agent de sécurité": -10, "sécurité incendie": -10,
    "santé et sécurité": -8, "sécurité au travail": -8, "sécurité alimentaire": -10,
    "sécurité routière": -10, "sécurité ferroviaire": -6,
}

# En dessous de ce score, l'offre est ignorée.
SCORE_MINIMUM = 6

# Bonus si l'offre mentionne un rythme compatible avec le tien (2 sem / 1 sem).
MOTS_RYTHME = ["2 semaines", "deux semaines", "2 sem", "2/1", "1 semaine école", "1 semaine en école"]
BONUS_RYTHME = 2

# --- Date de début ---------------------------------------------------------------
# On veut un début en août/septembre 2027. Les offres sans date sont gardées.
DEBUT_MIN = "2027-07-01"
DEBUT_MAX = "2027-10-31"

# --- Discord ---------------------------------------------------------------------
MAX_MESSAGES_PAR_PASSAGE = 15  # au-delà, un simple récapitulatif

# --- Sites carrières des entreprises -------------------------------------------------
# Pour ajouter une entreprise : il faut que son site publie un plan (sitemap) listant
# ses offres, et que chaque page d'offre contienne une fiche « JobPosting ».
#   plans       : adresse(s) du plan du site (souvent indiquée dans site/robots.txt)
#   motif_offre : morceau d'adresse qui identifie une page d'offre
SITES_CARRIERES = [
    {"nom": "Thales", "plans": ["https://careers.thalesgroup.com/fr/fr/sitemap_index.xml"], "motif_offre": "/job/"},
    {"nom": "Orange", "plans": ["https://orange.jobs/fr/fr/sitemap_index.xml"], "motif_offre": "/job/"},
    {"nom": "Société Générale", "plans": ["https://careers.societegenerale.com/sitemap.xml"], "motif_offre": "/offres-d-emploi/"},
    {"nom": "Airbus", "plans": ["https://ag.wd3.myworkdayjobs.com/Airbus/siteMap.xml"], "motif_offre": "/job/"},
]
