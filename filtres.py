"""
Filtres du robot :
  - detecter_ecole() : repère les fausses offres publiées par des écoles / CFA
    qui cherchent surtout des étudiants à inscrire.
  - calculer_score() : note la pertinence de l'offre pour un futur security engineer.
  - date_compatible() : écarte les offres qui démarrent clairement trop tôt ou trop tard.
"""
import re
import unicodedata

import config


def _normaliser(texte):
    """Minuscules, sans accents : « Sécurité » -> « securite »."""
    texte = unicodedata.normalize("NFKD", texte or "").encode("ascii", "ignore").decode()
    return texte.lower()


def _contient(texte_normalise, mot):
    """Vrai si « mot » apparaît comme mot entier (« soc » ne doit pas matcher « société »)."""
    # (?:s|x)? : accepte le pluriel (« reseau » trouve aussi « reseaux »)
    motif = r"(?<!\w)" + re.escape(_normaliser(mot)) + r"(?:s|x)?(?!\w)"
    return re.search(motif, texte_normalise) is not None


# =============================================================================
# 1. Détection des offres d'écoles
# =============================================================================
# Le principe : on additionne des « points de suspicion ». Plusieurs indices
# faibles ensemble = offre d'école. Un indice fort seul suffit.

SEUIL_EXCLUSION = 5   # à partir de là, l'offre est mise de côté
SEUIL_ALERTE = 3      # entre les deux : gardée, mais marquée « à vérifier »

# Noms d'écoles / organismes de formation qui publient beaucoup de « fausses » offres.
# Ajoute ici ceux que tu croises.
ECOLES_CONNUES = [
    "openclassrooms", "studi", "iscod", "ascencia", "mydigitalschool", "my digital school",
    "epsi", "wis", "ipi", "ynov", "3w academy", "ifocop", "aston", "m2i formation",
    "iffp", "simplon", "wild code school", "o'clock", "oclock", "digital campus",
    "hetic", "efrei", "esgi", "supinfo", "epitech", "pigier", "nextformation",
    "doranco", "afpa", "cesi", "eni ecole", "estiam", "isitech", "ifag", "aftec",
    "sup de vinci", "ia school", "it-akademy", "ecole-it", "ecole it", "ort",
    "guardia", "ecole multimedia", "iia", "gefor", "need for school", "ecema",
    "kedge", "skema", "pole emploi formation", "formasup", "itescia", "isen",
    "redsup", "nexa", "f2i", "aurlom", "skillie", "studi", "iscod",
    "eemi", "galileo", "galileo global education", "mba esg", "esg", "ecole europeenne des metiers de l'internet",
]

# Mots dans le NOM de l'employeur.
MOTS_NOM_FORTS = ["ecole", "school", "cfa", "formation", "formations"]

# Établissements publics : ils recrutent de vrais alternants (service informatique…)
# et ne publient pas de fausses offres pour remplir des formations.
ETABLISSEMENTS_PUBLICS = ["universite", "iut", "lycee", "rectorat", "cnrs", "inria"]
MOTS_NOM_MOYENS = ["campus", "academy", "academie", "institut", "learning", "education", "akademy"]

# Phrases typiques dans la DESCRIPTION d'une offre d'école.
PHRASES_ECOLE = [
    "notre ecole", "nos entreprises partenaires", "entreprises partenaires",
    "notre reseau d'entreprises", "pour le compte de nos", "pour l'une de nos entreprises",
    "frais de scolarite", "formation gratuite", "formation 100% financee",
    "formation financee", "formation prise en charge", "sans frais de scolarite",
    "integrer notre", "rejoindre notre formation", "rejoins notre formation",
    "inscription", "inscris-toi", "candidater a notre", "nos campus", "notre campus",
    "notre bachelor", "notre mastere", "notre programme", "places limitees",
    "test d'admission", "entretien d'admission", "admission", "jury d'admission",
    "nous t'accompagnons dans ta recherche", "nous vous accompagnons dans votre recherche",
    "accompagnement dans la recherche d'entreprise", "trouver ton entreprise",
    "trouver votre entreprise", "job dating", "notre centre de formation",
    "organisme de formation", "notre organisme",
    "est une ecole", "ecole de formation", "nos etudiants", "nos apprenants", "former des talents",
    "formations reconnues par l'etat", "une entreprise + une formation", "te propose une entreprise",
    "une formation et une entreprise", "integre notre ecole", "rejoins notre ecole",
]

PHRASES_ECOLE_FORTES = [
    "est une ecole", "ecole de formation", "une entreprise + une formation", "te propose une entreprise",
    "frais de scolarite", "test d'admission", "integre notre ecole", "rejoins notre ecole",
    # L'école publie l'offre « pour » une entreprise qu'elle ne nomme pas :
    "notre entreprise partenaire", "nos entreprises partenaires", "son entreprise partenaire",
    "son entreprise collaboratrice", "ecole specialisee",
]

