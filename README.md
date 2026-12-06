# SportVision AI

Analyse locale d'une série de squats filmée de profil.

## Utiliser l'interface vidéo

Avec Python 3.12, `uv` et FFmpeg installés, lancer depuis ce dossier :

```bash
uv sync --locked
uv run sportvision-ai-web
```

Ouvrir [SportVision AI sur ce Mac](http://127.0.0.1:8765), choisir une vidéo
de 120 secondes et 256 Mio maximum, puis cliquer sur **Analyser**. Le lecteur
montre les points détectés et permet de sauter à une répétition. Avec au
moins deux répétitions, choisir une référence dans la vidéo et comparer
le même moment du mouvement avec les deux images côte à côte.

Le bloc **Ton coach squat** met en avant ce qui est régulier et une
priorité pour la prochaine série. Ouvre le passage proposé pour comparer
ton mouvement à une répétition représentative du même clip. Le coach
observe la flexion du genou et le rythme de descente. Le guide de squat
au poids du corps fournit les repères généraux et un lien de démonstration.

Pour travailler la régularité de ton squat, coche **Utiliser la référence
comme cible** et choisis la tolérance. Le bilan montre, pour chaque
répétition, l'écart de flexion au point bas par rapport à la référence.
Clique sur une ligne pour revoir le point bas. L'objectif vient de ta
répétition choisie et la comparaison exige le même côté visible.

L'interface écoute uniquement sur le Mac. FFmpeg crée un aperçu temporaire
compatible avec le navigateur, y compris pour les vidéos DJI en HEVC. Les
fichiers d'origine restent intacts. Le serveur garde le dernier aperçu
jusqu'à l'analyse suivante ou son arrêt.

Tu peux aussi choisir **Ouvrir la webcam**, cadrer ton mouvement, puis
**Enregistrer** et **Terminer et analyser**. La capture dure au maximum une
minute et se fait sans son. L'analyse démarre à la fin de l'enregistrement.
Les résultats incluent la descente moyenne, la plage d'angles au point bas
et un export JSON sans la vidéo ni les coordonnées de pose.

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
node --test tests/*.test.mjs
```

La [feuille de route et l'architecture cible](docs/cahier-des-charges.md)
décrivent les étapes ultérieures, dont le carnet et Supabase.

## Carnet d’entraînement

Ouvre [Mes entraînements](http://127.0.0.1:8765/entrainements) depuis la
navigation. Tu peux enregistrer une séance, préparer un plan et consigner
ensuite ce que tu as réellement fait. Choisis les mouvements dans le
[bibliothèque d’exercices](docs/exercices.md). Filtre par type, muscle
principal, matériel ou objectif. La collection **Course · pieds, chevilles et
mollets** propose du renforcement, de la mobilité, de l’équilibre et des
étirements. **Ajouter** insère un mouvement dans la séance en cours ou ouvre
un nouveau plan. Le carnet enregistre les
répétitions, la charge, l’effort ressenti et la durée des exercices de maintien. Depuis
une analyse de squat réussie, **Ajouter au carnet** préremplit la série pour
que tu puisses vérifier le compte et compléter la charge.

Le carnet démarre en mode local avec `data/training.sqlite3`. Ce fichier
reste hors Git. Les séances locales et celles du projet Supabase utilisent
deux espaces de données, avec une sélection du mode au démarrage.

### API et CLI de planification

La CLI utilise l’API du serveur local. La sortie JSON compacte se prête aux
requêtes ciblées d’un agent avec le skill `sportvision-planning`.

```bash
uv run sportvision-train exercises --goal runner-foot --kind strength
uv run sportvision-train list --kind completed --limit 5
uv run sportvision-train context --exercise "Squat"
uv run sportvision-train add plan.json
uv run sportvision-train complete ID_DU_PLAN realisation.json
```

Le [contrat OpenAPI local](http://127.0.0.1:8765/api/openapi.json) décrit les
requêtes. L’agent peut lire l’historique, les statistiques et les plans,
puis construire une proposition. Le calcul du programme par un modèle IA
fait partie d’une intégration ultérieure.

### Utiliser le projet Supabase

Le projet [SportVision AI](https://supabase.com/dashboard/project/qgdfabmmpoturqslatit)
contient la migration du carnet. Pour utiliser ce mode, configure
`SUPABASE_URL=https://qgdfabmmpoturqslatit.supabase.co` et
`SUPABASE_PUBLISHABLE_KEY` avec la clé publiable du projet, puis relance
`uv run sportvision-ai-web`. Crée ou invite ton compte dans **Authentication**
du projet, puis connecte-toi au carnet. Depuis le terminal, utilise
`uv run sportvision-train login TON_EMAIL`. Le mot de passe est demandé
interactivement. Le jeton de session local est associé à l’adresse de l’API.

L’isolation par utilisateur repose sur les politiques RLS de
`supabase/migrations/`. `supabase/checks/workout_rls.sql` vérifie les accès
et les contraintes dans une transaction qui s’annule. Le serveur vidéo
écoute sur la boucle locale. Le déploiement public reste un chantier distinct.
