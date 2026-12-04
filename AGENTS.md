# SportVision AI

- Lire `docs/cahier-des-charges.md` et commencer par le parcours local sur Mac.
- Le lecteur OpenCV est dans `capture/`, l'adaptateur MediaPipe dans `pose_video.py`
  et les règles de squat dans `squat.py`. Garder les règles testables à partir
  de signaux horodatés. Les commandes et l'interface réutilisent ces briques.
- Installer avec `uv sync --locked`. Avant une PR, lancer
  `uv run --locked ruff check src tests` et `uv run --locked pytest -q`.
- Pour l'interface et ses règles de comparaison, lancer aussi
  `node --test tests/depth-goal.test.mjs`.
- Pour tout changement de géométrie, de suivi ou de décodage, documenter
  la recette vidéo locale en plus des tests synthétiques.
- Garder les médias personnels, les exports privés et les poids de modèle
  hors Git et des artefacts CI. Utiliser des médias synthétiques ou autorisés
  en CI et consigner les vérifications faites sur les vidéos privées sans les joindre.
- Travailler sur une branche courte et faire des commits ciblés. La PR
  décrit les résultats visibles, les tests exécutés et les limites observées.