# Mots dans le TITRE qui sentent la pub pour une formation.
MOTS_TITRE_ECOLE = ["devenez", "deviens", "formation", "bachelor", "mastere", "bts", "titre professionnel", "diplome"]


def detecter_ecole(offre):
    """Renvoie (points_de_suspicion, liste_des_raisons)."""
    points = 0
    raisons = []

    nom = _normaliser(offre.get("entreprise"))
    titre = _normaliser(offre.get("titre"))
    texte = _normaliser(offre.get("description", "") + " " + offre.get("description_entreprise", ""))
    naf = (offre.get("naf_code") or "").replace(".", "")

    if any(_contient(nom, mot) for mot in ETABLISSEMENTS_PUBLICS):
        return 0, []

    # Indice le plus fiable : le code NAF officiel de l'employeur.
    # 85.xx = « Enseignement » (écoles, universités, organismes de formation).
    if naf.startswith("85"):
        points += 6
        raisons.append(f"secteur Enseignement (NAF {offre.get('naf_code')})")
    elif "enseignement" in _normaliser(offre.get("naf_libelle")) or "formation" in _normaliser(offre.get("naf_libelle")):
        points += 5
        raisons.append(f"secteur « {offre.get('naf_libelle')} »")

    for ecole in ECOLES_CONNUES:
        if _contient(nom, ecole):
            points += 6
            raisons.append(f"école connue : {ecole}")
            break

    for mot in MOTS_NOM_FORTS:
        if _contient(nom, mot):
            points += 5
            raisons.append(f"« {mot} » dans le nom de l'employeur")
            break
    else:
        for mot in MOTS_NOM_MOYENS:
            if _contient(nom, mot):
                points += 2
                raisons.append(f"« {mot} » dans le nom de l'employeur")
                break

    # Phrases qui suffisent à elles seules : aucune entreprise n'écrit ça.
    fortes = [p for p in PHRASES_ECOLE_FORTES if p in texte]
    if fortes:
        points += 5
        raisons.append("phrase d'école sans ambiguïté : " + fortes[0])

    phrases = [p for p in PHRASES_ECOLE if p in texte and p not in fortes]
    if phrases:
        # 2 points par phrase, plafonné à 4 : des phrases seules ne suffisent pas
        # (une vraie entreprise peut parler de « notre campus » ou de son académie interne).
        points += min(2 * len(phrases), 4)
        raisons.append("phrases d'école : " + ", ".join(phrases[:3]))

    mots_titre = [m for m in MOTS_TITRE_ECOLE if _contient(titre, m)]
    if mots_titre:
        points += 2
        raisons.append("titre de type formation : " + ", ".join(mots_titre))

    return points, raisons


# =============================================================================
# 2. Score de pertinence
# =============================================================================
MOIS_CIBLE = re.compile(r"(aout|septembre|sept\.?|rentree)\s*(20)?27|(08|09)/2027")
DEBUT_TROP_TOT = re.compile(
    r"(des que possible|immediatement|des maintenant|janvier 2027|fevrier 2027|mars 2027|rentree 2026|septembre 2026)"
)


def calculer_score(offre):
    """Renvoie (score, liste des mots-clés trouvés)."""
    titre = _normaliser(offre.get("titre"))
    texte = _normaliser(offre.get("description"))
    score = 0
    trouves = []

    # « réseau » et « reseau » deviennent le même mot : on ne le compte qu'une fois.
    poids_uniques = {_normaliser(m): p for m, p in config.POIDS_MOTS.items()}
    for mot, poids in poids_uniques.items():
        dans_titre = _contient(titre, mot)
        dans_texte = _contient(texte, mot)
        if dans_titre or dans_texte:
            score += poids * 2 if dans_titre else poids
            if poids > 0:
                trouves.append(mot)

    # Titre sans aucun mot informatique : sans doute un autre métier -> score / 2
    if score > 0 and not any(_contient(titre, m) for m in config.MOTS_TITRE_INFORMATIQUE):
        score //= 2

    if any(r in texte for r in map(_normaliser, config.MOTS_RYTHME)):
        score += config.BONUS_RYTHME
        trouves.append("rythme 2/1")
    if MOIS_CIBLE.search(texte):
        score += 3
        trouves.append("début 2027")
    elif DEBUT_TROP_TOT.search(texte):
        score -= 2

    return score, trouves


# Score brut à partir duquel une offre a 10/10.
SCORE_POUR_10 = 30


def note_sur_10(score):
    """
    Convertit le score (sans maximum) en note sur 10, proportionnellement :
    score 6 -> 2 ; 15 -> 5 ; 20 -> 6,7 ; 30 et plus -> 10.
    (La même formule est recopiée dans index.html : garde-les identiques.)
    """
    return round(min(max(score, 0) / SCORE_POUR_10 * 10, 10), 1)


