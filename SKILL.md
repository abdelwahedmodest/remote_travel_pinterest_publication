---
name: pinterest-publication
description: Pipeline de publication Pinterest depuis Google Sheets, avec Gemini et Unsplash.
---

# Pinterest Publication Pipeline

Le pipeline sélectionne une ligne Google Sheets, génère le texte avec Gemini, recherche et télécharge une photo Unsplash, publie sur les tableaux Pinterest, puis marque la ligne. Les étapes 01 à 07 sont orchestrées par `main.py`.

- `modules/01_filter_sheets_rows.py` sélectionne une ligne publiée non partagée.
- `modules/02_generate_pinterest_post_gemini.py` utilise les modèles de `prompts/` et valide le texte.
- `modules/03_get_unsplash_photo.py` et `modules/04_download_unsplash_photo.py` récupèrent l’image en mémoire.
- `modules/05_publish_pinterest_photo_post.py` crée un Pin via l’API v5 avec les octets encodés en base64.
- `modules/06_publish_other_pinterest_boards.py` publie sur les tableaux secondaires sélectionnés.
- `modules/07_update_sheets_row.py` marque la ligne après réussite.

Les profils `.env.<blog>` contiennent les paramètres propres à chaque blog. Le jeton Pinterest est fourni séparément. Aucun jeton réel ne doit être versionné.

Utilisez `python main.py --blog travel --mock` pour une simulation, `python main.py --blog travel` pour publier, et `python scheduler.py --blog travel` pour planifier. L’interface est disponible avec `python launcher_gui.py`.
