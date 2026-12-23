# NightfarerPort

Portage des personnages d'Elden Ring Nightreign vers Elden Ring, avec Mod Engine 3 et Seamless Co-op.
Les 10 personnages sont des classes de depart supplementaires, avec leur tenue, leur arme de base, leurs enchainements, leur
competence, leur technique ultime et leur passif. Tous ont ete crees et joues en jeu, hors ligne et en solo ; la coop n'a pas ete testee.

## En jeu
- **Competence** : maintenir la touche d'interaction (E) et appuyer sur la commande L2 (competence d'arme).
- **Technique ultime** : maintenir la touche d'interaction (E) et appuyer sur la commande R2 (attaque puissante).
- Deux icones sous les barres indiquent ce qui est pret. La jauge d'ultime se remplit en combattant.
- Le personnage est reconnu a sa classe de depart : une partie creee avant l'ajout des armes de Nightreign garde ses anciennes armes.

| Personnage | Competence | Ultime | Passif |
|---|---|---|---|
| Rodeur (Wylder) | Grappin | Pieu brutal | Sixieme sens |
| Gardien (Guardian) | Tourbillon | Ailes salvatrices | Garde d'acier |
| Oeil percant (Ironeye) | Marque | Tir unique (3 fleches) | Vision d'aigle |
| Duchesse (Duchess) | Repetition | Grand final | Pose grandiose |
| Forban (Raider) | Riposte | Stele totemique | Hargne guerriere |
| Revenante (Revenant) | Invocation d'esprit | Marche immortelle | Necromancie |
| Anachorete (Recluse) | Cocktail magique | Aria sanglante | Defense elementaire |
| Executeur (Executor) | Epee maudite | Aspects du Creuset : bete | Tenacite |
| Erudit (Scholar) | Analyse | Communion | Artisanat |
| Fossoyeuse (Undertaker) | Transe | Malediction abjecte | Confluence |

## Ecarts connus avec Nightreign
- Pas la jauge ronde de Nightreign : seulement ses icones, comme effets sous les barres. Des bruitages manquent, dont ceux de la bete.
- La forme de bete dure 25 s (duree choisie, celle de Nightreign n'a pas ete trouvee). Un nouvel ultime, ou L2, y met fin.
- Revenante : un seul esprit de la famille par repos et pres d'une stele d'invocation, puis des spectres. Pas de lyre. Sebastian est un squelette.
- Les fleches de l'Oeil percant se consomment. Sa dague de secours et le saut rapide de la Duchesse viennent d'Elden Ring.
- Communion : version approchee (allies lies +25 % de degats, soin a chaque coup). Anachorete : element absorbe au hasard.
- Non portes : cape de la Duchesse, yeux lumineux de la Fossoyeuse en transe, tissus 5081 et 5091, modeles 5062 et 6012, ultimes en l'air.

Ce depot ne contient aucun fichier des jeux. Il faut posseder les deux jeux et extraire ses propres fichiers.

## Installation
1. Installer [me3](https://github.com/garyttierney/me3/releases) 0.14.0 ou plus recent.
2. Copier le dossier `SeamlessCoop` (Seamless Co-op) dans `natives/` et definir `cooppassword` dans son `ersc_settings.ini`.
3. Controler : `.\launch.ps1 -CheckOnly` (ajouter `-GameDir "<dossier Game>"` si besoin). Lancer : `.\launch.ps1`.

Toujours passer par `launch.ps1`, pas par un double-clic sur le `.me3` : le script ajoute `--no-boot-boost`,
sans quoi me3 0.14.0 plante au demarrage avec Elden Ring 1.17.2.

`start_online = false` doit rester dans `NightfarerPort.me3`. Tous les joueurs doivent avoir les memes fichiers dans `mod/`.

## Outils (Python 3.12+, `pip install cryptography pillow numpy`)
- `tools/extract.py` : lit les archives des jeux sans rien y ecrire. Placer dans `tools/keys/` les cles et listes
  de [BinderKeys](https://github.com/JKAnderson/BinderKeys), renommees `nr_<archive>.pem/.txt` et `er_<archive>.pem/.txt`.
- `tools/analyze.py` : liste les materiaux absents d'Elden Ring et les os de chaque tenue.
- `tools/convert.py` : convertit une ou plusieurs tenues (`mod/parts`, `mod/material`) ; remplace les shaders absents
  d'Elden Ring et ajoute les textures partagees manquantes.
- `tools/portraits.py` : ajoute les illustrations des personnages a l'ecran de choix des classes (`mod/menu`).
  A lancer avant `classes.py`.
- `tools/flver.py` : reecrit les maillages dans l'organisation d'Elden Ring (utilise par `convert.py`).
- `tools/classes.py` : ajoute les personnages aux classes de depart (stats, tenue, armes, textes en 15 langues) ;
  ecrit `mod/regulation.bin` et `mod/msg`. Les 12 classes d'origine restent inchangees.
- `tools/beast.py` : transforme la creature c0010 (la bete) en tenue 5971 et en animations de joueur ; puis `convert.py ... 5971`.
- `tools/moveset.py` : enchainements de Nightreign ; `tools/skills.py` : competences, ultimes et passifs (regles dans `skilldata.py`,
  graphe d'animation dans `skillgraph.py`, script du jeu dans `nightfarer.lua`). A lancer dans l'ordre : `moveset.py`, `classes.py`, `skills.py`.
- `tools/hkx.py`, `tools/tagfile.py`, `tools/fxr.py` : squelettes et animations, graphe de comportement, effets visuels.
- `tools/regulation.py` : lecture et ecriture de `regulation.bin` et des textes (demande Node.js 22.15+).

IDs ajoutes pour le heros n (1 = Wylder), classe c = 11 + n : `CharaInitParam` 3000+c, 3100+2c, 3101+2c ;
`BaseChrSelectMenuParam` 2000+c ; `CharMakeMenuListItemParam` 100200+c ; `EquipParamProtector` 9500100+10000(n-1) ;
textes 288100+c et 298000+c ; images `MENU_Ch_13` a `MENU_Ch_22` (`imageId` 17+n). Aucun objet (`EquipParamGoods`) n'est touche : Seamless Co-op s'en sert.
En coop, tous les joueurs doivent avoir exactement le meme dossier `mod`.

Competences : `SpEffectParam` 9700000 a 9700532 ; `Bullet` 97000010 a 97000050, 97100000+ (fleches), 97200000+ (bete) ;
`AtkParam` ceux de Nightreign +200000000, 880000000+ pour la bete ; comportements : numeros 6xxx/7xxx de Nightreign decales en 8xxx/9xxx,
fleches 600-799, bete 9900-9918 ; `LockCamParam` 1500 ; `EquipParamProtector` 9690000 a 9690300 ; effet visuel 9700370 ;
icones d'effet 20801 a 20834 ; animations a289 a a299, a382 a a396 ; points d'accroche 320 a 334 (bete) et 998.

Les IDs sont suivis dans `docs/registre_ids.csv`.
