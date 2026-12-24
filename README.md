# Nightreign Port

> ## A lire avant tout
> - **Il faut posseder sa propre copie des deux jeux**, installee sur l'ordinateur : *Elden Ring* (avec *Shadow of the Erdtree*) **et**
>   *Elden Ring Nightreign*. En coop, c'est vrai pour **chaque joueur**.
> - **Ce depot ne contient aucun fichier des jeux** : ni modele, ni texture, ni son, ni donnee. L'installateur fabrique le mod sur votre
>   ordinateur, a partir de vos copies, sans modifier les dossiers des jeux et sans rien envoyer.
> - **Ne partagez pas le dossier `mod/` une fois fabrique** : il contient des donnees tirees des jeux. Partagez le lien du projet ; chacun
>   fabrique le sien.
> - **Jamais sur les serveurs officiels.** Le mod se joue hors ligne ou avec Seamless Co-op, Easy Anti-Cheat eteint, en lancant toujours
>   `launch.ps1`. Un jeu modifie connecte aux serveurs de FromSoftware peut faire bannir le compte.
> - **Projet de fan, gratuit et non officiel**, sans lien avec FromSoftware, Bandai Namco ni l'auteur de Seamless Co-op, et sans leur
>   approbation. *Elden Ring* et *Nightreign* sont des marques de leurs proprietaires.
> - **Fourni tel quel, sans garantie, a vos risques.** `launch.ps1` copie vos sauvegardes dans `_backup/` a chaque lancement ; gardez-en aussi une a part.
>
> **English** - You must own and have installed your own copies of *Elden Ring* (with *Shadow of the Erdtree*) **and** *Elden Ring Nightreign*;
> in co-op, so must every player. This repository contains no game files: the installer builds the mod on your computer from your own copies.
> Do not redistribute the resulting `mod/` folder. Never use it on the official servers. Free, unofficial fan project, not affiliated with or
> endorsed by FromSoftware, Bandai Namco or the author of Seamless Co-op. Provided as is, without warranty, at your own risk.

Portage des personnages d'Elden Ring Nightreign vers Elden Ring, avec Mod Engine 3 et Seamless Co-op.
Les 10 personnages sont des classes de depart supplementaires, avec leur tenue, leur arme de base, leurs enchainements, leur
competence, leur technique ultime et leur passif. Tous ont ete crees et joues en jeu, hors ligne et en solo ; la coop n'a pas encore ete testee.

## En jeu
- **Competence** : maintenir la touche d'action et presser la gachette gauche (A + LT), ou **T** au clavier.
- **Technique ultime** : maintenir la touche d'action et presser la gachette droite (A + RT), ou **G** au clavier.
- **Sprint** : cliquer le stick gauche en courant ; cliquer encore, ou s'arreter, y met fin.
- Les jauges rondes de Nightreign montrent ce qui est pret. Celle de l'ultime se remplit en combattant.
- **Releve** : un heros sans vie rampe un moment ; ses allies le relevent en le frappant.
- **Escalade** : sauter contre un rebord pour s'y hisser, contre un mur pour y rebondir.
- **Chutes** : aucune ne blesse ni ne tue sur un sol normal, a toute hauteur. Les gouffres du jeu restent mortels.
- Le personnage est reconnu a sa classe de depart : une partie creee avant l'ajout des armes de Nightreign garde ses anciennes armes.

Chacun de ces points se regle dans `natives/Nightfarer/nightfarer.ini` : `fall_damage`, `climbing`, `sprint`, `revive`,
`unlimited_spirits`, `infinite_arrows`, `gauges`, `skill_key`, `ultimate_key` et `log`. En coop, tous les joueurs doivent avoir le meme fichier.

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

### Details utiles
- **Rodeur** : une fois par repos, un coup mortel declenche sa vraie esquive de Nightreign, et il garde la vie qu'il avait.
- **Oeil percant** : fleches illimitees, tirs rapides en visee verrouillee. Sa marque est la croix rouge ; elle retient les degats recus, puis
  se brise. Son ultime frappe deux fois.
