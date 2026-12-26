# Nexus Mods page

Text and settings for the page of the 0.3.0 pre-release. Not included in the ZIP. The file to upload is the one of the GitHub release, unchanged.

| Field | Value |
|---|---|
| Game / category | Elden Ring / Gameplay |
| Name | Nightreign Port - All Ten Nightfarers, Seamless Co-op (BETA) |
| Version | 0.3.0-beta |
| Author | Math0XK |
| Tags | **AI-Generated Content**: most of the code was written with an AI. **AI Media**: so were in-game texts (translations of the Grail, descriptions of the outfits, welcome message) and the text of the page ([AI policy](https://help.nexusmods.com/article/180-ai-policy-changes-2026)) |
| Requirements | off-site: me3, Python, Node.js. Seamless Co-op (Nexus, Elden Ring, mod 510): needed for co-op, optional solo |
| DLC | Shadow of the Erdtree |
| Permissions | "Other user's assets": not all assets belong to the author, some come from the games. Upload to other sites, modification, conversion, use of assets, forks and parallel versions: allowed with credit to Math0XK. Use in mods that are sold, or that earn donation points: not allowed. Free-text notes: PolyForm Noncommercial 1.0.0; the built `mod/` folder must not be shared, it contains game data |
| AI modification and training | the author's choice |
| Donations | off, donation points included (fan project, free) |
| Mod manager download | **off** ("Remove the Download with manager button"): the mod has its own folder and installer |
| Images | `00_banner`, the README's banner, as the main image, then the ten screenshots prepared with the release. All taken in game, in English, without retouching; `01` puts the ten panels of the class selection side by side |

**Short description**: BETA. Play the ten Nightfarers of Nightreign in Elden Ring: weapons, movesets, skills, ultimates, passives, outfits, relics. Made to
work with Seamless Co-op. You need your own installed copy of both games: the download holds no game files.

## Before publishing
- [ ] Ask Nexus first (message below), and wait for the answer.
- [ ] ZIP taken from the GitHub release; no `mod/` folder content, no Seamless file, no save.
- [ ] Nothing in the ZIP connects to the internet (forbidden by the guidelines unless it is crucial to the mod).
- [ ] Fingerprints and changelog up to date.
- [ ] For the final version: [validation tests](../TESTING.md) passed, "(BETA)" and the beta paragraph removed.

The [submission guidelines](https://help.nexusmods.com/article/28-file-submission-guidelines) forbid uploading game files. The ZIP has none, but they
say nothing about tools that convert a player's own copy of another game. Message for support@nexusmods.com:

> Hello,
>
> Before publishing, I would like to check that my Elden Ring mod is allowed on Nexus Mods.
>
> It makes the ten characters of Elden Ring Nightreign playable in Elden Ring. The archive holds only my own code: a DLL, Python and PowerShell scripts,
> and documentation. It holds no file from either game. Players must own and have installed both games: the installer reads their own copies and builds
> the mod on their computer. Nothing is downloaded or sent, and the mod starts the game offline.
>
> The converted models, animations and textures therefore come from Nightreign, but they are never distributed. Is this acceptable under your guidelines?
> The source code is public: https://github.com/Math0XK/NightreignPort
>
> The mod was made with the help of generative AI, and will carry the matching tags.
>
> Thank you,
> Math0XK

## Publishing, step by step
1. On Nexus Mods, choose Elden Ring, then Upload a mod. Fill in the fields with the table above.
2. Paste the description below in the BBCode view of the editor.
3. Add the images, `00_banner` first, and choose it as the main image.
4. Upload the ZIP as a main file, version `0.3.0-beta`, and remove the button for mod managers.
5. Tick the two AI tags, fill in the permissions, then read the preview before publishing.

## Description (BBCode)
```bbcode
[size=5][b]Nightreign Port[/b][/size]
[size=6][b]MADE TO WORK WITH SEAMLESS CO-OP[/b][/size]
Play the ten characters of [i]Elden Ring Nightreign[/i] in [i]Elden Ring[/i], with your friends through Seamless Co-op, or solo and offline without it.

[size=4][b]This is a beta[/b][/size]
Version 0.3.0 has been played solo, but its latest co-op changes (reviving allies, boss scaling) are still being tested with several players. Expect bugs, and please report them. Keep a copy of your save.

[size=4][b]Read this first[/b][/size]
[list]
[*][b]You need your own installed copy of both games[/b]: Elden Ring with Shadow of the Erdtree, and Elden Ring Nightreign. In co-op, every player does.
[*][b]This download contains no game files.[/b] Its installer builds the mod on your computer from your own copies. It never changes the game folders.
[*][b]Nothing goes online.[/b] Neither the installer nor the mod connects to the internet, sends anything or looks for updates.
[*][b]Never play on the official servers.[/b] 2-play.bat starts the game offline, without Easy Anti-Cheat, through me3.
[*]Unofficial fan project, free, not affiliated with FromSoftware, Bandai Namco or the author of Seamless Co-op. Provided as is, at your own risk.
[*][b]AI disclosure:[/b] this mod was made with the help of generative AI (Claude, by Anthropic), directed and tested in game by the author. The code, the documentation, this page and a few in-game texts (the Grail's translations, the outfits' descriptions, the welcome message) were largely written with it. It has no AI-made art, voice or music.
[/list]

[size=4][b]What you get[/b][/size]
[list]
[*][b]Ten starting classes[/b]: Wylder, Guardian, Ironeye, Duchess, Raider, Revenant, Recluse, Executor, Scholar, Undertaker, each with their outfit, face, voice, weapon and moveset.
[*][b]Their skills, ultimate arts and passive abilities[/b], with Nightreign's gauges.
[*][b]50 other outfits[/b], five per character, sold by merchants off the beaten track.
[*][b]40 relics[/b] sold across the game, and the Sacred Erdtree Grail, which keeps three of them working.
[*][b]Nightreign's rules[/b]: sprint, wall runs and ledges, harmless falls, allies revived by hitting them, spells carried by staffs and seals.
[*][b]Your choice[/b]: every one of these rules can be turned off in one settings file.
[*][b]15 languages[/b]: everything added is translated into all of Elden Ring's languages.
[/list]
Elden Ring's own classes, items, bosses and quests are unchanged.

[size=4][b]Requirements[/b][/size]
[list]
[*]Windows; Elden Ring and Nightreign up to date on Steam; 20 GB of free space
[*][url=https://www.nexusmods.com/eldenring/mods/510]Seamless Co-op[/url] to play together (optional to play solo)
[*][url=https://github.com/garyttierney/me3/releases]me3[/url] 0.14.0 or later
[*][url=https://www.python.org]Python[/url] 3.12 or later, and [url=https://nodejs.org]Node.js[/url] 22.15 or later
[/list]

[size=4][b]Installation[/b][/size]
[list=1]
[*]Extract the ZIP in a folder of its own, outside the game folders. Do not use a mod manager.
[*]To play in co-op, copy the SeamlessCoop folder into natives and set cooppassword in its ersc_settings.ini.
[*]In a terminal, run once: python -m pip install cryptography pillow numpy
[*]Double-click 1-install.bat and wait for "All ... files are identical".
[*]Play with 2-play.bat, never from Steam.
[/list]
The README covers the usual problems, updating and uninstalling. docs/GUIDE.md says where to find everything.

[size=4][b]Bugs and ideas[/b][/size]
Please post them on [url=https://github.com/Math0XK/NightreignPort/issues]GitHub[/url] rather than here, so that there is a single list. For a bug, double-click 3-report.bat and attach the ZIP it makes: it sends nothing, and holds neither your co-op password nor your saves.

[size=4][b]Good to know[/b][/size]
[list]
[*]In co-op, every player needs the same version and the same settings file.
[*]After a game update, wait for a new version of the mod. It does not look for one itself: follow this page or the GitHub releases.
[*]Not compatible with mods that change regulation.bin, the player's animations or script, or the menus.
[*]In co-op, Restage's phantoms are not shown, and the Revenant's risen enemies are replaced by a spectre.
[/list]

[size=4][b]Credits[/b][/size]
FromSoftware and Bandai Namco for both games; garyttierney for me3; LukeYui for Seamless Co-op; JKAnderson, vswarte and The Grand Archives for their public research; the players of the test sessions.

[size=4][b]Permissions[/b][/size]
The code and documentation are under the PolyForm Noncommercial License 1.0.0: reuse them, change them or publish your own version with credit, but never sell them or a work based on them. Never share the mod folder built by the installer: it contains data from the games.
```
