# Tests de validation

*[English version](TESTING.md)* · [Retour à la présentation](../README.fr.md)

À passer avant de publier une version. Elle est validée quand **toutes les lignes des parties A à F passent**, et la partie G avec au moins deux
joueurs. Cocher ce qui marche ; pour le reste, noter le personnage, ce qui a été fait, ce qui s'est passé, et joindre
le ZIP fabriqué par `scripts/3-report.bat`.

« Vu » : l'ordinateur de l'auteur a déjà réussi le test pour la 0.2.1, en solo et hors ligne. Un joueur doit encore le confirmer.

## A. Installation (chaque testeur, 15 minutes environ)
- [ ] A1. Extraire le ZIP dans un dossier neuf et suivre seulement le README, sans aide. Noter chaque étape peu claire.
- [ ] A2. `NightreignPort.bat` ouvre sa fenêtre ; « Fabriquer le mod » finit sur « Prêt à jouer ». Changer un réglage : le jeu le suit au lancement suivant.
- [ ] A3. Sans la fenêtre : `python tools/install.py` finit sur « Done » ; `scripts/2-play.bat` n'affiche que des lignes `[OK]`, puis le jeu démarre.
- [ ] A4. L'écran titre affiche « Elden Ring Nightreign Port v0.4.1 by Math0XK ».
- [ ] A5. Le menu principal ne propose pas le jeu en ligne officiel, et aucune fenêtre d'Easy Anti-Cheat n'apparaît.
- [ ] A6. Sans le dossier `SeamlessCoop`, `scripts/2-play.bat` lance le mod en solo, et les personnages du jeu d'origine n'apparaissent pas.
  *(vu : chargement, déplacement, une compétence, sauvegarde à part)*
- [ ] A7. Un jeu absent des bibliothèques Steam : « Choisir le dossier » accepte son dossier, en refuse un autre, et le jeu démarre de là.
- [ ] A8. La recherche des nouvelles versions est d'abord désactivée. Activée, elle répond ; sans internet, elle le dit et le jeu démarre quand même.
  Le ZIP de Nexus Mods ne la montre pas. *(vu)*

## B. Chaque personnage, en solo (5 minutes chacun)
Refaire ces sept contrôles pour Rôdeur, Gardien, Œil perçant, Duchesse, Forban, Revenante, Anachorète, Exécuteur, Érudit et Fossoyeuse.
- [ ] B1. Création : bonne illustration, bonne description ; corps, visage et voix ne se changent pas.
- [ ] B2. En jeu : tenue, visage et arme de départ corrects, sans partie manquante ou noire.
- [ ] B3. Voix : le héros crie avec sa propre voix en attaquant, blessé et en mourant.
- [ ] B4. Attaques légère, lourde, chargée, en courant et en sautant : celles de Nightreign, et toutes font des dégâts.
- [ ] B5. Compétence : bon geste, bon effet visuel, bon son ; la jauge se vide puis revient. *(lancement vu pour les dix)*
- [ ] B6. Ultime : de même, et aucun dégât subi pendant le geste. *(lancement vu pour les dix)*
- [ ] B7. Passif : agit comme dans la [soluce](GUIDE.fr.md).

