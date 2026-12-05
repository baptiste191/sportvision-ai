# Cahier des charges de SportVision AI

Version 2.1 · 4 décembre 2026

## 1. Objectif et usage

SportVision AI est d'abord un outil Python personnel qui analyse une série de squats à partir d'une vidéo déjà filmée. La première livraison doit être utilisable sur un MacBook Pro M1 avec 16 Go de RAM. Elle sert aussi à apprendre le traitement vidéo, la vision par ordinateur, les tests et la livraison de code avec Codex et GitHub.

**Parcours de référence**

1. Je filme une série avec mon téléphone ou ma caméra. Je garde les hanches, les genoux et les pieds dans le cadre. Pour la première version, je privilégie un angle de profil et je commence et termine debout.
2. Je copie le fichier sur mon Mac et je donne son chemin à l'application.
3. Dans l'interface locale prévue, je choisis mon fichier et je lance l'analyse. Le bilan affiche le nombre de répétitions, leurs temps et les angles mesurables.
4. Je clique sur une répétition pour retrouver le passage dans la vidéo. J'active ou masque les points du corps et les segments du squelette superposés à l'image.
5. Je choisis une répétition de référence et je compare la descente, le point bas et la remontée. Si les points sont masqués ou la prise de vue peu comparable, l'interface signale que l'écart ne peut pas être estimé de façon fiable. Je peux aussi conserver le bilan JSON.

La commande actuelle se lance depuis le dossier du projet. Les analyses s'effectuent sur le Mac. Après installation des dépendances et récupération du modèle, la commande fonctionne hors ligne.

```bash
uv run sportvision-ai "/chemin/vers/ma-serie.mp4"
uv run sportvision-ai "/chemin/vers/ma-serie.mp4" --json analyse.json
```

L'analyse vidéo sélectionne le squat implicitement. Le carnet est centré sur les séances de musculation et utilise un [catalogue de noms fixes](exercices.md). Le traitement vidéo en direct et l'analyse de nouveaux gestes sont des évolutions.

## 2. Exigences de la première version

| ID | Besoin | Critère d'acceptation |
|---|---|---|
| LOC-01 | Ouvrir une vidéo locale | La CLI accepte un chemin absolu ou relatif, espaces compris. Les fichiers DJI du jeu d'essai ouvrent sur le M1 dans leur format d'origine. Une vidéo introuvable, illisible ou sans image renvoie une erreur explicite. |
| LOC-02 | Compter les squats complets | Pour chaque série de référence conforme au cadrage, le nombre est comparé à un comptage manuel. Un cycle commencé ou terminé hors du clip, ou interrompu par une perte prolongée de pose, ne doit pas être compté comme complet. |
| LOC-03 | Restituer les mesures | Le bilan indique le nombre détecté, le temps de début de répétition, le temps de descente et de remontée, et l'angle minimal estimé du genou. Le JSON expose aussi les bornes horodatées et la proportion d'images exploitables. |
| LOC-04 | Rendre le retour vérifiable | Les retours s'appuient sur une mesure et un instant dans la vidéo. Par exemple, signaler un écart d'amplitude entre deux répétitions et indiquer les deux passages. Aucun verdict global de technique. |
| LOC-05 | Gérer l'incertitude | Si la pose est trop souvent masquée ou absente, le résultat indique un suivi insuffisant et ne fournit pas de compteur. Un compteur à zéro avec un suivi exploitable signifie qu'aucun cycle complet n'a été détecté selon les règles actuelles. |
| LOC-06 | Fonctionner sur le M1 | Le traitement se fait sur CPU, image par image. Mesurer le temps réel sur chaque clip de référence. Fixer un objectif de vitesse après les premiers essais 4K. |
| LOC-07 | Garder les données privées | La vidéo source reste intacte et sur le Mac. Les rapports sont facultatifs. Les clips, rapports personnels et poids de modèles restent hors Git. |
| LOC-08 | Voir la pose sur la vidéo | La superposition suit la lecture et les sauts dans la vidéo. Pour le squat, elle indique au minimum les épaules, les hanches, les genoux et les chevilles détectés. Un point masqué ou peu fiable est indiqué comme incertain ou masqué, ainsi que les segments qui en dépendent. |
| LOC-09 | Comparer un geste à une référence | L'utilisateur choisit une répétition de référence dans le même clip. L'interface compare le geste à des phases équivalentes et indique les écarts mesurables, par exemple l'angle du genou au point bas et le temps de descente. La référence et les unités sont visibles. |
| LOC-10 | Explorer le bilan dans une interface locale | Depuis le navigateur sur le Mac, choisir une vidéo, lancer l'analyse, suivre son état et ouvrir les résultats. Cliquer sur une répétition déplace la lecture au bon instant. |
| LOC-11 | Travailler une profondeur choisie | Prendre une répétition du même clip comme cible et régler une tolérance. L'interface indique les écarts signés au point bas, ouvre chaque passage et propose une consigne pour la série suivante. Les écarts exigent la visibilité du même côté. |
| LOC-12 | Filmer depuis le Mac | Ouvrir la webcam après autorisation dans le navigateur, cadrer, enregistrer jusqu'à 60 secondes sans son, puis lancer la même analyse que pour un fichier. Fermer la caméra arrête la capture. |
| LOC-13 | Conserver un bilan | Exporter les mesures et la synthèse de la série en JSON sans embarquer la vidéo, les coordonnées du squelette ou le lien vers l'aperçu. |
| LOC-14 | Recevoir un conseil après la série | Afficher les critères observés, un point réussi s'il est mesurable et une priorité à essayer sur la série suivante. Le conseil ouvre une comparaison au bon instant. |

