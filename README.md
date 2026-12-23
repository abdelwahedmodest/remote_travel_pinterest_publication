# Remote Travel Pinterest Publication

Pipeline multi-profils conservant les étapes Google Sheets → Gemini → Unsplash → téléchargement binaire → Pinterest → mise à jour Sheets. Les scripts et leur ordre restent ceux du projet source.

## Architecture

| Étape | Fichier | Rôle |
| --- | --- | --- |
| 01 | `modules/01_filter_sheets_rows.py` | Sélectionne la première ligne publiée non partagée sur Pinterest. |
| 02 | `modules/02_generate_pinterest_post_gemini.py` | Génère et valide le texte avec Gemini et les modèles de `prompts/`. |
| 03 | `modules/03_get_unsplash_photo.py` | Recherche une photo Unsplash. |
| 04 | `modules/04_download_unsplash_photo.py` | Télécharge les octets en mémoire. |
| 05 | `modules/05_publish_pinterest_photo_post.py` | Crée un Pin sur le tableau principal via `POST /v5/pins`. |
| 06 | `modules/06_publish_other_pinterest_boards.py` | Réutilise la photo sur les tableaux secondaires sélectionnés. |
| 07 | `modules/07_update_sheets_row.py` | Marque la ligne après réussite des publications activées. |

`main.py` orchestre le pipeline, `scheduler.py` le répète et `launcher_gui.py` propose une interface Tkinter. `setup.sh` installe les dépendances et lance les commandes.

## Configuration

Python 3.10+ est requis. Depuis la racine

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env.travel
```

Pour lancer le script source sans dépendre du droit d’exécution du fichier, utilisez `bash setup.sh run --blog travel`. Sous Linux ou macOS, `chmod +x setup.sh` permet aussi de l’exécuter directement.

Sous Windows, utilisez `.venv\Scripts\Activate.ps1` et `Copy-Item .env.example .env.travel`. Les profils disponibles sont `travel`, `automation` et `diario24`. Chaque exécution charge `.env.<profil>`.

Renseignez le classeur et l’onglet Google Sheets, un compte de service Google ou les paramètres OAuth Google existants, ainsi que les clés Gemini et Unsplash. Pour Pinterest, fournissez un jeton déjà obtenu avec les droits de création de Pins et l’identifiant du tableau principal via `PINTEREST_ACCESS_TOKEN` et `PINTEREST_BOARD_ID`. Aucun flux OAuth Pinterest ni renouvellement de jeton n’est implémenté.

Copiez `pinterest_boards.example.json` vers le chemin indiqué par `PINTEREST_BOARDS_FILE` pour les tableaux secondaires. Le fichier contient uniquement des objets `id` et `name`. Pour lister les tableaux accessibles avec le jeton configuré, lancez `python updatepinterestboards.py --blog travel`. Le jeton doit aussi autoriser la lecture des tableaux. `PINTEREST_TARGET_BOARD_IDS` et `PINTEREST_EXCLUDED_BOARD_IDS` acceptent des listes séparées par des virgules. Le tableau principal est toujours exclu de la seconde étape.

La colonne de suivi Pinterest doit être distincte des colonnes existantes. Créez une colonne dédiée et configurez `GOOGLE_SHEET_SHARED_COLUMN`. Par défaut, I est utilisée pour travel/automation et K pour diario24. Les colonnes A:H et A:J respectivement restent réservées aux données existantes. Pour Diario 24, les en-têtes source sont `date`, `jour`, `rubrique`, `nom_article`, `slug`, `published_url`, `image_url`, `modele_gemini`, `statut_publication` et le marqueur Facebook historique peut rester en J.

## Exécution

```bash
python main.py --blog travel --mock
python main.py --blog travel
python main.py --blog travel --skip-other-boards
python main.py --blog travel --target-boards ID_1,ID_2
python scheduler.py --blog travel
python launcher_gui.py
```

Le mode `--mock` n’appelle aucun service externe. Pour un test isolé, ajoutez `--module 05 --mock`. Le planificateur utilise `CRON_INTERVAL_MINUTES`. Une exécution réelle publie et écrit dans Sheets.

En cas d’échec secondaire, la ligne reste non marquée. Vérifiez les tableaux ayant déjà reçu le Pin avant de relancer, car une nouvelle exécution peut créer des doublons sur ces tableaux.

## GitHub Actions

Le workflow `.github/workflows/scheduled-publication.yml` s’exécute toutes les 20 minutes ou manuellement. Configurez les secrets Actions `ENV_TRAVEL`, `ENV_AUTOMATION`, `ENV_DIARIO24` avec le contenu des profils, `PINTEREST_BOARDS_JSON_TRAVEL`, `PINTEREST_BOARDS_JSON_AUTOMATION`, `PINTEREST_BOARDS_JSON_DIARIO24` avec les listes de tableaux, et `GOOGLE_SERVICE_ACCOUNT_JSON_DIARIO24` pour le compte de service Diario 24. Les profils doivent référencer les fichiers `pinterest_boards.<profil>.json` matérialisés par le workflow. Utilisez `[]` si aucun tableau secondaire n’est souhaité. Les secrets sont retirés du runner à la fin.

Le fichier `travel_pinterest_publication.blueprint.json` conserve le scénario Make comme modèle. Configurez dans Make le tableau et l’authentification du module HTTP avant utilisation. L’import et les connexions Make doivent être vérifiés dans votre espace.

## Tests

```bash
python -m unittest discover -s tests -v
```

Les tests simulent les services externes. Ne commitez jamais les fichiers `.env.*`, les jetons ou les identifiants Google privés.