### Autres tenues
- [ ] B8. Chacun des dix marchands de la [soluce](GUIDE.fr.md#les-tenues) vend cinq tenues, au bon prix, avec leur nom, leur icône et leur grande image.
- [ ] B9. Chacune des 50 tenues : bonne apparence de face et de dos, tissus qui bougent, aucune partie manquante ou noire, et le héros garde sa compétence.

Points particuliers :
- [ ] B8. Revenante : Helen, Frederick et Sebastian arrivent, attaquent, repartent ; la case d'un esprit tombé devient grise et garde son propre portrait ; un ennemi tué se relève parfois.
- [ ] B8a. Griffes de la Revenante : les traînées passent loin des mains et touchent un ennemi à environ deux mètres ; chaque attaque inflige toujours des dégâts : légère, lourde, en course, sautée, à deux mains, griffes en main gauche.
- [ ] B8b. Exécuteur, épée maudite sortie : attaquer, appuyer sur les touches de la compétence avant la fin et les relâcher. L'épée retourne au fourreau, sans frappe. La gâchette gauche seule frappe toujours. Pareil avec la compétence des autres personnages : elle suit l'attaque, une seule fois.
- [ ] B8c. Exécuteur : sortir l'épée maudite juste avant qu'un coup porte. Il est paré : presque pas d'endurance perdue, et la parade compte pour révéler la lame.
- [ ] B8d. Exécuteur, forme de bête : les touches de la compétence, à l'arrêt, en courant et pendant un coup. Le coup final sort à chaque fois, une seule fois. Pareil avec celles de l'ultime : la forme prend fin. Au clavier aussi.
- [ ] B9. Duchesse : Répétition montre un fantôme des ennemis touchés, qui revivent leurs dernières secondes ; pendant le Grand final, les ennemis ne se tournent plus vers elle.
- [ ] B10. Érudit : dans la vue d'Analyse, le héros marche et fait face à la cible verrouillée ; la lentille et les cadrans s'affichent sans clignoter, même pleins ; la compétence referme la vue sans rien coûter. L2 affaiblit les ennemis observés et lance la recharge.
- [ ] B10b. Érudit : cadran plein, R2, puis encaisser un coup : aucun dégât, aucun recul, une onde blesse les ennemis autour et entame leur posture.
- [ ] B10c. Érudit, rapière : une esquive pendant une estocade légère fait un pas en arrière sans dégât, et une attaque légère frappe alors deux fois. *(vu à un joueur)*
- [ ] B10d. Érudit : le symbole de la Communion se voit sur un troll comme sur un soldat ; un ennemi lié perd un cinquième de ce que perdent les autres. *(vu à un joueur)*
- [ ] B11. Anachorète : l'attaque lourde lance le second sort, à pied, à cheval, et avec le bâton tenu à deux mains.
- [ ] B11b. Anachorète : avant le premier usage, la jauge de compétence montre des cercles noirs ; les cocktails font mal ; l'Aria sanglante est aussi forte avec un bâton qu'avec une autre arme.
- [ ] B11j. Anachorète : le même cocktail fait nettement plus mal avec un bâton amélioré, ou à un niveau plus élevé. La lame de magie et de foudre touche un ennemi à deux mètres. *(vu)*
- [ ] B11k. Anachorète : après l'Aria sanglante, chaque coup sur un ennemi marqué rend des PC en plus de la vie. *(vu seul)*
- [ ] B11e. Anachorète, une torche en main gauche : après le mélange de trois affinités magiques, l'ennemi donne de la magie, pas du feu. Un coup de torche donne du feu.
- [ ] B11f. Anachorète : tuer un ennemi d'un seul sort et utiliser la compétence pendant qu'il tombe : son affinité est récupérée.
- [ ] B11g. Rôdeur : maintenir les touches de la compétence. La recharge n'a pas commencé, et trois points entourent l'ennemi en face, jusqu'à 21 m. Relâcher une touche : rien. Relâcher les deux : le grappin part et la recharge commence.
- [ ] B11c. Le rôdeur, Pierre à aiguiser : une attaque légère juste après le Tir de griffe, au sol et en l'air, est une attaque spéciale qui enflamme l'espadon ; la griffe seule ne le fait pas. *(vu au sol)*
- [ ] B11h. Rôdeur, sans ennemi autour : maintenir les touches de la compétence sur un terrain dégagé. Une fine lame de lumière désigne l'endroit visé ; lever et baisser la caméra la déplace. Relâcher : le héros y vole. Même chose avec un mur, un rebord en hauteur et le bord d'une falaise : lumière rouge et aucun vol si rien n'est à portée.
- [ ] B11i. Rôdeur, Pierre à aiguiser : recevoir un coup, ou en bloquer un, puis Tir de griffe et aussitôt une attaque légère : la lame pointe vers l'avant.
- [ ] B12. Œil perçant : les flèches ne s'épuisent pas ; coups critiques à l'arc, aussi sur un gros boss.
- [ ] B13. Gardien : l'ultime décolle, plonge et frappe le sol ; la hallebarde reste en main ; les ailes durent autant que la jauge. Bouclier levé, une esquive de côté plante la garde lourde. *(vu)*
- [ ] B13b. Gardien : le coup porté derrière le bouclier fait des dégâts avec toutes les hallebardes. Avec le Pieu en pierre, chaque coup du tourbillon prolongé fait de vrais dégâts. *(vu)*
- [ ] B14. Exécuteur : l'épée maudite se voit et blesse avant d'être révélée. La bête dure 15 s, sprinte et saute haut ; arrêtée plus tôt, le reste de la jauge est gardé. La liste des parties montre le visage du héros. *(vu)*
- [ ] B13b. Gardien, puis Forban : verrouiller un ennemi et tourner autour, en arrière, à gauche et à droite, bouclier levé ou non : le héros reste face à lui, et l'endurance ne baisse que sur un coup paré. *(vu)*
- [ ] B14b. Exécuteur, épée maudite dégainée : la garde prend la pose de Nightreign, à l'arrêt comme en marchant. Relevée plusieurs fois de suite, elle pare toujours parfaitement. Avec L2, la lame suit la main gauche jusqu'à son fourreau.
- [ ] B14a. Exécuteur : frapper sans arrêt en forme de bête : elle finit au bout de 15 s, une fois le dernier coup porté. Pas de coup critique sur un ennemi déséquilibré. Lancé pendant la posture de l'épée maudite, l'ultime met fin à la posture.
- [ ] B14c. Fossoyeuse : une roulade à travers la saisie d'un ennemi allume la technique ultime pendant 4 secondes, quelle que soit la jauge. Une attaque ordinaire esquivée, non.
- [ ] B14e. Fossoyeuse : verrouiller un ennemi à environ 10 m, avec un autre entre les deux, et lancer l'ultime : elle s'arrête à l'ennemi verrouillé et bondit en arrière. Sans ennemi, elle va jusqu'au bout.
- [ ] B14f. Exécuteur : révéler l'épée maudite et frapper avec : son éclat reste autour de la lame.
- [ ] B14g. Tous les héros : courir et sprinter près d'un ennemi ordinaire : l'endurance remonte lentement. Contre un boss déjà blessé, elle baisse.
- [ ] B14h. Tous les héros : sauter contre le corps d'un grand ennemi, puis appuyer de nouveau sur saut : le héros prend appui dessus.
- [ ] B14i. Tous les héros : compétence en recharge, appuyer sur ses touches pendant une attaque : rien d'autre ne sort.
- [ ] B14f. Fossoyeuse : pendant la transe, elle court vite dès que le stick est poussé. Les 14 secondes de sa compétence ne commencent qu'une fois la transe finie. *(vu)*
- [ ] B14d. Érudit : il peut porter plus de 10 graisses ou viandes identiques (20) et plus de 40 dagues de lancer (60). Un autre héros garde les limites ordinaires.
- [ ] B15. Chaque héros se tient à sa façon, pieds compris, avec une arme, à deux mains et avec un bouclier.
- [ ] B16. Tailles : la Revenante est nettement la plus petite, le Gardien le plus grand. Les pieds restent au sol, les armes dans les mains, et les coups portent là où on les voit.

## C. Règles communes
- [ ] C1. Sprint au stick gauche ; il cesse au second clic ou à l'arrêt. Sauter pendant un sprint donne le long saut, à chaque fois. *(vu)*
- [ ] C2. Franchir un rebord bas, un moyen et un haut : le héros s'accroche, puis se hisse sans sauter ; sur un rebord haut, les jambes suivent le mouvement jusqu'en haut. Courir sur un mur, tomber de haut sans dégâts.
- [ ] C2a. Les rebords s'attrapent à un mètre environ, sous un plafond et sur des rochers irréguliers. *(vu sur un mur en ruine)*
- [ ] C2d. Saut mural : vif, environ 2 m de haut. Stick vers le mur, le héros y revient et attrape le rebord ; stick relâché ou sur le côté, il s'en éloigne.
- [ ] C2f. Sauter, puis pousser le stick d'un autre côté : le héros dérive de ce côté. Du haut d'un rebord, il tombe vite, sans traverser le sol ni un mur.
- [ ] C2g. Atterrir en mouvement : de 5 ou 6 m, la course continue ; de 9 m, le héros roule ; le sprint continue quelle que soit la hauteur, même après la roulade. Anachorète, Érudit et Gardien font la roulade ordinaire. À l'arrêt, l'atterrissage n'est lourd qu'au-delà de 8 m.
- [ ] C2b. Le sprint fait entendre les bruits de pas.
- [ ] C2c. Après une très longue chute sans dégâts, la caméra tourne toujours librement.
- [ ] C2e. Courant ascendant, à pied : sauter dedans à l'arrêt, en marchant et en sprintant. Le héros s'envole, le stick le dirige, il ne traverse aucun mur, et l'atterrissage ne blesse jamais. Torrent l'utilise toujours.
- [ ] C3. Les gouffres tuent toujours, environ trois secondes après le début de la chute. *(vu)*
- [ ] C3b. Un trou mortel qui a un fond tue aussi.
- [ ] C5b. Pendant qu'un ennemi tient le héros, ni la compétence ni l'art ultime ne sortent ; les deux remarchent dès qu'il est libre. *(vérifié en forçant l'état, pas avec une vraie saisie)*
- [ ] C4. Voyager, mourir, charger une partie : le héros est toujours posé sur le sol. *(vu)*
- [ ] C5. Coup critique pendant qu'un esprit frappe l'ennemi : sa vie baisse et le geste finit normalement. *(vu sur des soldats, pas sur un boss)*
- [ ] C6. Une heure de jeu sans plantage.