- **Forban** : la stele reste 20 s, on peut monter dessus.
- **Revenante** : son ultime rend ses allies proches immortels et releve d'un coup ceux qui sont a terre (30 m).
- **Executeur** : parer rapporte des points ; a 50, l'epee maudite se revele. L2 met fin a la posture.
- **Erudit** : plus il utilise un objet, plus il est fort (deux niveaux, visibles a l'effet et non au nom). Le compte repart a zero avec le jeu.
- **Fossoyeuse** : transe de 8 s ; avec la jauge pleine, tenir la competence puis presser la gachette droite donne une transe amelioree de 15 s
  qui esquive seule. L'ultime d'un allie lui offre le sien pendant 4 s (45 m), sans vider sa jauge.

## Jouer en coop (Seamless Co-op)
- Tous les joueurs doivent avoir les memes dossiers `mod` et `natives/Nightfarer`, et la meme version de Seamless Co-op.
- Le mod ne modifie aucune ligne de donnees que Seamless Co-op modifie : c'est verifie dans la memoire du jeu en cours (objets, effets, roles).
- Chaque ordinateur ne calcule que pour son propre joueur. Les effets poses sur les ennemis et les allies passent par le jeu, comme ceux
  d'Elden Ring.
- A regarder en priorite lors d'un premier essai : la releve, l'ultime de la Revenante sur un allie a terre, l'ultime offert a la Fossoyeuse,
  la marque d'Oeil percant frappee a plusieurs, la Communion de l'Erudit, les esprits de la Revenante vus par un allie, l'allie sur la stele.

## Ecarts connus avec Nightreign
- La coop n'a pas ete testee (voir plus haut ce qu'il faut regarder).
- Necromancie : l'ennemi vaincu est remplace par un spectre, au lieu de se relever lui-meme pendant une minute.
- La marque d'Oeil percant se brise quand l'ennemi a perdu un dixieme de sa vie, et lui en retire 6 % : ces valeurs sont choisies, celles de
  Nightreign ne sont ecrites nulle part dans ses donnees.
