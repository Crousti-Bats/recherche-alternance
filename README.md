# Robot alternance — sécurité / systèmes / réseaux

Ce robot cherche des alternances en sécurité, systèmes, réseaux et infrastructure, avec un objectif : devenir security engineer. Les recherches couvrent six villes (Paris, Lyon, Marseille, Grenoble, Toulon, Nice), pour un début en août-septembre 2027.

Le robot :
1. récupère les offres de **France Travail** et de **La Bonne Alternance** (APIs officielles) ;
2. **écarte les fausses offres publiées par des écoles et des CFA** ;
3. donne à chaque offre un **score de pertinence** pour le métier de security engineer ;
4. envoie les nouvelles offres dans un salon **Discord** ;
5. tourne tout seul sur **GitHub Actions**, 3 fois par jour.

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

## Lancer sur ton PC

```powershell
pip install -r requirements.txt
copy .env.example .env      # puis ouvre .env et colle tes clés
python test_filtres.py      # vérifie le filtre
python main.py --sans-discord   # essai sans rien envoyer
python main.py              # pour de vrai
```

Le fichier `.env` contient tes secrets. Il est listé dans `.gitignore` : ne le publie jamais.

## Lancer automatiquement sur GitHub

1. Crée un dépôt GitHub **privé** et mets-y ce dossier, sans le fichier `.env`.
2. Dans le dépôt, va dans **Settings** → **Secrets and variables** → **Actions** → **New repository secret**, et ajoute :
   `DISCORD_WEBHOOK_URL`, `FRANCE_TRAVAIL_CLIENT_ID`, `FRANCE_TRAVAIL_CLIENT_SECRET`, `LBA_API_KEY`.
3. Dans l'onglet **Actions**, ouvre « Robot alternance », puis clique sur **Run workflow** pour le premier essai.

Ensuite, le robot tourne tout seul à 7h, 13h et 19h.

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

## Pourquoi pas Indeed, LinkedIn, HelloWork, Welcome to the Jungle ?

Ces sites bloquent les robots (erreur 403), et leurs conditions d'utilisation interdisent le scraping. La Bonne Alternance reprend déjà une bonne partie de leurs offres d'alternance. Pour ces sites, le plus simple est de créer des **alertes email** directement chez eux.
