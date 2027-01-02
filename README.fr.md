![Nightreign Port : mod Elden Ring avec les dix personnages de Nightreign](docs/images/banner.png)

# Nightreign Port : jouer les personnages de Nightreign dans Elden Ring

*[English version](README.md) (version de référence)* · **[Soluce : où tout trouver](docs/GUIDE.fr.md)** · [Changements (en anglais)](CHANGELOG.md)

**Nightreign Port est un mod gratuit pour Elden Ring, qui apporte les dix personnages jouables d'Elden Ring Nightreign dans le jeu de base et Shadow of the Erdtree** :
Rôdeur, Gardien, Œil perçant, Duchesse, Forban, Revenante, Anachorète, Exécuteur, Érudit et Fossoyeuse, avec leurs compétences, arts ultimes, enchaînements, tenues et
reliques, et le sprint et l'escalade de Nightreign.

[![Voir la bande-annonce de la 0.4.0 : les dix Nightfarers dans Elden Ring](docs/images/clip.jpg)](https://youtu.be/p2_5QK7N_3Y)

**[Voir la bande-annonce de la 0.4.0 sur YouTube](https://youtu.be/p2_5QK7N_3Y)**

# CONÇU POUR SEAMLESS CO-OP
**Jouez les dix Nightfarers entre amis, dans tout Elden Ring.** Le mod marche aussi sans Seamless Co-op, en solo et hors ligne.

> ### ⚠️ Pré-version
> **La version 0.4.1 est une version de test, pas une version finale.** Elle a été jouée en solo, mais ses changements pour la coop sont encore en
> test : attendez-vous à des bugs, et gardez une copie de vos sauvegardes. Un problème ? Cliquez sur *Signaler un problème* dans `NightreignPort.bat` (ou lancez `scripts/3-report.bat`) et ouvrez une
> [issue](https://github.com/Math0XK/NightreignPort/issues).

> ## À lire avant tout
> **Ce mod est GRATUIT.** Si vous avez payé pour y jouer, ce n'est absolument pas normal. Téléchargez-le toujours depuis sa source officielle :
> [github.com/Math0XK/NightreignPort](https://github.com/Math0XK/NightreignPort).
>
> - **Il faut posséder sa propre copie des deux jeux**, installée sur l'ordinateur : *Elden Ring* (avec *Shadow of the Erdtree*) **et**
>   *Elden Ring Nightreign* (avec *The Forsaken Hollows*). En coop, c'est vrai pour **chaque joueur**.
> - **Ce dépôt ne contient aucun fichier des jeux** : ni modèle, ni texture, ni son, ni donnée. L'installateur fabrique le mod sur votre
>   ordinateur, à partir de vos copies, sans modifier les dossiers des jeux et sans rien envoyer.
> - **Ne partagez pas le dossier `mod/` une fois fabriqué** : il contient des données tirées des jeux. Partagez plutôt le projet ; chacun
>   fabrique le sien.
> - **Jamais sur les serveurs officiels.** Le mod se joue hors ligne ou avec Seamless Co-op, Easy Anti-Cheat éteint, en lançant toujours
>   `NightreignPort.bat` ou `scripts/2-play.bat`. Un jeu modifié connecté aux serveurs de FromSoftware peut faire bannir le compte.
> - **Projet de fan, gratuit et non officiel**, sans lien avec FromSoftware, Bandai Namco ni l'auteur de Seamless Co-op, et sans leur
>   approbation. *Elden Ring* et *Nightreign* sont des marques de leurs propriétaires.
> - **Créé avec l'aide de l'IA.** L'intelligence artificielle a été utilisée pour créer ce mod.
> - **Fourni tel quel, sans garantie, à vos risques.** Vos sauvegardes sont copiées dans `_backup/` au lancement du mod, si elles ont
>   changé ; seules les dernières copies sont gardées (cinq, et une pour chacun des cinq derniers jours de jeu). Gardez-en aussi une à part.

Portage des personnages d'Elden Ring Nightreign vers Elden Ring, avec Mod Engine 3 et Seamless Co-op.
Les 10 personnages sont des classes de départ supplémentaires, avec leur tenue, leur arme de base, leurs enchaînements, leur
compétence, leur technique ultime et leur passif. Tous ont été créés et joués en jeu, hors ligne et en solo. Plusieurs sessions de coop ont
eu lieu, et les problèmes relevés ont été retravaillés. **Ce que changent les versions 0.3.0 à 0.4.1 n'a pas encore été joué en coop**.

En jeu, tout ce que le mod ajoute est traduit dans les 15 langues d'Elden Ring. Les noms et descriptions sont les textes officiels de Nightreign ;
seuls les descriptions du Graal et des tenues et le message de bienvenue ont été écrits pour ce mod. La fenêtre d'installation existe en anglais et en français ; les autres messages et le fichier de réglages sont en anglais.

> Si vous remarquez une erreur de traduction, signalez-la dans les [Issues du GitHub officiel](https://github.com/Math0XK/NightreignPort/issues).

## Installation
Ce qu'il faut, sous Windows :

| | Version |
|---|---|
| Elden Ring avec Shadow of the Erdtree, sur Steam | à jour (exécutable 2.7.2.0) |
| Elden Ring Nightreign avec The Forsaken Hollows, sur Steam | à jour (exécutable 1.3.3.0) |
| [me3](https://github.com/garyttierney/me3/releases) (Mod Engine 3) | 0.14.0 ou plus récent |
| [Seamless Co-op](https://www.nexusmods.com/eldenring/mods/510) | la dernière ; nécessaire pour jouer ensemble, facultatif en solo |
| [Python](https://www.python.org/downloads/windows/) | 3.12 ou plus récent ; [une étape de plus après son installation](#installer-python) |
| [Node.js](https://nodejs.org) | 22.15 ou plus récent |
| Place libre | 20 Go sur le disque où se trouve le mod |
| Connexion Internet | pour installer ces programmes et les compléments de Python ; fabriquer le mod n'en demande pas |

#### Installer Python
Le site de Python propose maintenant d'abord le **Python install manager**. Il ne contient pas Python lui-même : il le télécharge à sa première utilisation.
1. L'installer, puis ouvrir un terminal (clic droit sur le bouton Démarrer, puis *Terminal*).
2. Taper `py` et appuyer sur Entrée. S'il pose une question, la réponse proposée convient.
3. Attendre que `>>>` s'affiche, puis fermer le terminal. Python est prêt.

Avec l'ancien programme d'installation (« standalone installer »), cocher plutôt « Add python.exe to PATH » dans sa première fenêtre ; les étapes ci-dessus sont alors inutiles.

1. Extraire le mod dans un dossier à part, **en dehors des dossiers des jeux**.
2. Double-cliquer `NightreignPort.bat`. Une fenêtre s'ouvre, en français ou en anglais selon la langue de Windows (elle se change en haut à droite), et guide jusqu'au bout :
   - **Préparer** : elle trouve les deux jeux par Steam et montre ce qui manque, avec un bouton pour chaque chose : le site du programme, les compléments
     de Python, Seamless Co-op et son mot de passe. Elle n'installe aucun de ces programmes d'elle-même.
   - **Fabriquer le mod** : 14 minutes sur l'ordinateur de l'auteur ; prévoir une demi-heure ou plus sur un ordinateur moins rapide. La fenêtre montre l'étape, le fichier lu ou écrit et le temps restant. Les dossiers des jeux sont seulement lus. À la fin, le résultat est comparé à celui
     des autres joueurs : en coop, tout le monde doit avoir exactement les mêmes fichiers.
   - **Réglages** : toutes les options du mod, chacune expliquée au survol.
   - **Jouer** : en coop ou en solo.
   Windows peut d'abord demander s'il faut exécuter ce fichier, car il vient d'Internet et le mod n'a pas de signature payante : cliquer sur *Exécuter*. Pour éviter la question,
   faire un clic droit sur le ZIP avant de l'extraire, puis *Propriétés*, *Débloquer*, *OK*.
   Une fenêtre de texte s'affiche moins d'une seconde, puis celle du mod. Windows lit cette dernière dans [`tools/setup/Program.cs`](tools/setup/Program.cs) à chaque ouverture : le mod n'a pas de `.exe`.
   Pour s'en passer, utiliser [les scripts](#sans-la-fenêtre--les-scripts).
3. Les fois suivantes, rouvrir `NightreignPort.bat` : il s'ouvre directement sur **Jouer**.

**Un jeu absent des bibliothèques Steam** (déplacé, ou sur un autre disque) : la fenêtre demande son dossier et le retient. Il faut toujours posséder sa propre copie des deux jeux.

**Sans Seamless Co-op**, le mod se lance de lui-même en solo. S'il est installé, la fenêtre a un bouton pour chacun. Les personnages
solo sont gardés dans `NightreignPort.sl2`, ceux de coop dans la sauvegarde de Seamless Co-op (`.co2`) : ils ne se voient pas entre eux, et
la sauvegarde du jeu d'origine (`ER0000.sl2`) n'est jamais utilisée.

Toujours passer par `NightreignPort.bat`, `scripts/2-play.bat` ou `launch.ps1`, pas par un double-clic sur le `.me3` : le script ajoute `--no-boot-boost`, sans quoi me3
0.14.0 plante au démarrage avec Elden Ring 1.17.2. `start_online = false` doit rester dans les deux `.me3`.

Quand le mod est chargé, l'écran titre affiche le lettrage de Nightreign, « Nightreign Port », la version et l'auteur. Le lettrage vient de
la bibliothèque Steam ; s'il n'y est pas, le logo d'Elden Ring reste tel quel et le mod fonctionne quand même.

### Sans la fenêtre : les scripts
Tout ce que fait la fenêtre peut se faire avec les fichiers qu'elle utilise elle-même :

| Pour | Faire ceci |
|---|---|
| Fabriquer le mod | Une fois `py -m pip install cryptography pillow numpy`, puis double-cliquer `scripts/1-install.bat` ; ou lancer `py tools/install.py` dans le dossier du mod, avec `--er "<dossier Game>" --nr "<dossier Game>"` si un jeu n'est pas trouvé |
| Jouer | Double-cliquer `scripts/2-play.bat` ; en coop si Seamless Co-op est dans `natives/`, en solo sinon |
| Jouer en solo avec Seamless Co-op installé | `.\launch.ps1 -Solo` |
| Tout contrôler sans lancer le jeu | `.\launch.ps1 -CheckOnly` |
| Changer les réglages | Modifier `natives/Nightfarer/nightfarer.ini` avec le Bloc-notes |
| Préparer un rapport de problème | Double-cliquer `scripts/3-report.bat` |

Seamless Co-op se met alors en place à la main : copier son dossier `SeamlessCoop` dans `natives/` et choisir le mot de passe dans `ersc_settings.ini`.

## En jeu
- **Compétence** : maintenir la touche d'action et presser la gâchette gauche (A + LT), ou **T** au clavier.
- **Technique ultime** : maintenir la touche d'action et presser la gâchette droite (A + RT), ou **G** au clavier.
- **Sprint** : cliquer le stick gauche en courant ; cliquer encore, ou s'arrêter, y met fin. Comme dans Nightreign, courir et sprinter n'usent pas d'endurance, sauf contre un boss.
  Sauter pendant un sprint donne le long saut de Nightreign.
- Les jauges rondes de Nightreign montrent ce qui est prêt. La jauge d'ultime se remplit à chaque coup, quels que soient ses dégâts : environ 85 à l'épée,
  45 avec une arme colossale. Comme dans Nightreign, elle monte aussi toute seule en combat (0,3 % par seconde) et à chaque ennemi vaincu :
  1,5 %, ou 0,5 % quand c'est un allié qui l'achève.
- **Relève** : un héros sans vie rampe un moment ; ses alliés le relèvent en le frappant. Comme dans Nightreign, la jauge contient
  40 points à la première chute, 90 à la deuxième et 240 à partir de la troisième ; un coup en retire environ 9 (dague, griffes) à 22 (arme colossale),
  davantage avec une attaque lourde ou chargée. Elle remonte si personne ne le frappe pendant 3,5 secondes, et il meurt après 15 secondes sans aide.
  Trois minutes debout, ou un repos, effacent une chute.
  Les flèches, le grappin du Rôdeur et le tourbillon du Gardien comptent aussi. L'ultime du Gardien relève toujours là où il retombe, celui
  d'Œil perçant retire 90 points tout le long de sa flèche ; celui de la Duchesse ne relève personne. Tout le monde voit la jauge au-dessus d'un allié à
  terre, que l'on peut verrouiller tant qu'il y reste, et dont la manette vibre à chaque coup. Il n'y a pas de limite de temps
  pendant un combat de boss. Vaincre un boss relève tout le monde, avec ses runes.
- **Boss en coop** (`nightreign_boss_scaling`) : ils ont au moins la vie, la posture et les résistances que Nightreign leur donne pour votre
  nombre de joueurs. Le réglage de Seamless Co-op reste maître là où il est plus dur.
- **Création du personnage** : une classe de Nightreign a son corps, son visage et sa voix ; le menu ne propose donc plus de les changer.
- **Coups critiques** : un ennemi pris dans un coup critique encaisse aussi les coups des autres ; aucun ultime n'est perdu sur lui.
- **Lancer un ultime rend invulnérable le temps du geste**, comme dans Nightreign.
- **Tenues** : celle d'un héros protège mieux à mesure qu'il monte de niveau : 2 % de dégâts en moins tous les 12 niveaux, 20 % au plus.
- **Repos rapide** (activé par défaut, `quick_rest = no` le désactive) : s'approcher d'un site de grâce découvert soigne le personnage et remplit
  ses fioles, sans s'asseoir, tant qu'aucun ennemi n'est à moins de 15 mètres. Les ennemis tués ne reviennent pas. S'asseoir reste le repos
  long, qui les ramène.
- **Sorts** : un bâton ou un sceau porte ses deux sorts, comme dans Nightreign : attaque légère pour le premier, lourde pour le second. Rien à
  mémoriser. La [soluce](docs/GUIDE.fr.md#bâtons-sceaux-et-sorts) les donne tous.
- **Escalade** : sauter, puis presser encore saut contre n'importe quel mur pour y courir, sur 5 mètres environ. Un rebord à portée est
  agrippé et franchi ; sinon, le héros retombe. Le saut mural marche aussi contre le corps d'un ennemi.
- **En l'air** : le stick dirige le héros, qui tombe aussi vite que dans Nightreign. À partir de 8 mètres, la réception est lourde : un héros en mouvement
  fait une roulade, ou continue de sprinter, au lieu de s'arrêter. C'est la roulade ordinaire, même pour ceux qui ont leur propre esquive.
- **Sources spirituelles** : pas besoin de Torrent : sauter dans le courant, et se diriger au stick.
- **Chutes** : comme dans Nightreign, aucune ne fait mal sur un sol normal, à toute hauteur ; les gouffres du jeu restent mortels. Avec
  `fall_damage = yes`, elles blessent et tuent comme dans Elden Ring.
- Le personnage est reconnu à sa classe de départ : une partie créée avant l'ajout des armes de Nightreign garde ses anciennes armes.

Chacun de ces points se règle dans la page « Réglages » de `NightreignPort.bat`, ou à la main dans `natives/Nightfarer/nightfarer.ini` : `fall_damage`, `climbing`, `sprint`, `revive`,
`unlimited_spirits`, `infinite_arrows`, `gauges`, `ultimate_invincibility`, `relics`, `grail_relic_slots`, `armor_scaling`,
`carried_spells`, `quick_rest`, `nightreign_boss_scaling`, `skill_key`, `ultimate_key` et `log`. En coop, tous les joueurs doivent avoir les mêmes réglages.
Chacun choisit les deux derniers : `nightreign_title_music = no` remet l'écran titre d'Elden Ring, sans la musique ni la fumée bleue de Nightreign,
et `welcome_message = no` masque le message de bienvenue du premier démarrage.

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

### Où en est chaque personnage ?
Ces jauges sont des estimations tirées de nos parties. **100 % veut dire pleinement jouable**, pas identique à Nightreign : il reste de petits écarts et des
bugs, listés dans les [issues](https://github.com/Math0XK/NightreignPort/issues) et dans les [écarts connus](#écarts-connus-avec-nightreign).

| Personnage | Jouable | Ce qu'il reste surtout à corriger |
|---|---|---|
| Rôdeur (Wylder) | `████████████████████` 100 % |  |
| Œil perçant (Ironeye) | `████████████████████` 100 % |  |
| Duchesse (Duchess) | `████████████████████` 100 % |  |
| Revenante (Revenant) | `████████████████████` 100 % |  |
| Érudit (Scholar) | `████████████████████` 100 % |  |
| Fossoyeuse (Undertaker) | `████████████████████` 100 % |  |
| Anachorète (Recluse) | `███████████████████░` 95 % | Cocktails et ultime confirmés en jeu, en solo : à confirmer en coop |
| Forban (Raider) | `███████████████████░` 95 % | La stèle soulève maintenant les alliés : à confirmer en coop |
| Gardien (Guardian) | `███████████████████░` 95 % | En coop, son ultime peut ne pas relever un allié à terre ([#48](https://github.com/Math0XK/NightreignPort/issues/48)) |
| Exécuteur (Executor) | `███████████████████░` 95 % | Épée maudite et forme bestiale corrigées : à confirmer en jeu |

### Autres tenues
Les cinq autres tenues Nightreign de chaque personnage se vendent chez dix marchands à l'écart des chemins, de 1 500 à 25 000 runes : plus le marchand est
loin, plus la tenue est rare. Seule l'apparence change. Où les trouver : [soluce](docs/GUIDE.fr.md#les-tenues).

### Reliques
Chaque personnage a quatre de ses reliques de Nightreign, vendues par des marchands. Une relique n'agit que pour son personnage. Plus elle est
forte, plus son marchand est loin ; la plus forte a pour la plupart des personnages un malus, comme dans Nightreign.

| Palier | Marchand | Prix |
|---|---|---|
| 1 | Marchand nomade de la côte ouest de Nécrolimbe, près de la Grotte marine | 2 000 runes |
| 2 | Marchand nomade près du site de grâce « Rive sud du lac de Liurnia » | 6 000 runes |
| 3 | Marchand nomade du Viaduc enjambant la forêt, sur le plateau Altus | 12 000 runes |
| 4 | Marchand ermite de l'est des Cimes des Géants, au sud des Ruines de l'observatoire céleste | 25 000 runes |

**La liste des 40 reliques, le chemin vers chaque marchand et le mode d'emploi du Graal sont dans la [soluce](docs/GUIDE.fr.md).**

**Graal sacré de l'Arbre-Monde** (1 000 runes, marchand Kalé, église d'Elleh) : donne trois emplacements de reliques, sur une rangée à part dans
l'écran d'équipement. Les reliques s'y équipent et s'y retirent comme le reste ; les emplacements de talismans ne les acceptent pas et restent
libres pour ceux d'Elden Ring. Son contenu est noté par nom de personnage dans `natives/Nightfarer/vessels.txt`.

### Bon à savoir
- **Rôdeur** : une fois par repos, un coup mortel déclenche sa vraie esquive de Nightreign, et il garde la vie qu'il avait.
- **Grappin du Rôdeur** : il attire les petits ennemis, et emmène le Rôdeur vers ceux qui sont trop gros, si la voie est libre.
  Sauter pendant le trajet prolonge l'élan ; garder le stick en avant fait atterrir en sprint. Il s'accroche aussi aux murs et au sol.
  Pendant la visée, les viseurs de Nightreign montrent l'ennemi ou l'endroit qu'il atteindrait, en rouge si rien n'est à portée.
- **Œil perçant** : flèches illimitées, tirs rapides en visée verrouillée. L'attaque lourde tire trois flèches en éventail : de près, toutes touchent. Sa marque est la croix rouge ; elle retient les dégâts reçus, puis
  se brise. Son ultime frappe deux fois.
- **Duchesse** : Répétition inflige de nouveau la moitié de ce que les ennemis à moins de 15 m ont perdu depuis trois secondes, quel qu'en
  soit l'auteur : un fantôme de chaque ennemi touché revit ses dernières secondes pendant que les coups retombent. Le Grand final la cache aux
  ennemis, elle et ses alliés, pendant 15 s : on ne les voit plus et on ne les entend plus.
- **Gardien** : bouclier levé, une esquive dans n'importe quelle direction plante une garde lourde : on avance plus lentement, mais les coups coûtent
  bien moins d'endurance, et n'importe quelle hallebarde frappe derrière le bouclier. Baisser la garde y met fin. Les ailes de l'ultime protègent tant que dure sa jauge.
- **Forban** : la stèle soulève ceux qui se trouvent là où elle surgit, alliés et personnages compris. Elle reste 20 s, on peut monter dessus.
  Là où elle n'a pas la place (plafond bas, couloir étroit), elle se brise en sortant : elle frappe quand même, mais ne soulève personne.
- **Revenante** : la compétence sort la lyre, puis R1 appelle Helen, R2 Frederick et L1 Sebastian ; la même touche, ou L2, renvoie l'esprit. Rangés, ils se soignent lentement, et entièrement à un repos. Ils essaient de la relever quand elle est
  à terre. Un ennemi qu'elle tue peut se relever et se battre pour elle un moment. Son ultime rend ses alliés proches immortels et relève
  d'un coup ceux qui sont à terre (30 m).
- **Anachorète** : l'Aria sanglante lui coûte de la vie, jamais toute, et marque les ennemis autour d'elle ; les frapper rend vie et PC.
  Ses cocktails gagnent en force avec son niveau ou l'amélioration de son bâton, selon le plus avancé des deux.
- **Exécuteur** : parer rapporte des points ; à 50, l'épée maudite se révèle. L2 met fin à la posture. La forme de bête vide
  la jauge d'ultime en 15 s ; un nouvel ultime, ou L2, y met fin et garde ce qu'il en reste.
- **Érudit** : Analyse ouvre une lentille : la gâchette gauche (L2) affaiblit les ennemis observés, la droite (R2) renforce soi et ses alliés, la
  compétence la referme sans rien dépenser. Cadran plein, R2 donne un bref bouclier qui renvoie le prochain coup en onde de choc. Pendant la Communion, les héros liés récupèrent 30 % des dégâts que subissent les ennemis liés. De plus, plus il utilise un objet, plus celui-ci est fort (deux niveaux de plus, visibles à l'effet et non au nom). Le compte repart à
  zéro à chaque lancement du jeu. Il porte aussi deux fois plus de ces objets, et moitié plus de couteaux de lancer, 99 au plus ; un pot demande toujours un pot fêlé libre.
- **Fossoyeuse** : transe de 8 s ; avec la jauge pleine, tenir la compétence puis presser la gâchette droite donne une transe améliorée de
  15 s qui esquive seule. L'ultime d'un allié lui offre le sien pendant 4 s (45 m), sans vider sa jauge. Esquiver la saisie d'un ennemi aussi.

## Jouer en coop (Seamless Co-op)
- Tous les joueurs doivent avoir la même version du mod, le même dossier `natives/Nightfarer` (réglages compris) et la même version de
  Seamless Co-op.
- Le mod ne modifie aucune ligne de données que Seamless Co-op modifie : c'est vérifié dans la mémoire du jeu en cours.
- Chaque ordinateur ne calcule que pour son propre joueur. Les effets posés sur les ennemis et les alliés passent par le jeu, comme ceux
  d'Elden Ring.
- À regarder en priorité lors d'un premier essai : la relève, l'ultime de la Revenante sur un allié à terre, l'ultime offert à la Fossoyeuse,
  la marque d'Œil perçant frappée à plusieurs, la Communion de l'Érudit, les esprits de la Revenante vus par un allié, un allié sur la stèle.

## Écarts connus avec Nightreign
- Les marchands de reliques et leurs prix sont choisis pour l'équilibre.
- Certaines fonctionnalités n'ont pas encore été testées avec Seamless Co-op.
- Un ennemi est trop gros pour le grappin au-delà de 2,65 m de haut ou 1,5 m de large, et tous les boss le sont.
- En coop, Répétition n'a pas de fantôme (ses dégâts sont les mêmes). Même seul, les humains (les ennemis qui portent des tenues) n'en ont pas, et
  il y en a au plus trois pour une même sorte d'ennemi.
- La Nécromancie ne relève ni les boss ni les humains, et trois ennemis au plus à la fois. En coop, chaque ordinateur déplace lui-même l'ennemi relevé :
  les joueurs peuvent ne pas le voir tout à fait au même endroit, et seul celui de l'ordinateur de la Revenante inflige des dégâts.
- La marque d'Œil perçant se brise quand l'ennemi a perdu un dixième de sa vie, et lui en retire 6 % de plus : ces valeurs sont choisies,
  celles de Nightreign n'ont pas été trouvées dans ses données.
- Quelques effets visuels demandent des shaders absents d'Elden Ring (s82040, s82045, s83220, s83250, s84150) et peuvent manquer.
- Les niveaux restent ceux d'Elden Ring : les runes montent les attributs un à un, et non tout le personnage d'un coup.
- Les armes communes aux deux jeux gardent les temps d'enchaînement d'Elden Ring ; les armes de départ ont ceux de Nightreign.

## Si l'antivirus donne l'alerte
Le 29 décembre 2026, Microsoft Defender s'est mis à bloquer le téléchargement de la version 0.3.4 sous le nom `Trojan:Script/Wacatac.B!ml`. Cette version a été retirée.

**C'est très probablement une fausse alerte.** `!ml` signifie que l'alerte vient d'une supposition automatique (apprentissage automatique), pas d'un virus connu. Le ZIP bloqué était, à l'octet près,
celui que donne le code publié ici. Les mêmes fichiers, extraits ou remis dans un nouveau ZIP, ne déclenchaient aucune alerte, pas plus que la version 0.3.3. Les mods sont souvent pris pour autre chose :
celui-ci est sans signature, peu connu, et contient des scripts et une DLL qui modifie le jeu pendant qu'il tourne.

Depuis la version 0.3.5, le mod n'a plus de `.exe` : sa fenêtre est ouverte par Windows lui-même, à partir d'un code que chacun peut lire. Une nouvelle alerte est donc moins probable, mais pas impossible.

Si cela arrive :
1. **Ne pas désactiver l'antivirus**, et ne pas forcer le passage d'un fichier en cas de doute.
2. Vérifier que le ZIP vient de [la page des versions de ce projet](https://github.com/Math0XK/NightreignPort/releases) ou de sa page Nexus Mods, pas d'une copie trouvée ailleurs. GitHub affiche le SHA-256 de chaque fichier ; il doit être identique :
   `Get-FileHash .\NightreignPort-X.Y.Z-pre-release.zip` dans PowerShell.
3. Mettre l'antivirus à jour, puis télécharger à nouveau : ces alertes sont souvent corrigées en quelques jours.
4. [Ouvrir une issue](https://github.com/Math0XK/NightreignPort/issues) avec le nom exact de l'alerte, le fichier qu'elle désigne et la version du mod. Il est aussi possible de [signaler l'erreur à Microsoft](https://www.microsoft.com/en-us/wdsi/filesubmission).

## En cas de problème
| Ce qui s'affiche | Que faire |
|---|---|
| « Python was not found », ou `python` ouvre le Microsoft Store | Suivre [Installer Python](#installer-python), puis rouvrir la fenêtre |
| La fenêtre reste sur « Vérification en cours… » la première fois | Python se télécharge peut-être sans le montrer : attendre quelques minutes. Pour le voir faire, fermer la fenêtre et suivre [Installer Python](#installer-python) |
| « A Python module is missing » | Lancer la commande affichée à l'écran, ou utiliser le bouton « Installer… » de la fenêtre |
| Le « Contrôle intelligent des applications » de Windows 11 bloque le mod | Il refuse les programmes sans signature payante, comme ceux de ce mod, et n'a pas de bouton pour continuer. Le mod ne peut pas fonctionner tant qu'il est actif |
| La fenêtre ne s'ouvre pas | Utiliser [les scripts](#sans-la-fenêtre--les-scripts) : ils font le même travail, en texte |
| « Virus détecté », `Trojan:Script/Wacatac.B!ml`, ou un fichier supprimé par l'antivirus | Voir [Si l'antivirus donne l'alerte](#si-lantivirus-donne-lalerte) |
| « is at version ... ; this mod is made for ... » | Mettre le jeu à jour dans Steam. S'il l'est déjà, attendre une nouvelle version du mod : il est lié à celle du jeu |
| « file(s) differ from those of the other players » | Vérifier que les deux jeux sont intacts (Steam : *Vérifier l'intégrité des fichiers du jeu*), puis réinstaller |
| Le jeu se ferme au démarrage | Le lancer par `NightreignPort.bat` ou `scripts/2-play.bat`, ni depuis Steam ni par le fichier `.me3` |
| « Seamless Co-op found in natives » échoue | Le dossier `SeamlessCoop` doit être directement dans `natives/`, avec `ersc.dll` et `ersc_settings.ini` dedans. Le retirer pour jouer en solo sans lui |
| Vos personnages ont disparu | Le solo et la coop ont deux sauvegardes différentes : lancer le jeu comme au moment de leur création |
| Un plantage, ou une fonction sans effet | Fermer le jeu, cliquer sur *Signaler un problème* dans la fenêtre ou double-cliquer sur `scripts/3-report.bat`, et [envoyer le rapport](#signaler-un-problème-ou-une-idée) |

## Signaler un problème ou une idée
Tout passe par les [Issues du projet](https://github.com/Math0XK/NightreignPort/issues), une par bug ou par idée, avec un formulaire à remplir (en anglais ; on peut y
répondre en français). Si la vôtre y est déjà, ajoutez-lui un 👍 : les idées les plus demandées sont regardées en premier.

Pour un bug, fermez le jeu et, avant de rejouer, cliquez sur *Signaler un problème* dans la page « Jouer » de la fenêtre, ou double-cliquez sur `scripts/3-report.bat`. Il fabrique dans `_reports/` un ZIP à joindre au formulaire, avec les versions, vos réglages
et les journaux des deux dernières parties. Il n'envoie rien, et laisse de côté votre mot de passe de coop, votre nom d'utilisateur et vos sauvegardes. Une vidéo aide
beaucoup. Ne partagez jamais `ersc_settings.ini` : il contient votre mot de passe de coop.

## Mettre à jour et désinstaller
- **Nouvelles versions** : elles sortent sur [GitHub](https://github.com/Math0XK/NightreignPort/releases). Le lanceur avertit quand Steam a mis Elden Ring à jour
  et que le mod n'est pas encore fait pour cette version.
- **Recherche des nouvelles versions** (désactivée par défaut) : elle s'active dans la page « Réglages » de la fenêtre. La fenêtre et `scripts/2-play.bat` demandent alors à GitHub
  la liste des versions, et préviennent si la vôtre est ancienne. Rien n'est téléchargé ni installé, et aucune information personnelle n'est envoyée ; comme
  tout site, GitHub voit votre adresse IP. Option désactivée, le mod ne va sur internet que si vous cliquez sur *Rechercher maintenant* dans la page « Jouer ». La version de Nexus Mods n'a pas du tout cette option.
- **Mettre à jour** : fermer le jeu, extraire la nouvelle version par-dessus l'ancienne, puis ouvrir `NightreignPort.bat` et fabriquer le mod à nouveau (ou relancer les scripts). En coop, tout le monde
  met à jour en même temps. Les réglages reviennent à leurs valeurs d'origine ; `natives/SeamlessCoop` est gardé.
- **Désinstaller** : supprimer le dossier du mod. Les dossiers des jeux n'ont jamais été modifiés. Les sauvegardes restent dans
  `%APPDATA%\EldenRing` ; ne pas charger sans le mod un personnage créé avec lui.

## Pour aller plus loin
Fabrication, outils et IDs ajoutés : [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md) (en anglais). Tests avant publication :
[docs/TESTING.fr.md](docs/TESTING.fr.md). Remerciements : [version anglaise](README.md#credits).

## Licence
Le code et la documentation de ce projet sont sous licence [PolyForm Noncommercial 1.0.0](LICENSE) (en anglais) : chacun peut les utiliser,
les modifier et les partager sans but commercial, en transmettant la licence et sa mention d'auteur (« Required Notice »). Vendre le mod, ou une
œuvre qui en est tirée, n'est pas permis. Les parties venues d'autres projets gardent leur propre licence. Elle ne couvre pas ce qui appartient à FromSoftware et Bandai Namco : les noms, textes et données des deux jeux, et le dossier `mod/`
fabriqué à partir de vos copies, qui ne doit pas être partagé.
