# NightfarerPort

Portage des personnages d'Elden Ring Nightreign vers Elden Ring, avec Mod Engine 3 et Seamless Co-op.
En cours : fichiers identifies et analyses, aucun modele encore charge en jeu.

Ce depot ne contient aucun fichier des jeux. Il faut posseder les deux jeux et extraire ses propres fichiers.

## Installation
1. Installer [me3](https://github.com/garyttierney/me3/releases) 0.14.0 ou plus recent.
2. Copier le dossier `SeamlessCoop` (Seamless Co-op) dans `natives/` et definir `cooppassword` dans son `ersc_settings.ini`.
3. Controler : `.\launch.ps1 -CheckOnly` (ajouter `-GameDir "<dossier Game>"` si besoin). Lancer : `.\launch.ps1`.

`start_online = false` doit rester dans `NightfarerPort.me3`. Tous les joueurs doivent avoir les memes fichiers dans `mod/`.

## Outils (Python 3.12+, `pip install cryptography`)
- `tools/extract.py` : lit les archives des jeux sans rien y ecrire. Placer dans `tools/keys/` les cles et listes
  de [BinderKeys](https://github.com/JKAnderson/BinderKeys), renommees `nr_<archive>.pem/.txt` et `er_<archive>.pem/.txt`.
- `tools/analyze.py` : liste les materiaux absents d'Elden Ring et les os de chaque tenue.

Les IDs sont suivis dans `docs/registre_ids.csv`.