Les formats de prise en charge doivent être déclarés d'après les essais. Les deux fichiers DJI de départ sont des MP4 encodés en HEVC, proches de 30 images/s. Le premier est en paysage 3840 × 2160 et le second en portrait 2160 × 3840. Ce jeu couvre deux orientations d'image, indépendamment de l'angle de prise de vue du mouvement.

## 3. Architecture locale

```mermaid
flowchart LR
    V["Fichier vidéo sur le Mac"] --> C["CLI Python"]
    C --> O["Décodage OpenCV"]
    O --> P["Estimation de pose MediaPipe"]
    M["Modèle Lite en cache"] --> P
    P --> S["Angles du genou et cycles de squat"]
    S --> T["Bilan dans le terminal"]
    S --> J["Export JSON facultatif"]
    P -.-> L["Points de pose horodatés"]
    L -.-> I["Lecteur vidéo et superposition dans le navigateur"]
    S -.-> I
```

Les flèches en pointillé indiquent l'interface et les données de pose à ajouter.

| Couche | Fichier actuel | Responsabilité |
|---|---|---|
| Interface | `src/sportvision_ai/main.py` | Lire les arguments, vérifier les chemins, lancer l'analyse, afficher le résultat et l'exporter. |
| Capture | `src/sportvision_ai/capture/video_reader.py` | Ouvrir les vidéos, lire leurs métadonnées et libérer correctement le décodeur. |
| Estimation de pose | `src/sportvision_ai/pose_video.py` | Charger le modèle Lite, traiter un échantillon d'images, sélectionner un côté visible et émettre un angle du genou horodaté ou une mesure absente. |
| Analyse | `src/sportvision_ai/squat.py` | Appliquer les règles de comptage à des signaux horodatés. Cette couche peut être testée avec des angles construits à la main. |
| Vérifications | `tests/` | Tester l'ouverture des fichiers, la géométrie, les répétitions incomplètes, la perte de pose et les sorties de la commande. |

### Traitement et données

- La cible d'échantillonnage est d'environ 15 images/s pour les prises à 30 images/s. OpenCV lit le flux et les images envoyées au modèle sont redimensionnées à 720 pixels maximum sur le côté long. Conserver le rapport largeur/hauteur et les timestamps de source quand ils sont exploitables.
- MediaPipe détecte la hanche, le genou et la cheville. L'angle est calculé dans le plan de l'image. Le côté suivi et le cadrage influencent l'estimation.
- Une médiane courte lisse le signal. Une répétition complète franchit successivement un seuil haut, un seuil bas, puis le seuil haut. Les valeurs initiales de 158° et 115° sont des seuils de détection. Elles demandent une validation sur des clips annotés.
- Le seuil initial de 65 % classe la disponibilité du signal sur les images analysées. Cette proportion mesure la couverture du suivi, indépendamment de la justesse du comptage ou du cadrage de profil.
- La commande renvoie un bilan terminal et, si demandé, un JSON avec le statut, les métadonnées et les répétitions horodatées. Un résultat existant ne doit pas être écrasé par défaut. Prévoir ensuite un numéro de version de format et la provenance du résultat pour comparer les exécutions.
- Le code et les dépendances verrouillées sont dans le dépôt. Le modèle Lite est conservé dans `data/models/` avec contrôle de son empreinte. Les vidéos peuvent rester dans leur emplacement d'origine. Les rapports de recette peuvent rester dans `data/processed/`, ignoré par Git.