## D. Reliques
- [ ] D1. Les marchands des quatre paliers vendent dix reliques chacun, aux prix de la soluce.
- [ ] D2. Dans l'écran d'équipement, les trois emplacements du Graal reçoivent chacun une relique ; le titre indique « Relique 1 » à « Relique 3 ».
  Remplacer, retirer et déplacer une relique fonctionnent au clavier, à la manette et à la souris.
- [ ] D3. La liste d'un emplacement de talisman ne montre aucune relique, celle d'un emplacement du Graal rien d'autre. Tout est encore là après un
  rechargement.
- [ ] D4. Une relique d'un autre personnage ne fait rien.
- [ ] D5. Un marchand vend le Graal et chaque relique une seule fois : ce qui est acheté, porté ou au coffre, quitte l'étal. Un autre joueur peut toujours acheter les siens. *(vu à un joueur)*

## E. Langues
- [ ] E1. Dans chaque langue que vous lisez : noms des classes, armes, reliques, Graal. Rien dans une autre langue, aucun texte coupé.
  *(les 249 textes ajoutés existent dans les 15 langues ; seul le français a été relu en jeu)*
- [ ] E2. Le lanceur et le fichier de réglages sont entièrement en anglais ; la fenêtre, entièrement dans la langue choisie, anglais ou français.

