# Catalogue de musculation

La [bibliothèque dans l'app](http://127.0.0.1:8765/entrainements#bibliotheque)
propose 129 mouvements de renforcement, de mobilité, d’étirement et
d’équilibre. Elle distingue la cible principale des zones sollicitées
secondairement. Le catalogue complet est maintenu dans
[`exercise_catalog.json`](../src/sportvision_ai/training/exercise_catalog.json).
Les tableaux documentent la feuille de route vidéo de départ.

Le classement estime la facilité avec une seule caméra fixe, une personne
et les articulations utiles visibles. Un signal 2D exploitable permet de
compter des cycles ou d’examiner un angle dans l’image. Pour donner un retour
technique, il faut aussi valider le signal sur des clips annotés, avec des
prises de vue, des morphologies et des exécutions différentes.

## Disponible dans SportVision AI

| Exercice | Vue à tester | Signal ou point à valider |
|---|---|---|
| Squat au poids du corps | Profil | Répétitions, point bas et tempo |

## Candidats prioritaires pour l’analyse vidéo

| Exercice | Vue à tester | Signal ou point à valider |
|---|---|---|
| Fente arrière | Profil, même côté sur toute la série | Flexion du genou avant et retour debout |
| Fente statique | Profil | Descente et remontée du bassin |
| Extension des mollets debout | Profil, pieds dans le cadre | Montée et descente du talon |
| Pont fessier | Profil, au niveau du sol | Montée et descente du bassin |
| Pompes | Profil | Flexion du coude et position du tronc |
| Pompes sur les genoux | Profil | Flexion du coude et ligne épaule–hanche–genou |
| Tractions en pronation | Profil ou trois quarts, barre et tête visibles | Angle du coude et montée du buste |
| Curl biceps avec haltères | Profil, bras proche de la caméra | Flexion du coude et déplacement du bras |
| Élévations latérales avec haltères | Face | Élévation du bras par rapport au buste |
| Élévations frontales avec haltères | Profil | Élévation du bras par rapport au buste |
| Crunch au sol | Profil, au niveau du sol | Variation d’inclinaison du haut du buste |
| Gainage ventral sur les avant-bras | Profil | Durée du maintien et visibilité de la ligne du corps |

## Planifiables dans le carnet, analyse à valider ensuite

| Exercice | Vue à tester | Signal ou point à valider |
|---|---|---|
| Goblet squat | Profil | Valider la pose avec la charge devant le buste |
| Squat arrière à la barre | Profil | Valider le suivi malgré la barre et les disques |
| Squat avant à la barre | Profil | Valider la visibilité du buste et les repères sous charge |
| Montée sur step | Profil, support visible | Distinguer le pied de travail et les changements de côté |
| Presse à cuisses | Profil, machine dégagée | Vérifier que la machine laisse le genou visible |
| Soulevé de terre roumain | Profil | Valider le suivi de la charnière de hanche et de la charge |
| Soulevé de terre à la barre | Profil | Distinguer les départs du sol et le retour debout |
| Hip thrust à la barre | Profil, hanche dégagée | Vérifier la visibilité de la hanche derrière les disques |
| Développé couché à la barre | Profil, coude visible | Valider les occultations du banc et de la barre |
| Développé couché avec haltères | Profil ou trois quarts | Vérifier que les poignets et les coudes restent visibles |
| Développé épaules avec haltères | Face | Contrôler la visibilité des poignets au-dessus de la tête |
| Dips aux barres parallèles | Profil | Valider que les barres laissent le coude et l’épaule visibles |
| Tractions en supination | Profil ou trois quarts | Compter le cycle et confirmer la prise séparément |
| Rowing unilatéral avec haltère | Profil du bras actif | Valider le suivi du coude malgré le banc et le buste |
| Tirage vertical à la poulie | Face, machine dégagée | Valider le suivi des coudes et des poignets |
| Extension triceps à la poulie | Profil, coude dégagé | Valider la visibilité du bras près de la poulie |
| Gainage latéral sur l’avant-bras | Face au buste | Séparer les maintiens gauche et droit |

## Bases publiques

- Le modèle utilisé par SportVision détecte 33 repères anatomiques. Les propositions d'angle, de phase et de durée ci-dessus décrivent des règles propres à SportVision. [MediaPipe Pose Landmarker](https://developers.google.com/edge/mediapipe/solutions/vision/pose_landmarker)
- RepCount documente des répétitions avec instants de début et de fin. L'article montre notamment les squats, les pompes, les élévations frontales et les tractions. [RepCount](https://svip-lab.github.io/dataset/RepCount_dataset) · [Article TransRAC](https://openaccess.thecvf.com/content/CVPR2022/papers/Hu_TransRAC_Encoding_Multi-Scale_Temporal_Correlation_With_Transformers_for_Repetitive_Action_Counting_CVPR_2022_paper.pdf)
- Fit3D fournit des références multi-vues et des segmentations de répétitions sur 47 mouvements. Un autre jeu de recherche publié décrit également le curl avec haltères et la fente arrière. Les pages de publication permettent de vérifier les conditions avant toute réutilisation de clips. [Fit3D](https://fit3d.imar.ro/fit3d) · [Étude Smart Health](https://escholarship.org/content/qt68z8p1x8/qt68z8p1x8_noSplash_75dede52134ade45f41ed08a3f784ca1.pdf)

## Préparation générale pour la course

- La collection **Course · pieds, chevilles et mollets** rassemble des
  exercices de voûte plantaire, des mouvements de cheville contre élastique,
  des relevés de pointes, des variantes de travail du mollet, des exercices
  d’équilibre et des étirements. La collection **Course · hanches et jambes**
  regroupe d’autres options à intégrer à une séance.
- Il s’agit d’une sélection de préparation générale. L’essai publié sur le
  renforcement du pied porte sur les blessures liées à la course dans leur
  ensemble. Pour une douleur au tibia qui persiste ou s’aggrave, le NHS
  recommande de demander un avis. [Programme AAOS](https://www.orthoinfo.org/bodypart/foot-ankle/foot-and-ankle-conditioning-program/) · [Essai sur le renforcement du pied](https://pubmed.ncbi.nlm.nih.gov/33156692/) · [Repères du NHS](https://www.nhs.uk/conditions/shin-splints/)
