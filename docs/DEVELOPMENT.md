# How it is made

*[Back to the overview](../README.md)*

## In short
- `tools/install.py` reads both games' archives, converts what the mod needs into `_work/new`, compares the result with
  `docs/fingerprints.json`, then replaces `mod/`. Nothing is written to the game folders, and nothing is sent anywhere.
- `NightreignPort.bat`, the file players open, runs `tools/setup/window.ps1`, which compiles `tools/setup/Program.cs` (C# and WPF) in memory with what comes with Windows. The window checks the computer, runs
  `tools/install.py --progress`, changes `nightfarer.ini` and starts `scripts/2-play.bat`. There is no `.exe` on purpose: Windows warns loudly about an unknown one, and version 0.3.4, which had one, was taken
  for a virus ([the story](../README.md#if-your-antivirus-raises-an-alert)). Do not bring one back.
- `scripts/` does the same work without the window: `scripts/1-install.bat` runs `tools/install.py` as text, `scripts/2-play.bat` runs `launch.ps1`, `scripts/3-report.bat` runs `tools/report.ps1`.
- `tools/setup/updates.ps1` is the only file that goes online, when the player asks for it. Without it, the option disappears.
- me3 loads `mod/`, Seamless Co-op and the companion DLL, as described in `NightreignPort.me3`; `NightreignPort-solo.me3` is the
  same without Seamless Co-op, with its own save file.
- The player's script is Elden Ring's, unchanged, followed by `tools/nightfarer.lua`, which draws on Nightreign's own functions.
- The companion DLL (`native/`, Rust) answers what the script cannot ask the game. It finds addresses by pattern: if a game update moves one, only
  the feature concerned turns off.

## Making a release
1. Change the version in `native/Cargo.toml` (the title screen shows it) and complete `CHANGELOG.md`.
2. Run `native/build.ps1`, which refuses a DLL containing a folder of your computer.
3. Run `python tools/install.py --seal`, which records the new fingerprints.
4. Commit, then make the two ZIPs. The one for GitHub: `git archive --format=zip --prefix=NightreignPort/ -o NightreignPort-X.Y.Z.zip HEAD`.
   The one for Nexus Mods, whose rules forbid going online: the same command with `-o NightreignPort-X.Y.Z-nexus.zip` and, after `HEAD`,
   `-- . ":(exclude)tools/setup/updates.ps1"`.
5. Scan both ZIPs with Microsoft Defender, up to date, and again after publishing, by downloading them with a browser: an alert may only come the next day.
6. Extract it in a new folder, run `NightreignPort.bat` there and build the mod: the window must end on "Ready to play".
7. Go through [the tests](TESTING.md).

`native/build.ps1 -Trial` builds a DLL with test commands (teleport, items, simulated controller): never distribute it.

## Tools (Python 3.12+)
- `tools/setup/`: the window. `window.xaml` (its drawing), `text.json` (its words, English and French), `Program.cs` (what it does), `check.ps1` (what the computer has),
  `updates.ps1` (the optional search for a new version). `window.ps1` opens it. `window.ps1 shot page.png 4 en` draws a page into a picture.
  A new option of `nightfarer.ini` needs a line in `Options` and `Groups` of `Program.cs`, and its `set:` and `tip:` texts in both languages.
- `tools/common.ps1`: finds the games and me3, for the window and `launch.ps1`. The choices made in the window go to `_settings.json`, which git ignores.
- `tools/install.py`: runs all the others. `--seal` (for the author) records the fingerprints of the result in `docs/fingerprints.json`,
  and those of the files read from the games (`read`), which tell a damaged file from the start.
- `tools/follow.py`: runs one of the other tools and tells the window which file it is on; the tool itself is unchanged.
- `tools/extract.py`: reads the game archives without writing to them. The keys come from the game executable and the paths from
  `tools/paths.txt`; to explore other files, put the [BinderKeys](https://github.com/JKAnderson/BinderKeys) lists in `tools/keys/`,
  renamed `nr_<archive>.txt` and `er_<archive>.txt`.
- `tools/analyze.py`: lists the materials missing from Elden Ring and the bones of each outfit.
- `tools/convert.py`: converts outfits (`mod/parts`, `mod/material`), replaces the shaders missing from Elden Ring and adds the shared
  textures; `convert.py ... sfx`: effect models; `convert.py ... aeg302_000`: the stela.
- `tools/flver.py`: rewrites meshes the way Elden Ring lays them out (used by `convert.py`).
- `tools/cloth.py`: cuts the simulated fabric of an outfit to the size of the hero who wears it (used by `convert.py`).
- `tools/portraits.py`: adds the character illustrations to the class selection screen (`mod/menu`). Run it before `classes.py`.
- `tools/classes.py`: adds the characters to the starting classes (stats, outfit, weapons, texts in 15 languages); writes
  `mod/regulation.bin` and `mod/msg`. The 12 original classes are unchanged.
- `tools/beast.py`: turns creature c0010 (the beast) into outfit 5971 and player animations; then run `convert.py ... 5971`.
- `tools/moveset.py`: Nightreign movesets; `tools/skills.py`: skills, ultimates and passives (rules in `skilldata.py`, animation graph in
  `skillgraph.py`, game script in `nightfarer.lua`). Run in this order: `moveset.py`, `classes.py`, `skills.py`.
- `tools/hkx.py`, `tools/tagfile.py`, `tools/fxr.py`: skeletons and animations, behaviour graph, visual effects.
- `tools/hud.py`: gauges, the Recluse's cocktail, spirit health bars; `tools/title.py`: title screen lettering, and Nightreign's
  smoke (`tools/smoke.py` reads it from the title movie with Nightreign's own `bink2w64.dll`).
- `tools/relics.py`: relics, Grail and their merchants (used by `skills.py`).
- `tools/welcome.py`: the welcome message in the 15 languages (used by `classes.py`; shown by `native/src/welcome.rs`).
- `tools/outfits.py`: the heroes' 50 other outfits and their merchants (used by `classes.py`, `skilldata.py` and `portraits.py`).
- `tools/hits.py`: the instant each attack lands, read in the animations, for the revival of downed allies; run last. Writes `mod/hits.bin`, read by the DLL.
- `tools/family.py`: the Revenant's family; `tools/sound.py`: sounds, voices, and the title music (`mod/title_music`, a package
  `launch.ps1` adds when the setting asks for it).
- `native/`: the companion DLL (Rust), for what game files cannot do: climbing, falls, gauges, keys, arrows,
  the Grail and its slots on the equipment screen, the spells carried by staffs. It needs
  [Rust](https://rustup.rs); `native/build.ps1` compiles it and puts it in `natives/Nightfarer/`.
- `tools/regulation.py`: reads and writes `regulation.bin` and the texts (needs Node.js 22.15+).

## Added IDs
For hero n (1 = Wylder), class c = 11 + n: `CharaInitParam` 3000+c, 3100+2c, 3101+2c; `BaseChrSelectMenuParam` 2000+c;
`CharMakeMenuListItemParam` 100200+c; `EquipParamProtector` 9500100+10000(n-1); texts 288100+c, 298000+c and 298100 to 298102; images `MENU_Ch_13` to
`MENU_Ch_22` (`imageId` 17+n).
Items (`EquipParamGoods`): 270000 to 274010 (the Revenant's spirits) and 90000000 + 10 x item + level (Scholar), all new; the game's own are
not changed in the files, because Seamless Co-op uses them.

Skills: `SpEffectParam` 9700000 to 9700544 (540 to 544: Nightreign effects whose number Elden Ring already uses); `Bullet` 97000010 to
97000050, 97100000+ (arrows), 97200000+ (beast); `AtkParam`: Nightreign's +200000000, 880000000+ for the beast; behaviours: Nightreign's
6xxx/7xxx moved to 8xxx/9xxx, arrows 600-799, beast 9900-9918; `LockCamParam` 1500; `EquipParamProtector` 9690000 to 9690300; visual effect
9700370; effect icons 20801 to 20834; animations a289 to a299, a382 to a396; attach points 320 to 336 and 998; `PhantomParam` 1000;
`SpEffectParam` 9700711 to 9700739 and 9700800 to 9700847 (what a hero tells the other computers: `rescue.rs`, `risen.rs`);
`SwordArtsParam` 1056; `WepAbsorpPosParam` 3 to 11; texts 273000 and 274000 to 274003; effect models 78240 and 78880; images `MENU_NF_*`.

Relics: `EquipParamAccessory` 7700000 to 7700390 (every 10), `EquipParamGoods` 7700000, `SpEffectParam` 9700571 to 9700580 and 9700600 to
9700675; new rows in `ShopLineupParam` in the free numbers of merchants 100500, 100575, 100625, 100750 and 100900.

Outfits: `EquipParamProtector` 9500100+10000(n-1)+100k, where k is Nightreign's number of the outfit (10, 20, 30, 50, 60); icons and large images
9000+100(n-1)+k (9005+100(n-1) for the first outfit); new rows in `ShopLineupParam` in the free numbers of merchants 100525, 100650, 100675, 100700,
100725, 100775, 100800, 100825, 100950 and 100975.

Outfit IDs are tracked in `docs/id_registry.csv`.