### Interface vidéo et comparaison

- Servir une page depuis FastAPI, en écoute locale sur `127.0.0.1`. Une lecture d'analyse produit à la fois le bilan et une trace locale de pose. La trace contient le timestamp source, l'identifiant de chaque point, les coordonnées normalisées dans l'image orientée et la visibilité fournie par le modèle. La lecture, le clic sur une répétition et la comparaison réutilisent cette trace.
- Superposer les points et segments sur un calque redimensionné avec le lecteur. Tenir compte de la rotation et des bandes autour de l'image. Le calque doit rester aligné en paysage, en portrait et pendant les sauts de lecture. Un manque prolongé de points reste visible comme tel.
- Afficher le nombre de répétitions, une liste cliquable, le point bas et les mesures de la répétition sélectionnée. L'écran de comparaison montre deux images de la même phase côte à côte, avec leurs points, leurs angles et l'écart chiffré. Aligner la descente et la remontée par phase avant de comparer leurs mesures.
- Commencer par une répétition choisie par l'utilisateur dans le même clip, pour garder le cadrage comparable. Cette référence permet de comparer deux exécutions. Une référence technique annotée pourra être ajoutée ensuite, avec sa provenance, son angle de prise de vue et ses critères. Les mesures dépendent de la perspective et de la visibilité des points.
- Une fois que l'utilisateur active son objectif de profondeur, l'angle interne du genou estimé au point bas de la référence devient sa cible pour le clip. L'angle s'ouvre quand le genou se fléchit moins. La tolérance est un choix de comparaison réglable, avec une valeur initiale de ±10°. Signaler les points bas non comparables et écarter ces répétitions du bilan. La consigne concerne la régularité par rapport au point bas choisi.
- Vérifier la lecture des clips DJI HEVC dans le navigateur retenu. Si elle échoue, produire un aperçu vidéo local compatible en conservant l'alignement temporel. Le fichier d'origine reste intact.
- L'import et la capture webcam partagent un traitement. Le serveur crée un aperçu H.264 local avec FFmpeg et utilise ses images et ses timestamps pour générer la trace affichée. La webcam n'enregistre qu'après une action de l'utilisateur et libère la caméra en fin de capture.
- Le coach compare le point bas et la durée de descente à une répétition représentative du même clip. Il exige au moins trois répétitions comparables sur le même côté et s'abstient lorsque les données sont insuffisantes. Les seuils de variation servent à choisir un passage à revoir. Les repères généraux d'exécution viennent du [guide du squat au poids du corps de l'ACE](https://www.acefitness.org/resources/everyone/exercise-library/135/bodyweight-squat/).

### Évolution vers l'analyse en direct

L'aperçu webcam et l'analyse après enregistrement constituent le premier
jalon. Pour le comptage pendant l'effort, réutiliser le compteur incrémental
sur les angles horodatés. Mesurer la latence et la cadence sur le M1 avant de
choisir le transport vidéo. Le compteur doit repartir proprement après une
pause ou un changement de flux et traiter les pertes de pose comme en
analyse différée. Valider le trajet sur caméra réelle et comparer son compte
à celui de la même série enregistrée.

## 4. Recette sur les vidéos DJI

Les deux vidéos fournies par le porteur du projet sont des **clips de recette privés**. L'essai valide d'abord la lecture et le comportement de la commande. Le comptage nécessite une comparaison visuelle. Deux clips permettent de diagnostiquer la première version, avec une validation plus large à mener sur d'autres prises.

| Clip | Durée | Squats observés | Squats détectés | Images exploitables | Temps total observé |
|---|---:|---:|---:|---:|---:|
| DJI 0027 · paysage | 24,8 s | 7 | 7 | 99,7 % | 43,1 s |
| DJI 0028 · portrait | 22,8 s | 7 | 7 | 100 % | 26,0 s |

Les deux fichiers d'origine ont été analysés hors ligne sur le Mac. Le contrôle
visuel, effectué sur une planche à deux images par seconde, confirme sept
cycles complets par clip. Le compteur a ignoré la mise en place et le retour
vers la caméra. Le clip portrait montre mieux les pieds et servira de premier
exemple à rejouer. Le clip paysage reste utile pour tester un cadrage plus serré.

Les temps sont issus d'une exécution par fichier, avec d'autres traitements
vidéo actifs pendant une partie de l'essai. Ils donnent un ordre de grandeur.
Les angles et durées produits pour chaque répétition restent à comparer à des
annotations image par image. Cette recette valide le comptage sur ces deux
prises. Une validation plus large devra inclure des prises de vue différentes
et des amplitudes variées.

### Protocole reproductible

1. Relever le codec, la résolution, la cadence et la durée. Lancer la commande individuellement sur les deux fichiers originaux, avec un export JSON dans le dossier local ignoré par Git.
2. Relever à la main le nombre de cycles complets et, si possible, les instants des phases. Séparer la mise en place, les cycles complets et les cycles tronqués. Comparer les timestamps au JSON.
3. Pour chaque anomalie, indiquer si elle vient du cadrage, de la visibilité, de l'orientation, du choix du côté, du seuil de flexion ou du retour en position haute. Si la cause reste inconnue, l'indiquer et conserver l'extrait utile pour le diagnostic.
4. Avant de modifier les seuils, conserver les résultats obtenus. Après une modification, rejouer les deux clips et vérifier sur un autre clip annoté que la règle reste valable ailleurs.
5. Conserver dans Git les procédures, observations anonymisées et tests synthétiques. Garder les fichiers DJI et les captures extraites en local. Pour la CI, utiliser une fixture courte générée ou une vidéo avec des droits compatibles.

## 5. Étapes de développement

| Jalon | Livrable | Condition de clôture |
|---|---|---|
| M0 · Outil local | CLI, lecteur, estimation de pose Lite, compteur, bilan et export JSON. | Clone neuf utilisable après installation et obtention du modèle, commande documentée et tests Python verts. |
| M1 · Recette DJI | Mesures de temps et de couverture, vérification visuelle et comparaison avec le compteur sur les deux fichiers d'origine. | Écarts consignés et classés. Si un clip respecte le protocole de prise de vue, tout écart de comptage doit être compris avant de déclarer la V1 validée. |
| M2 · Fiabilité | Corriger les écarts reproductibles, couvrir les pertes de pose, éprouver les formats smartphone et gérer les échecs de décodage. Ajouter une fixture vidéo courte et la CI. | Comptage exact sur les clips conformes de recette, comportement attendu sur les autres, contrôles GitHub verts. |
| M3 · Points du corps | Conserver les points horodatés et les afficher sur la vidéo avec les segments associés. | La superposition reste alignée sur les deux clips DJI et masque les mesures incertaines. |
| M4 · Interface locale | Choisir le fichier, lancer l'analyse, lire la vidéo et naviguer par répétition. | Le parcours se fait depuis la page locale. Le clic sur une répétition affiche le bon passage et ses mesures. |
| M5 · Comparaison de gestes | Choisir une répétition de référence et comparer les mêmes phases avec images annotées et écarts chiffrés. | Comparer une répétition à elle-même donne un écart nul. Une mesure manquante est signalée. |
| M6 · Carnet et Supabase | Ajouter séances, exercices, charge saisie, répétitions détectées et confirmées, historique. Introduire Supabase pour la synchronisation quand le besoin est validé. | Résultat conservé après reconnexion, correction manuelle indépendante du résultat brut, isolation entre deux comptes vérifiée. |
| M7 · Approfondissement ML | Constituer un jeu de données annoté et comparer un classificateur de phases, puis un modèle temporel, aux règles actuelles. | Comparaison reproductible sur des séances mises de côté, avec exactitude, refus, erreur temporelle et latence. |
| M8 · Autres exercices et sports | Ajouter un second exercice, puis étudier la course et le tennis avec des protocoles dédiés. | Chaque analyse dispose de mesures et de critères d'acceptation propres. |

Pour le jalon ML, constituer les jeux d'essai par séance et par personne dès que le volume le permet. La même vidéo ou des extraits d'une même séance restent dans le même lot. Garder un lot final gelé, signaler le taux de refus et vérifier que le nouveau modèle améliore la qualité sur des clips qu'il n'a jamais vus.

## 6. Tests, GitHub et organisation avec Codex

| Niveau | Couverture | Exécution |
|---|---|---|
| Unitaires Python | Angles connus, points confondus, deux cycles complets, cycles partiels, interruptions, signal vide et limites de seuil. | Chaque pull request. |
| CLI | Chemin invalide, rapport écrit avec le bon statut, rapport existant protégé, suivi insuffisant. | Chaque pull request. |
| Intégration vidéo | Petite fixture lisible, absence de pose, fichier corrompu, horodatage et rotation. Exécuter un parcours avec le modèle réel sur une fixture autorisée. | Sur les modifications de capture, pose ou dépendances. |
| Interface et comparaison | Alignement des points en portrait et paysage, saut de lecture, faible visibilité, deux répétitions de durée différente et comparaison d'une répétition avec elle-même. | Sur les modifications du lecteur, du format de trace ou du calcul d'écarts. |
| Recette réelle | Clips privés DJI puis autres vidéos filmées à des hauteurs, distances et angles différents. Comptage manuel et écarts de temps. | Sur le Mac après tout changement de règles, modèle ou décodage. |
| Tests de synchronisation | Migrations, accès inter-comptes, droits de lecture et d'écriture, réconciliation des modifications et suppression. | Au jalon Supabase sur une pile de test dédiée. |

**Workflow GitHub**

- `main` est la branche de référence. Intégrer le travail en cours depuis `feature/video-reader` par pull request. Pour les évolutions, une issue testable et une branche courte par changement, par exemple `codex/012-squat-angle`.
- Chaque PR relie son issue, présente le comportement visible, les tests réellement exécutés et les limites restant à vérifier. Garder les clips privés hors des branches, des rapports CI et des pièces jointes de PR.
- La CI couvre d'abord l'outil local avec `uv sync --locked`, Ruff et pytest. Exiger les checks opérationnels sur `main` et activer les protections de fusion disponibles. Épingler les actions tierces à un SHA et limiter les droits des workflows. Le mainteneur relit et fusionne les PR après vérification.

**Travail avec Codex**

- Une tâche Codex par issue. Utiliser des branches ou worktrees distincts quand des tâches avancent en parallèle. Fusionner d'abord les interfaces communes si plusieurs changements en dépendent.
- Mettre dans `AGENTS.md` la carte du dépôt, les commandes de démarrage et de test, la définition d'une PR terminée et les consignes pour garder les vidéos privées. L'agent d'implémentation décrit ses décisions et l'agent de revue vérifie les cas limites et les preuves de test.
- Pour apprendre, le porteur du projet reproduit le calcul ou peut expliquer l'algorithme avant de fusionner la PR. Codex intervient aussi pour construire des signaux de test et aider à diagnostiquer les écarts.
- Une PR est terminée quand ses critères sont démontrés, que les tests pertinents passent, qu'une régression a un test dédié, que le mode d'emploi est à jour et que le mainteneur a relu le changement.

Références : [Consignes Codex avec AGENTS.md](https://learn.chatgpt.com/docs/agent-configuration/agents-md) · [Branches protégées GitHub](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

## 7. Carnet, API de planification et Supabase

Le carnet, l'API `/api/v1` et la CLI `sportvision-train` sont disponibles.
Le serveur utilise SQLite en mode local. En mode Supabase, il transmet le
jeton de l'utilisateur à la Data API, qui applique les politiques RLS.
Les plans et les réalisations sont deux enregistrements liés. Les
statistiques utilisent les réalisations, et l'API de contexte renvoie
la période, des agrégats, les séances récentes et les plans à venir.
Le skill `sportvision-planning` apprend à l'agent à utiliser ces commandes
pour proposer des séances à partir de l'historique.

Supabase reste le choix pour une évolution synchronisée. Le moteur Python local demeure une entrée utilisable du produit. Le premier besoin côté données est d'enregistrer un journal de séries avec charge et répétitions confirmées, indépendamment des résultats automatiques.

| Composant futur | Responsabilité |
|---|---|
| Interface web Python | FastAPI et pages adaptées au téléphone pour consulter le carnet, créer une séance et corriger le compte. |
| Supabase Auth et Postgres | Comptes, catalogue d'exercices, séances, séries et analyses versionnées. Séparer le résultat détecté de la valeur confirmée. Utiliser des migrations SQL et isoler chaque compte par RLS avec droits explicites. |
| Supabase Storage | Bucket privé si le produit propose ensuite la synchronisation de vidéos. Chemins réservés à l'utilisateur, liens de lecture de courte durée et purge testée. |
| Worker Python | Si l'analyse est hébergée, réutiliser le moteur local derrière un traitement asynchrone avec réservations, reprises et protection contre les doublons. |
| Préproduction et production | Environnements distincts, clés sensibles côté serveur, données fictives en CI, restauration et effacement vérifiés avant publication. |

L'activation du stockage distant des vidéos demande un choix de produit sur la rétention, le coût et la confidentialité. Le premier scénario Supabase peut synchroniser uniquement les résultats et le carnet.

Références : [RLS Supabase](https://supabase.com/docs/guides/database/postgres/row-level-security) · [Contrôle d'accès Storage](https://supabase.com/docs/guides/storage/security/access-control) · [Tests Supabase](https://supabase.com/docs/guides/local-development/testing/overview)
