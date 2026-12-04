# SportVision AI

Analyse locale d'une série de squats filmée de profil.

## Lancer une analyse

Depuis le dossier du projet, avec Python 3.12 et `uv` :

```bash
uv sync --locked
uv run sportvision-ai "/chemin/vers/ma-video.mp4"
```

La première analyse télécharge le modèle de pose Lite dans `data/models/`.
Les vidéos sont lues localement. Ensuite, le modèle en cache permet d'analyser
les vidéos hors ligne. Pour fournir un modèle déjà téléchargé, utiliser
`--model "/chemin/vers/pose_landmarker_lite.task"`.

Place la caméra de profil et garde les hanches, les genoux et les pieds visibles.
Démarre et termine la vidéo debout. La commande affiche le nombre de cycles
complets détectés, les temps de descente et de remontée et l'angle minimal
estimé du genou. En cas de signal insuffisant, elle signale le problème.
Les seuils sont conçus pour les squats de profil et le nombre reste à vérifier
sur des vidéos annotées à la main.

Pour produire aussi un rapport conservé sur le Mac :

```bash
uv run sportvision-ai "/chemin/vers/ma-video.mp4" --json analyse.json
```

Le chemin du rapport doit correspondre à un nouveau fichier dans un dossier existant.

## Vérifier le code

```bash
uv run ruff check src tests
uv run pytest -q
```

La [feuille de route et l'architecture cible](docs/cahier-des-charges.md)
décrivent les étapes ultérieures, dont le carnet et Supabase.