# Ta 3e année = niveau Bac+3 : les offres réservées aux Bac+5 ne te concernent pas.
SIGNES_BAC5 = re.compile(
    r"bac\s*\+\s*5|bac5|(?<!scrum )\bmaster\b|mastere|\bmsc\b|\bm2\b|cycle (d')?ingenieur|"
    r"ecole d'ingenieur|diplome d'ingenieur|niveau 7|grande ecole"
)
SIGNES_BAC3 = re.compile(
    r"bac\s*\+\s*[234]|bac[234]\b|bachelor|licence (pro|professionnelle|3|informatique|generale)|"
    r"niveau licence|\bbut (rt|r&t|info|informatique|reseaux)|niveau 6|\bbts\b"
)


def niveau_trop_haut(offre):
    """Vrai si l'offre est réservée aux Bac+5. Une offre « Bac+3 à Bac+5 » est gardée."""
    texte = _normaliser(offre.get("titre", "") + " " + offre.get("description", ""))
    if SIGNES_BAC3.search(texte) or offre.get("niveau") == "bac+3":
        return False
    if offre.get("niveau") == "bac+5":
        return True
    return SIGNES_BAC5.search(texte) is not None


# Titres qui ne peuvent pas être une alternance (freelance, poste senior…).
TITRE_PAS_ALTERNANCE = re.compile(
    r"freelance|independant|portage salarial|\bsenior\b|\bconfirme|\bexperimente|\bcdi\b|\blead\b|\bexpert\b|"
    r"\bjunior\b"  # « junior » = premier emploi après le diplôme, pas une alternance
)
# Mentions de l'alternance qui disent en réalité le contraire.
NEGATIONS_ALTERNANCE = re.compile(
    r"hors (des )?(periodes? d.)?alternance|(stages?|alternances?) (non|ne sont pas) (compt|pris)|"
    r"(pas|aucune?) (d.)?alternance|alternance non|"
    # L'alternance citée comme EXPÉRIENCE déjà faite (offres de CDI pour jeunes diplômés) :
    # « 2 ans d'expérience (alternance comprise) », « (alternance ou début de carrière) »
    r"alternances? (comprises?|inclus\w*)|(y compris|dont|incluant) (en |les |des )?alternances?|"
    r"alternances? ou (debut|premiere|1ere|premier)|"
    # « apprentissage » au sens d'apprendre (IA, formation), pas le contrat :
    r"apprentissage (automatique|profond|continu|permanent)"
)
# Mots ENTIERS, pas des bouts de mots : « altern » tout court attrapait « software
# alternatives », et « contrat pro » attrapait « contrat proposé ».
# (Cette règle sert aussi aux sources Apify et sites carrières.)
MOTS_ALTERNANCE = re.compile(
    r"alternan[ct]|apprenti|apprenticeship|\bwork.?study|"
    r"\bcontrats? (de )?pro(fessionnalisation)?\b",
    re.I,
)


def pas_une_alternance(offre):
    """Vrai si l'offre n'est clairement pas une alternance : titre freelance/senior/CDI,
    ou aucune vraie mention de l'alternance (une fois retirées les tournures négatives)."""
    titre = _normaliser(offre.get("titre"))
    if TITRE_PAS_ALTERNANCE.search(titre) and not MOTS_ALTERNANCE.search(titre):
        return True
    if offre.get("source", "").startswith("La Bonne Alternance"):
        return False  # tout ce que publie La Bonne Alternance est de l'alternance
    texte = _normaliser(" ".join([offre.get("titre", ""), offre.get("contrat", ""), offre.get("description", "")]))
    return MOTS_ALTERNANCE.search(NEGATIONS_ALTERNANCE.sub(" ", texte)) is None


def est_un_stage(offre):
    """Un stage n'est pas une alternance : on l'écarte d'office."""
    titre = _normaliser(offre.get("titre"))
    return _contient(titre, "stage") or _contient(titre, "stagiaire")


# =============================================================================
# 3. Date de début
# =============================================================================
def date_compatible(offre):
    """Garde l'offre si la date de début est inconnue ou dans la fenêtre voulue."""
    debut = offre.get("date_debut")
    if not debut:
        return True
    return config.DEBUT_MIN <= debut <= config.DEBUT_MAX


# =============================================================================
# 4. Dédoublonnage (même offre sur plusieurs sources)
# =============================================================================
def _ville_cible(offre):
    """Ramène le lieu de l'offre à une de tes villes (ou au texte brut sinon)."""
    lieu = _normaliser(offre.get("ville"))
    cp = re.search(r"\b(\d{5})\b", lieu)
    for nom, infos in config.VILLES.items():
        if (cp and cp.group(1)[:2] in infos["departements"]) or _normaliser(nom) in lieu:
            return nom
    return lieu[:30]


def cle_doublon(offre):
    """Même titre + même ville = même offre, même si chaque site écrit
    le nom de l'entreprise différemment (« Comcyber » / « French cyber command »)."""
    titre = re.sub(r"\b(h/f|f/h|h-f|f-h)\b", "", _normaliser(offre.get("titre")))
    return re.sub(r"\W+", " ", titre).strip()[:60] + "|" + _ville_cible(offre)
