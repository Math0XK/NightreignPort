# Nightreign Port

*[English version](README.md) (version de référence)*

> ## À lire avant tout
> - **Il faut posséder sa propre copie des deux jeux**, installée sur l'ordinateur : *Elden Ring* (avec *Shadow of the Erdtree*) **et**
>   *Elden Ring Nightreign*. En coop, c'est vrai pour **chaque joueur**.
> - **Ce dépôt ne contient aucun fichier des jeux** : ni modèle, ni texture, ni son, ni donnée. L'installateur fabrique le mod sur votre
>   ordinateur, à partir de vos copies, sans modifier les dossiers des jeux et sans rien envoyer.
> - **Ne partagez pas le dossier `mod/` une fois fabriqué** : il contient des données tirées des jeux. Partagez plutôt le projet ; chacun
>   fabrique le sien.
> - **Jamais sur les serveurs officiels.** Le mod se joue hors ligne ou avec Seamless Co-op, Easy Anti-Cheat éteint, en lançant toujours
>   `2-play.bat`. Un jeu modifié connecté aux serveurs de FromSoftware peut faire bannir le compte.
> - **Projet de fan, gratuit et non officiel**, sans lien avec FromSoftware, Bandai Namco ni l'auteur de Seamless Co-op, et sans leur
>   approbation. *Elden Ring* et *Nightreign* sont des marques de leurs propriétaires.
> - **Créé avec l'aide de l'IA.** L'intelligence artificielle a été utilisée pour créer ce mod.
> - **Fourni tel quel, sans garantie, à vos risques.** `launch.ps1` copie vos sauvegardes dans `_backup/` à chaque lancement ; gardez-en
>   aussi une à part.

Portage des personnages d'Elden Ring Nightreign vers Elden Ring, avec Mod Engine 3 et Seamless Co-op.
Les 10 personnages sont des classes de départ supplémentaires, avec leur tenue, leur arme de base, leurs enchaînements, leur
compétence, leur technique ultime et leur passif. Tous ont été créés et joués en jeu, hors ligne et en solo. Une première session de coop a
eu lieu ; les problèmes relevés sont corrigés depuis la version 0.1.1. **Ni ces corrections ni les reliques de la 0.2.0 n'ont encore été
jouées en coop**.

## Progression
**`██████████████████████████░░░░` 88 %**

Moyenne des domaines ci-dessous. Tout est jouable en solo ; il reste surtout des essais.

| Domaine | Progression | Fait | Remarques |
|---|---|---|---|
| Personnages et tenues | `██████████` | 10/10 |  |
| Armes de départ et enchaînements | `██████████` | 10/10 |  |
| Compétences | `██████████` | 10/10 |  |
| Techniques ultimes | `██████████` | 10/10 |  |
| Passifs | `█████████░` | 9/10 | la Nécromancie ne suit qu'en partie Nightreign |
| Déplacements et règles | `██████████` | 4/4 | sprint, escalade, relève, chutes |
| Reliques | `██████████` | 40/40 | quatre par personnage, et trois emplacements de talismans de plus |
| Interface | `██████████` | 4/4 | jauges, marque, barres des esprits, écran titre |
| Installateur et documentation | `██████████` | 2/2 |  |
| Essais en coop et à la manette | `░░░░░░░░░░` | 0/8 | les 7 points de coop listés plus bas, et une manette ; corrections de la première session à confirmer en coop |

