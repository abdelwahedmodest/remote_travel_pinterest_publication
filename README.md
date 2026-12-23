# Remote Travel Pinterest Publication

Prépare et publie des articles de voyage sur Pinterest via l’API v5. Le flux reprend les étapes de sélection d’articles publiés, rédaction, recherche d’image et suivi des publications du projet source. L’entrée est un export CSV plutôt qu’une connexion directe à Google Sheets.

## Installation

Python 3.10 ou plus récent est nécessaire.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements.txt
cp .env.example .env
```

Sous PowerShell, activez l’environnement avec `.\.venv\Scripts\Activate.ps1` et utilisez `Copy-Item .env.example .env`. Remplacez les valeurs fictives utiles dans votre environnement ou votre fichier `.env` local. Ne commitez pas ce fichier.

## Données et configuration

Préparez un CSV UTF-8 avec `Article title`, `Published URL` et `Status`. Seules les lignes dont le statut est `Publié` ou `Published` sont retenues. Les colonnes facultatives sont `Destination / geographic focus`, `Editorial theme`, `Suggested article angle`, `description`, `image_url` et `Pinterest shared` (les valeurs `oui` ou `yes` excluent la ligne). L’exemple `examples/articles.csv` illustre le format.

- `TRAVEL_CSV_PATH` ou `TRAVEL_CSV_URL` indique le fichier local ou l’URL HTTP(S) d’un CSV accessible. `--input` est prioritaire.
- `PINTEREST_ACCESS_TOKEN` et `PINTEREST_BOARD_ID` sont fournis par votre environnement déjà configuré. Le jeton doit autoriser la création de Pins sur le tableau choisi. Le projet n’implémente ni OAuth ni renouvellement.
- Si `description` est absente, `GEMINI_API_KEY` et `GEMINI_MODEL` sont nécessaires pour générer le texte avec Gemini. Le profil `travel` ou `automation` produit du français, `diario24` de l’espagnol.
- Si `image_url` est absente, `UNSPLASH_ACCESS_KEY` est nécessaire pour rechercher une image. Utilisez une URL HTTPS d’image accessible publiquement. Vérifiez les droits d’utilisation des images et les conditions des fournisseurs avant publication.

Aucune clé réelle n’est incluse. Les valeurs `placeholder` sont traitées comme absentes. Le jeton Pinterest est transmis uniquement à l’API Pinterest.

## Essai et publication

Exemple hors ligne, sans appel à Pinterest, Gemini ou Unsplash

```bash
python main.py --dry-run --demo
```

Prévisualisation de vos données, sans appel à Pinterest. Gemini et Unsplash peuvent être sollicités si les colonnes correspondantes sont absentes.

```bash
python main.py --dry-run --input examples/articles.csv
```

Publication réelle, après configuration du jeton et du tableau

```bash
python main.py --input chemin/vers/articles.csv --profile travel --limit 1
```

Le programme envoie `board_id`, `title`, `description`, `link` et `media_source` à `POST https://api.pinterest.com/v5/pins`. Un HTTP 401 interrompt la publication. Un HTTP 429 est retenté avec attente limitée. Une erreur réseau ou une réponse serveur ambiguë bloque la republication automatique de l’URL pour éviter un doublon.

## Déduplication et exécution périodique

Le journal SQLite `.state/pinterest.sqlite3` conserve les URL par tableau. Les fragments et paramètres `utm_*` sont ignorés pour la comparaison. Utilisez le même journal persistant à chaque exécution. Une entrée `pending` ou `unknown` peut subsister après une interruption. Vérifiez le tableau Pinterest avant toute intervention sur le journal. Si aucun Pin n’a été créé, vous pouvez supprimer uniquement l’entrée concernée de la table `pins` pour autoriser une nouvelle tentative.

Pour planifier, configurez un cron sur une machine disposant des variables et du journal persistant. Exemple à adapter aux chemins absolus

```cron
0 9 * * * cd /chemin/remote_travel_pinterest_publication && .venv/bin/python main.py --input /chemin/articles.csv >> publication.log 2>&1
```

Un environnement éphémère sans journal persistant ne garantit pas la déduplication entre exécutions. Le mode `--dry-run` ne modifie pas le journal.

## Tests

```bash
python -m unittest discover -s tests -v
```

Les tests utilisent des réponses HTTP simulées et ne publient aucun Pin.