## F. Réglages et manette
- [ ] F1. À la manette : compétence (action + LT), ultime (action + RT), et les accès rapides marchent toujours.
- [ ] F2. Chaque ligne de `nightfarer.ini` mise à la valeur opposée fait ce qu'elle annonce.
- [ ] F3. `skill_key` et `ultimate_key` acceptent une autre touche.
- [ ] F4. `nightreign_title_music = yes` : musique de Nightreign, au même volume, et fumée bleue autour du logo à l'écran titre. `no` : ni l'une ni l'autre. *(vu)*
- [ ] F5. Le message de bienvenue s'affiche au premier démarrage du jeu avec le mod, dans la langue du jeu, puis plus jamais. Un appui le ferme. Les avis du jeu viennent toujours après, un par un. *(vu en français)*

## G. Coop (deux joueurs au moins, trois si possible)
- [ ] G1. Chacun voit les autres avec la bonne tenue, la bonne arme, les bons gestes et la bonne voix.
- [ ] G1b. Chacun voit les autres à leur bonne taille et dans leur propre posture d'attente.
- [ ] G2. Un héros à terre est relevé par les coups d'un allié : 4 à l'épée à la première chute, 9 à la deuxième, 22 à la troisième ; moins avec des attaques lourdes ou une arme plus lourde.
- [ ] G2k. L'ultime du Gardien relève toujours ; celui d'Œil perçant ne suffit pas à la troisième chute. Sans aide, le héros meurt après 15 secondes.
- [ ] G2b. Un allié à terre peut être verrouillé ; un allié debout, jamais, et le verrouillage cesse quand il se relève.
- [ ] G2c. Tout le monde voit la jauge au-dessus d'un allié à terre, avec le même nombre de crans ; la manette du joueur à terre vibre à chaque coup.
- [ ] G2d. Un boss est vaincu pendant qu'un héros est à terre : il se relève, avec autant de runes que les autres.
- [ ] G2e. Repos rapide : l'hôte découvre un site de grâce, un joueur rejoint, et ce site soigne toujours l'hôte.
- [ ] G2f. `nightreign_boss_scaling` : à deux ou trois, la posture d'un boss est plus longue à briser qu'avec `no`.
- [ ] G2g. Un allié à terre se verrouille de loin à l'arc (environ 50 m), et les flèches le relèvent de là.
- [ ] G2h. La jauge baisse quand le coup touche : essayer une dague, une arme colossale, un arc et chacun des esprits de la Revenante. *(Helen vérifiée)*
- [ ] G2i. Laisser le temps s'écouler : le héros meurt une seule fois, sans être remis à terre avant de réapparaître.
- [ ] G2j. Pendant un combat de boss, il n'y a pas de limite de temps et l'anneau autour de la jauge reste vide, pour le héros à terre comme pour ses alliés.
- [ ] G2l. La jauge a trois parts dès la première chute : une remplie, deux sombres. *(vérifié seul)*
- [ ] G2m. Quand un héros tombe, les ennemis autour le laissent et s'en prennent à quelqu'un encore debout. Une fois relevé, il est de nouveau attaqué. *(vérifié avec un esprit de la Revenante encore debout)*
- [ ] G2n. Rôdeur : le premier coup mortel est esquivé, le deuxième le met à terre, et tous les joueurs voient sa jauge et peuvent le relever. *(vérifié seul ; à confirmer en coop)*
- [ ] G2o. Un héros mis à terre en pleine roulade tombe à chaque fois, et ses alliés le voient au sol avec sa jauge. *(vu seul ; à confirmer en coop)*
- [ ] G3. Quand tout le monde est à terre, tout le monde meurt, et la partie continue normalement.
- [ ] G3b. Nouvelle partie, Revenante avec un esprit sorti : perdre contre le premier Rejeton greffé lance la cinématique, sans jauge de relève ni esprit ensuite.
- [ ] G4. L'ultime de la Revenante relève d'un coup un allié à terre.
- [ ] G4b. L'ultime du Gardien, s'il retombe à moins de 12 m, relève d'un coup un allié à terre, même avec une jauge à trois parts.
- [ ] G5. L'ultime d'un allié offre le sien à la Fossoyeuse pendant 4 secondes. Sa propre jauge est la même avant et après, pour la technique ultime comme pour la transe renforcée.
- [ ] G6. La marque d'Œil perçant, frappée à plusieurs, se brise une seule fois pour tout le monde.
- [ ] G7. La Communion de l'Érudit soigne les alliés qui frappent les ennemis liés ; Analyse aide les alliés.
- [ ] G8. Les esprits de la Revenante sont vus par les autres, au même endroit.
- [ ] G8b. Nécromancie : un ennemi blessé par elle ou son esprit se relève parfois (35 %), peu importe qui l'achève. Les autres le voient aussi se relever, fantomatique ; il blesse les ennemis, et il disparaît partout en une minute au plus.
- [ ] G8c. L'ennemi relevé attaque et marche sans à-coups pour tout le monde, même quand un allié est plus près de lui que la Revenante.
- [ ] G9. Un allié placé là où surgit la stèle du Forban monte avec elle, sans jamais finir enfermé dedans. *(vu avec un personnage du jeu)*
- [ ] G9b. Dans une petite pièce, un couloir ou sous un plafond bas, la stèle du Forban se brise en sortant : elle frappe, mais personne n'est soulevé ni poussé à travers le décor. À découvert, près d'un seul mur ou sur une pente, elle tient debout comme avant.
- [ ] G10. L'ultime d'un allié blesse un boss pendant le coup critique d'un autre joueur.
- [ ] G11. Deux heures de jeu ensemble, boss compris, sans plantage ni déconnexion.