## Installation
Il faut vos propres copies d'Elden Ring (avec Shadow of the Erdtree) et d'Elden Ring Nightreign, installées et à jour, 16 Go libres,
[Python](https://www.python.org) 3.12+ (cocher « Add Python to PATH ») et [Node.js](https://nodejs.org) 22.15+.
1. Installer [me3](https://github.com/garyttierney/me3/releases) 0.14.0 ou plus récent.
2. Copier le dossier `SeamlessCoop` (Seamless Co-op) dans `natives/` et définir `cooppassword` dans son `ersc_settings.ini`.
3. Fabriquer le mod : `python -m pip install cryptography pillow numpy`, puis double-cliquer `1-install.bat` (ou
   `python tools/install.py`). Les jeux sont trouvés par Steam (sinon `--er "<dossier Game>"` et `--nr "<dossier Game>"`) et ne sont jamais
   modifiés. À la fin, le résultat est comparé à celui des autres joueurs : en coop, tout le monde doit avoir exactement les mêmes fichiers.
4. Jouer : double-cliquer `2-play.bat` (ou `.\launch.ps1`). `.\launch.ps1 -CheckOnly` contrôle tout sans lancer le jeu.

Toujours passer par `2-play.bat` ou `launch.ps1`, pas par un double-clic sur le `.me3` : le script ajoute `--no-boot-boost`, sans quoi me3
0.14.0 plante au démarrage avec Elden Ring 1.17.2. `start_online = false` doit rester dans `NightreignPort.me3`.

Quand le mod est chargé, l'écran titre affiche le lettrage de Nightreign, « Nightreign Port », la version et l'auteur. Le lettrage vient de
la bibliothèque Steam ; s'il n'y est pas, le logo d'Elden Ring reste tel quel et le mod fonctionne quand même.

## En jeu
- **Compétence** : maintenir la touche d'action et presser la gâchette gauche (A + LT), ou **T** au clavier.
- **Technique ultime** : maintenir la touche d'action et presser la gâchette droite (A + RT), ou **G** au clavier.
- **Sprint** : cliquer le stick gauche en courant ; cliquer encore, ou s'arrêter, y met fin.
- Les jauges rondes de Nightreign montrent ce qui est prêt. Celle de l'ultime se remplit en combattant.
- **Relève** : un héros sans vie rampe un moment ; ses alliés le relèvent en le frappant.
- **Coups critiques** : un ennemi pris dans un coup critique encaisse aussi les coups des autres ; aucun ultime n'est perdu sur lui.
- **Lancer un ultime rend invulnérable le temps du geste**, comme dans Nightreign.
- **Tenues** : celle d'un héros protège mieux à mesure qu'il monte de niveau : 2 % de dégâts en moins tous les 12 niveaux, 20 % au plus.
- **Repos rapide** (désactivé par défaut, `quick_rest = yes`) : s'approcher d'un site de grâce découvert soigne le personnage et remplit
  ses fioles, sans s'asseoir, tant qu'aucun ennemi n'est à moins de 15 mètres. Les ennemis tués ne reviennent pas. S'asseoir reste le repos
  long, qui les ramène.
- **Escalade** : sauter contre un rebord pour s'y hisser, contre un mur pour y rebondir.
- **Chutes** : elles blessent et tuent comme dans Elden Ring. Avec `fall_damage = no`, aucune ne fait mal sur un sol normal, à toute
  hauteur, comme dans Nightreign ; les gouffres du jeu restent mortels.
- Le personnage est reconnu à sa classe de départ : une partie créée avant l'ajout des armes de Nightreign garde ses anciennes armes.

Chacun de ces points se règle dans `natives/Nightfarer/nightfarer.ini` : `fall_damage`, `climbing`, `sprint`, `revive`,
`unlimited_spirits`, `infinite_arrows`, `gauges`, `ultimate_invincibility`, `relics`, `extra_talisman_slots`, `armor_scaling`, `quick_rest`,
`skill_key`, `ultimate_key` et `log`. En coop, tous les joueurs doivent avoir le même fichier.

| Personnage | Compétence | Ultime | Passif |
|---|---|---|---|
| Rôdeur (Wylder) | Grappin | Pieu brutal | Sixième sens |
| Gardien (Guardian) | Tourbillon | Ailes salvatrices | Garde d'acier |
| Œil perçant (Ironeye) | Marque | Tir unique | Vision d'aigle |
| Duchesse (Duchess) | Répétition | Grand final | Pose grandiose |
| Forban (Raider) | Riposte | Stèle totémique | Hargne guerrière |
| Revenante (Revenant) | Invocation d'esprit | Marche immortelle | Nécromancie |
| Anachorète (Recluse) | Cocktail magique | Aria sanglante | Défense élémentaire |
| Exécuteur (Executor) | Épée maudite | Aspects du Creuset : bête | Ténacité |
| Érudit (Scholar) | Analyse | Communion | Artisanat |
| Fossoyeuse (Undertaker) | Transe | Malédiction abjecte | Confluence |

### Reliques
Chaque personnage a quatre de ses reliques de Nightreign, vendues comme talismans. Une relique n'agit que pour son personnage. Plus elle est
forte, plus son marchand est loin ; la plus forte a pour la plupart des personnages un malus, comme dans Nightreign.

| Palier | Marchand | Prix |
|---|---|---|
| 1 | Marchand nomade de la côte ouest de Nécrolimbe, près de la Grotte marine | 2 000 runes |
| 2 | Marchand nomade près du site de grâce « Rive sud du lac de Liurnia » | 6 000 runes |
| 3 | Marchand nomade du Viaduc enjambant la forêt, sur le plateau Altus | 12 000 runes |
| 4 | Marchand de l'est des Cimes des Géants, près des Antiques ruines de la vallée | 25 000 runes |

| Personnage | Palier 1 | Palier 2 | Palier 3 | Palier 4 |
|---|---|---|---|---|
| Rôdeur | **Pierre à aiguiser en ardoise** : La compétence de personnage imprègne de feu l'arme si enchaînée avec une attaque ordinaire (espadon uniquement) | **Larme d'argent** : Les capacités activées remplissent grandement la jauge de technique | **Scène de brûlure grandiose** : L'activation de la technique ultime répand du feu | **Boucle d'oreille du Rôdeur** : +1 utilisation de compétence de personnage. *Malus : Chargement de la jauge de technique ultime réduit* |
| Gardien | **Broche d'enchanteresse** : Quand la technique est activée, restitue des PV à vos alliés proches | **Pieu en pierre** : Augmente la durée de la compétence de personnage | **Scène de calme élégante** : La compétence de personnage augmente la résistance aux dégâts des alliés à proximité | **Troisième volume** : Les attaques chargées à la hallebarde génèrent une tornade. *Malus : Endurance maximum réduite* |
| Œil perçant | **Cire à cachet craquelée** : Allonge la durée des points faibles | **Lame de l'Ordre** : L'activation de la technique ultime améliore les contre-attaques d'estoc | **Scène de calme grandiose** : Charger la technique ultime octroie un effet de poison | **Scène nocturne de calme grandiose** : +1 utilisation de compétence de personnage. *Malus : PV rendus par la fiole réduits* |
| Duchesse | **Pièce de fer bénie** : Les ennemis vaincus pendant que la technique est active augmentent la puissance d'attaque | **Médaillon couronne** : Le dernier coup d'un enchaînement d'attaque à la dague déclenche une répétition sur les ennemis à proximité | **Rosée dorée** : Puissance d'attaque de la compétence de personnage augmentée | **Scène nocturne de lumière grandiose** : La compétence de personnage octroie une brève invulnérabilité. *Malus : PV maximum réduits* |
| Forban | **Corde tressée tordue** : Les dégâts subis pendant l'utilisation de la compétence de personnage augmentent la puissance d'attaque et l'endurance | **Collier de Griffe Noire** : PV récupérés en vainquant un ennemi près d'une stèle totémique | **Scène de bruine grandiose** : La compétence de personnage réduit la puissance d'attaque de l'ennemi touché | **Scène nocturne de brûlure grandiose** : Durée de la technique ultime augmentée. *Malus : Résistance aux dégâts d'affinité réduite* |
| Revenante | **Petit pinceau à maquillage** : Puissance accrue aux côtés de votre famille | **Miniature ancienne** : Déclenche une explosion de flamme spectrale lors de l'utilisation de la technique ultime | **Scène de lumière grandiose** : L'activation de la technique sacrifie vos PV pour soigner entièrement les alliés proches | **Scène nocturne de bruine grandiose** : Renforce la famille et les alliés à l'activation de la technique ultime. *Malus : Résistance aux dégâts réduite* |
| Anachorète | **Scène de bruine élégante** : Collecter des résidus d'affinité augmente la résistance aux dégâts d'affinité | **Vestige de la Nuit** : Collecter des résidus d'affinité déclenche Domaine magique | **Pierre osseuse** : Activer la technique ultime augmente les PV maximums | **Scène nocturne de brûlure élégante** : Inflige un saignement à soi-même et augmente la puissance d'attaque en activant la technique ultime |
| Exécuteur | **Fleurs bénies** : Quand une compétence de personnage est activée, les attaques d'épée maudite restituent des PV | **Pousse dorée** : Après l'activation de la technique ultime, les cris rendent des PV | **Scène de lumière élégante** : L'activation de la capacité passive restitue progressivement des PV | **Scène nocturne de bruine élégante** : La comp. de perso. améliore les attaques, mais réduit la rés. aux dégâts lors des attaques |
| Érudit | **Note : « À qui me succèdera »** : Augmente la puissance d'attaque de tous les alliés ciblés par la compétence de personnage | **Scène de lumière délicate** : Chaque spécimen supplémentaire acquis avec la comp. de perso. octroie des runes | **Larme purificatrice** : Dégâts continus sur les cibles liées par la technique ultime | **Scène nocturne de lumière élégante** : Consommation de PC réduite en utilisant sa compétence de personnage sur soi-même. *Malus : Attaque réduite si PV inférieurs au max* |
| Fossoyeuse | **Étui à monocle en cuir** : Le dernier coup d'un enchaînement d'attaques augmente la puissance d'attaque | **Pendentif en verre** : L'activation de la technique ultime augmente la puissance d'attaque | **Scène de brûlure élégante** : Lorsque la tech. ult. est active, tout contact avec des alliés leur octroie des PV | **Scène nocturne de calme élégante** : L'utilisation de technique réinitialise la compétence de personnage. *Malus : Chargement de la jauge de technique ultime réduit* |

**Graal sacré de l'Arbre-Monde** (1 000 runes, marchand Kalé, église d'Elleh) : donne trois emplacements de talismans de plus. L'écran d'équipement
d'Elden Ring n'en montre que quatre ; les autres marchent donc autrement : porter les talismans à garder, utiliser le Graal, puis en porter
d'autres. Le Graal garde les effets de trois talismans au plus (le plus ancien part le premier) et sa description les énumère. L'utiliser
sans talisman porté le vide. Deux talismans de la même famille ne s'ajoutent pas. Son contenu est noté par nom de personnage dans
`natives/Nightfarer/vessels.txt`.

### Bon à savoir
- **Rôdeur** : une fois par repos, un coup mortel déclenche sa vraie esquive de Nightreign, et il garde la vie qu'il avait.
- **Grappin du Rôdeur** : il attire les petits ennemis, et emmène le Rôdeur vers ceux qui sont trop gros, si la voie est libre.
- **Œil perçant** : flèches illimitées, tirs rapides en visée verrouillée. Sa marque est la croix rouge ; elle retient les dégâts reçus, puis
  se brise. Son ultime frappe deux fois.
- **Duchesse** : Répétition inflige de nouveau la moitié de ce que les ennemis à moins de 6 m ont perdu depuis trois secondes, quel qu'en
  soit l'auteur. Le Grand final la cache aux ennemis, elle et ses alliés, pendant 15 s.
- **Forban** : la stèle reste 20 s, on peut monter dessus.
- **Revenante** : son ultime rend ses alliés proches immortels et relève d'un coup ceux qui sont à terre (30 m).
- **Exécuteur** : parer rapporte des points ; à 50, l'épée maudite se révèle. L2 met fin à la posture.
- **Érudit** : plus il utilise un objet, plus celui-ci est fort (deux niveaux de plus, visibles à l'effet et non au nom). Le compte repart à
  zéro à chaque lancement du jeu.
- **Fossoyeuse** : transe de 8 s ; avec la jauge pleine, tenir la compétence puis presser la gâchette droite donne une transe améliorée de
  15 s qui esquive seule. L'ultime d'un allié lui offre le sien pendant 4 s (45 m), sans vider sa jauge.

## Jouer en coop (Seamless Co-op)
- Tous les joueurs doivent avoir la même version du mod, le même dossier `natives/Nightfarer` (réglages compris) et la même version de
  Seamless Co-op.
- Le mod ne modifie aucune ligne de données que Seamless Co-op modifie : c'est vérifié dans la mémoire du jeu en cours.
- Chaque ordinateur ne calcule que pour son propre joueur. Les effets posés sur les ennemis et les alliés passent par le jeu, comme ceux
  d'Elden Ring.
- À regarder en priorité lors d'un premier essai : la relève, l'ultime de la Revenante sur un allié à terre, l'ultime offert à la Fossoyeuse,
  la marque d'Œil perçant frappée à plusieurs, la Communion de l'Érudit, les esprits de la Revenante vus par un allié, un allié sur la stèle.

## Écarts connus avec Nightreign
- Les reliques s'achètent et se portent comme des talismans ; leurs marchands et leurs prix sont choisis pour l'équilibre.
- Les corrections de la 0.1.1 et les reliques de la 0.2.0 n'ont pas encore été jouées en coop (voir plus haut ce qu'il faut regarder).
- Un ennemi est trop gros pour le grappin au-delà de 2,65 m de haut ou 1,5 m de large, et tous les boss le sont : limites choisies.
- Nécromancie : l'ennemi vaincu est remplacé par un spectre, au lieu de se relever lui-même pendant une minute.
- La marque d'Œil perçant se brise quand l'ennemi a perdu un dixième de sa vie, et lui en retire 6 % de plus : ces valeurs sont choisies,
  celles de Nightreign n'ont pas été trouvées dans ses données.
- La forme de bête dure 25 s (durée choisie, celle de Nightreign n'a pas été trouvée). Un nouvel ultime, ou L2, y met fin.
- Quelques effets visuels demandent des shaders absents d'Elden Ring (s82040, s82045, s83220, s83250, s84150) et peuvent manquer.
- Les niveaux restent ceux d'Elden Ring : les runes montent les attributs un à un, et non tout le personnage d'un coup.
- Les armes communes aux deux jeux gardent les temps d'enchaînement d'Elden Ring ; les armes de départ ont ceux de Nightreign.

Les outils et la liste des IDs ajoutés sont décrits dans la [version anglaise](README.md#tools-python-312).
