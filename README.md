# Robot alternance — sécurité / systèmes / réseaux

Ce robot cherche des alternances en sécurité, systèmes, réseaux et infrastructure, avec un objectif : devenir security engineer. Les recherches couvrent six villes (Paris, Lyon, Marseille, Grenoble, Toulon, Nice), pour un début en août-septembre 2027.

Le robot :
1. récupère les offres de **La Bonne Alternance** (API officielle, qui regroupe aussi France Travail, l'APEC, Direct Emploi, Meteojob…), des **sites carrières** de grandes entreprises (Thales, Orange, Société Générale, Airbus) et des **alertes email** de LinkedIn, Indeed, Welcome to the Jungle et HelloWork ;
2. **écarte les fausses offres publiées par des écoles et des CFA** ;
3. donne à chaque offre un **score de pertinence** pour le parcours **security engineer → security architect** (sécurité offensive/défensive, architecture, cloud, IAM, gouvernance, avec les bases système/réseau) ;
4. envoie les nouvelles offres dans un salon **Discord**, plus un message silencieux par jour pour confirmer qu'il a tourné ;
5. tourne tout seul sur **GitHub Actions**, toutes les 2 heures en journée (Apify une seule fois par jour).

## Fichiers

| Fichier | Rôle |
|---|---|
| `config.py` | Villes, mots-clés, poids du score, dates. **C'est le fichier à modifier.** |
| `filtres.py` | Filtre anti-écoles, score et date de début |
| `sources/` | Une source d'offres par fichier |
| `discord_notif.py` | Envoi vers Discord |
| `main.py` | Lance tout |
| `test_filtres.py` | Vérifie que le filtre anti-écoles marche |
| `data/offres.json` | Les offres retenues (servira au site) |
| `data/ecartees.json` | Les offres écartées comme « école », avec la raison |

## Le filtre Bac+5

Ta 3e année vise un niveau **Bac+3** : les offres réservées aux Bac+5 (Master, école d'ingénieur, niveau 7) sont écartées. Le robot utilise d'abord le niveau officiel donné par La Bonne Alternance, HelloWork ou Welcome to the Jungle, puis le texte de l'offre pour les autres. Une offre « Bac+3 à Bac+5 » est **gardée**. Les règles se trouvent dans `niveau_trop_haut()` (`filtres.py`).

## Le filtre anti-écoles

Chaque offre reçoit des points de suspicion :

- **Code NAF 85.xx** de l'employeur (secteur « Enseignement ») : c'est l'indice le plus fiable ;
- **nom d'école connue** (OpenClassrooms, Studi, MyDigitalSchool…) ou mot comme « école », « CFA », « campus » dans le nom ;
- **phrases typiques** : « nos entreprises partenaires », « frais de scolarité », « test d'admission »… ;
- **titre de type pub** : « Devenez… », « Bachelor… ».

À **5 points ou plus**, l'offre est écartée. Entre **3 et 4 points**, elle est envoyée avec la mention ⚠️ « peut-être une école ».

Si une offre d'école passe quand même, ajoute le nom de l'école dans `ECOLES_CONNUES` (dans `filtres.py`), puis ajoute l'offre dans `test_filtres.py`. Regarde aussi de temps en temps `data/ecartees.json` pour vérifier qu'aucune vraie offre n'y a été rangée par erreur.

## Les clés à obtenir (une seule fois)

### 1. Webhook Discord
Dans Discord, ouvre les paramètres du salon → **Intégrations** → **Webhooks** → **Nouveau webhook**, puis copie l'URL.

### 2. France Travail : facultatif, tu peux sauter cette étape
L'API de recherche d'offres de France Travail est réservée aux organisations partenaires (SIRET et convention). De toute façon, **La Bonne Alternance reprend déjà les offres d'alternance de France Travail** : c'est même sa première source. Laisse donc les lignes `FRANCE_TRAVAIL_…` vides. Le code reste prêt si tu obtiens un jour un accès.

### 3. La Bonne Alternance
Sur [api.apprentissage.beta.gouv.fr](https://api.apprentissage.beta.gouv.fr), crée un compte, puis génère un **jeton d'API**.

### 4. Apify (LinkedIn, Indeed, Welcome to the Jungle, HelloWork)
Ces sites n'ont pas d'API ouverte : le robot passe par des robots Apify, qui récupèrent leurs offres publiques, sans jamais utiliser ton compte LinkedIn.
1. Crée un compte gratuit sur [apify.com](https://apify.com) : 5 $ de crédit offerts chaque mois.
2. Va dans **Settings** → **API & Integrations**, crée un token et mets-le dans `APIFY_TOKEN`.

Chaque robot Apify doit **réussir une fois par jour**, sur les offres des dernières 24 h (3 jours pour Indeed et Welcome to the Jungle). Si le dernier succès de LinkedIn ou HelloWork date de plus de 25 h, la recherche est élargie à 7 jours pour rattraper le retard. S'il échoue (erreur, ou 0 offre reçue = sans doute bloqué), il est relancé au passage suivant, 2 h plus tard, avec **3 essais maximum par jour**. Au-delà, tu reçois une alerte sur Discord. Le suivi du jour est dans `data/apify_suivi.json`. La dépense reste plafonnée à 0,10 $ par lancement et à 4,50 $ par mois. Les recherches et les plafonds se règlent dans `sources/apify.py`. Pour le lancer à la main sur GitHub, va dans **Actions** → **Robot alternance** → **Run workflow**, puis coche « Lancer aussi Apify ». Surveille ta consommation sur apify.com, dans **Billing**.

### 5. Alertes email (facultatif, si tu préfères ne pas utiliser Apify) (LinkedIn, Indeed, Welcome to the Jungle, HelloWork)
Ces sites n'ont pas d'API ouverte. Le robot lit donc leurs **alertes email**, en lecture seule.
1. Crée une adresse **Gmail dédiée**, par exemple `prenom.alertes.alternance@gmail.com`.
2. Active la **validation en deux étapes** : Compte Google → Sécurité.
3. Crée un **mot de passe d'application** : Compte Google → Sécurité → « Mots de passe des applications ». Tu obtiens 16 lettres. C'est ce code que le robot utilise, pas ton vrai mot de passe.
4. Sur chaque site, crée des alertes envoyées à cette adresse. Par exemple : « alternance administrateur réseau », « alternance cybersécurité », « alternance SOC », pour chacune de tes villes.
5. Mets l'adresse dans `EMAIL_ADRESSE` et le code dans `EMAIL_MOT_DE_PASSE` : dans `.env` sur ton PC, et dans les secrets GitHub.

Les alertes ne contiennent que le titre, l'entreprise et la ville. La note de ces offres est donc calculée surtout sur le titre.

### Sites carrières des entreprises
Le robot lit le plan du site (sitemap) de chaque entreprise, comme le font les moteurs de recherche, puis ouvre uniquement les pages d'offres qui l'intéressent. Il fait une pause d'une seconde entre deux pages et ne rouvre jamais une page déjà vue (`data/pages_vues.json`). Pour ajouter une entreprise, complète `SITES_CARRIERES` dans `config.py`. Ça ne marche que si son site publie un plan listant ses offres, avec une fiche « JobPosting » sur chaque page. Les autres entreprises (Capgemini, Sopra Steria, Naval Group…) ne le font pas, mais publient souvent leurs alternances sur La Bonne Alternance ou l'APEC.

## Lancer sur ton PC

```powershell
pip install -r requirements.txt
python test_filtres.py      # vérifie le filtre
python main.py --sans-discord   # essai sans rien envoyer
python main.py              # pour de vrai
```

Crée d'abord un fichier `.env` avec les lignes `DISCORD_WEBHOOK_URL=`, `LBA_API_KEY=`, `APIFY_TOKEN=` (et `FRANCE_TRAVAIL_CLIENT_ID=`, `FRANCE_TRAVAIL_CLIENT_SECRET=`, `EMAIL_ADRESSE=`, `EMAIL_MOT_DE_PASSE=` si besoin), suivies de tes clés.

Le fichier `.env` contient tes secrets. Il est listé dans `.gitignore` : ne le publie jamais.

## Lancer automatiquement sur GitHub

1. Crée un dépôt GitHub **privé** et mets-y ce dossier, sans le fichier `.env`.
2. Dans le dépôt, va dans **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, et ajoute :
   `DISCORD_WEBHOOK_URL`, `LBA_API_KEY`, `APIFY_TOKEN`, et si besoin `EMAIL_ADRESSE` / `EMAIL_MOT_DE_PASSE` (et, si un jour tu y as accès, `FRANCE_TRAVAIL_CLIENT_ID` / `FRANCE_TRAVAIL_CLIENT_SECRET`).
3. Dans l'onglet **Actions**, ouvre « Robot alternance », puis clique sur **Run workflow** pour le premier essai.

Ensuite, le robot tourne tout seul toutes les 2 heures entre 6h et 22h (GitHub peut décaler ou sauter certains passages).

## Le site de suivi

`index.html` affiche les offres de `data/offres.json`. Tu y trouves :
- des filtres par ville, statut, score et mot-clé ;
- un **suivi de candidature** par offre (Nouvelle → À postuler → Postulé → Relancé → Entretien → Refusé / Pas intéressé) et un champ de notes ;
- l'onglet **Écartées (écoles)**, pour vérifier le filtre anti-écoles.

Ton suivi est enregistré **dans ton navigateur**. Si tu changes d'ordinateur ou de navigateur, utilise **Exporter mon suivi**, puis **Importer** sur le nouveau.

### Voir le site sur ton PC
```powershell
python -m http.server 8765
```
Puis ouvre http://localhost:8765. Ouvrir `index.html` directement par double-clic ne marche pas : le navigateur bloque alors la lecture des fichiers JSON.

### Mettre le site en ligne (GitHub Pages)
Dans le dépôt, va dans **Settings** → **Pages** → **Source : Deploy from a branch** → branche `main`, dossier `/ (root)`. Le site sera à l'adresse `https://ton-pseudo.github.io/nom-du-depot/`, et il se met à jour à chaque passage du robot.

GitHub Pages sur un dépôt **privé** demande GitHub Pro. C'est gratuit pour les étudiants avec le [GitHub Student Developer Pack](https://education.github.com/pack), en utilisant ton adresse mail Guardia. Sinon, tu peux rendre le dépôt public : les offres sont publiques de toute façon, et tes clés restent cachées dans les secrets GitHub.

## Pourquoi passer par les alertes email pour LinkedIn, Indeed… ?

Ces sites bloquent les robots (erreur 403), interdisent la récupération automatique dans leurs conditions d'utilisation, et n'ont pas d'API ouverte aux particuliers. Leurs alertes email sont le seul moyen propre de recevoir leurs offres.