- La forme de bete dure 25 s (duree choisie, celle de Nightreign n'a pas ete trouvee). Un nouvel ultime, ou L2, y met fin.
- Quelques effets visuels demandent des shaders absents d'Elden Ring (s82040, s82045, s83220, s83250, s84150) et peuvent manquer.
- Les niveaux restent ceux d'Elden Ring : les runes montent les attributs un a un, et non tout le personnage d'un coup.
- Les armes communes aux deux jeux gardent les temps d'enchainement d'Elden Ring ; les armes de depart ont ceux de Nightreign.

## Installation
Il faut vos propres copies d'Elden Ring (avec Shadow of the Erdtree) et d'Elden Ring Nightreign, installees et a jour, 16 Go libres, [Python](https://www.python.org) 3.12+ et
[Node.js](https://nodejs.org) 22.15+.
1. Installer [me3](https://github.com/garyttierney/me3/releases) 0.14.0 ou plus recent.
2. Copier le dossier `SeamlessCoop` (Seamless Co-op) dans `natives/` et definir `cooppassword` dans son `ersc_settings.ini`.
3. Fabriquer le mod : `python -m pip install cryptography pillow numpy`, puis double-cliquer `1-installer.bat` (ou `python tools/install.py`). Les jeux sont trouves par Steam
   (sinon `--er "<dossier Game>"` et `--nr "<dossier Game>"`) et ne sont jamais modifies. A la fin, le resultat est compare a celui des
   autres joueurs : en coop, tout le monde doit avoir exactement les memes fichiers.
4. Jouer : double-cliquer `2-jouer.bat` (ou `.\launch.ps1`). `.\launch.ps1 -CheckOnly` controle tout sans lancer le jeu.

L'ecran titre affiche le lettrage de Nightreign, « Nightreign Port », la version et l'auteur quand le mod est charge. Le lettrage vient de la bibliotheque Steam ; s'il n'y est pas, l'ecran
titre reste celui d'Elden Ring et le mod fonctionne quand meme.

Toujours passer par `2-jouer.bat` ou `launch.ps1`, pas par un double-clic sur le `.me3` : le script ajoute `--no-boot-boost`,
sans quoi me3 0.14.0 plante au demarrage avec Elden Ring 1.17.2.

`start_online = false` doit rester dans `NightreignPort.me3`. Tous les joueurs doivent avoir les memes fichiers dans `mod/`.

## Outils (Python 3.12+, `pip install cryptography pillow numpy`)
- `tools/install.py` : enchaine tous les autres. `--sceller` (auteur) enregistre les empreintes du resultat dans `docs/empreintes.json`.
- `tools/extract.py` : lit les archives des jeux sans rien y ecrire. Les cles viennent de l'executable du jeu, les chemins de
  `tools/chemins.txt` ; pour explorer d'autres fichiers, placer dans `tools/keys/` les listes de
  [BinderKeys](https://github.com/JKAnderson/BinderKeys), renommees `nr_<archive>.txt` et `er_<archive>.txt`.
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
- `tools/hud.py` : jauges, melange de l'Anachorete, barres des esprits ; `tools/title.py` : lettrage de l'ecran titre.
- `tools/family.py` : la famille de la Revenante ; `convert.py ... sfx` : modeles d'effets ; `convert.py ... aeg302_000` : la stele ; `tools/sound.py` : bruitages.
- `native/` : la DLL compagnon (Rust), pour ce que les fichiers du jeu ne permettent pas : escalade, jauges, touches, fleches.
  Il faut [Rust](https://rustup.rs) ; `native/build.ps1` la compile et la pose dans `natives/Nightfarer/`.
- `tools/regulation.py` : lecture et ecriture de `regulation.bin` et des textes (demande Node.js 22.15+).

IDs ajoutes pour le heros n (1 = Wylder), classe c = 11 + n : `CharaInitParam` 3000+c, 3100+2c, 3101+2c ;
`BaseChrSelectMenuParam` 2000+c ; `CharMakeMenuListItemParam` 100200+c ; `EquipParamProtector` 9500100+10000(n-1) ;
textes 288100+c et 298000+c ; images `MENU_Ch_13` a `MENU_Ch_22` (`imageId` 17+n). 
Objets (`EquipParamGoods`) : 270000 a 274010 (esprits de la Revenante) et 90000000+10 x objet + niveau (Erudit), tous nouveaux ; ceux du jeu ne
sont pas modifies, Seamless Co-op s'en sert.
En coop, tous les joueurs doivent avoir exactement le meme dossier `mod`.

Competences : `SpEffectParam` 9700000 a 9700544 (540 a 544 : effets de Nightreign dont Elden Ring emploie deja le numero) ; `Bullet` 97000010 a 97000050, 97100000+ (fleches), 97200000+ (bete) ;
`AtkParam` ceux de Nightreign +200000000, 880000000+ pour la bete ; comportements : numeros 6xxx/7xxx de Nightreign decales en 8xxx/9xxx,
fleches 600-799, bete 9900-9918 ; `LockCamParam` 1500 ; `EquipParamProtector` 9690000 a 9690300 ; effet visuel 9700370 ;
icones d'effet 20801 a 20834 ; animations a289 a a299, a382 a a396 ; points d'accroche 320 a 336 et 998 ;
`PhantomParam` 1000 ; `SwordArtsParam` 1056 ; `WepAbsorpPosParam` 3 a 11 ; textes 273000 et 274000 a 274003 ; modeles d'effets 78240 et 78880 ;
images `MENU_NF_*`.

Les IDs sont suivis dans `docs/registre_ids.csv`.
