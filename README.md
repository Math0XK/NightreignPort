# Nightreign Port

*[Version française](README.fr.md)* · **[Guide: where to find everything](docs/GUIDE.md)**

> ## Read this first
> - **You must own your own copy of both games**, installed on your computer: *Elden Ring* (with *Shadow of the Erdtree*) **and**
>   *Elden Ring Nightreign*. In co-op, this applies to **every player**.
> - **This repository contains no game files**: no models, textures, sounds or data. The installer builds the mod on your computer from
>   your own copies. It never changes the game folders and never uploads anything.
> - **Do not share the `mod/` folder once it is built**: it contains data taken from the games. Share the project instead; everyone builds
>   their own.
> - **Never on the official servers.** The mod is played offline or with Seamless Co-op, with Easy Anti-Cheat off, always started with
>   `2-play.bat`. Connecting a modified game to FromSoftware's servers can get your account banned.
> - **Free, unofficial fan project**, not affiliated with or endorsed by FromSoftware, Bandai Namco or the author of Seamless Co-op.
>   *Elden Ring* and *Nightreign* are trademarks of their respective owners.
> - **Made with the help of AI.** Artificial intelligence was used to create this mod.
> - **Provided as is, without warranty, at your own risk.** `launch.ps1` copies your saves to `_backup/` every time it starts the game; keep
>   a separate copy as well.

Brings the characters of Elden Ring Nightreign to Elden Ring, with Mod Engine 3 and Seamless Co-op.
The 10 characters are extra starting classes, with their own outfit, starting weapon, moveset, skill, ultimate art and passive ability.
All of them have been created and played in game, offline and solo. A first co-op session took place;
the problems it showed are fixed since version 0.1.1. **Neither these fixes nor what later versions add have been played in co-op yet**.

## Progress
**`██████████████████████████░░░░` 88 %**

Average of the areas below. Everything is playable solo; what is left is mostly testing.

| Area | Progress | Done | Notes |
|---|---|---|---|
| Characters and outfits | `██████████` | 10/10 |  |
| Starting weapons and movesets | `██████████` | 10/10 |  |
| Skills | `██████████` | 10/10 |  |
| Ultimate arts | `██████████` | 10/10 |  |
| Passive abilities | `██████████` | 10/10 |  |
| Movement and rules | `██████████` | 4/4 | sprint, climbing, revive, falls |
| Relics | `██████████` | 40/40 | four per character, and three slots of their own |
| Interface | `██████████` | 4/4 | gauges, mark, spirit health bars, title screen |
| Installer and documentation | `██████████` | 2/2 |  |
| Co-op and controller testing | `░░░░░░░░░░` | 0/8 | the 7 co-op points listed below, and a controller; fixes from the first session still to be confirmed in co-op |

## Installation
You need your own copies of Elden Ring (with Shadow of the Erdtree) and Elden Ring Nightreign, installed and up to date, 16 GB of free
space, [Python](https://www.python.org) 3.12+ (tick "Add Python to PATH") and [Node.js](https://nodejs.org) 22.15+.
1. Install [me3](https://github.com/garyttierney/me3/releases) 0.14.0 or later.
2. Copy the `SeamlessCoop` folder (Seamless Co-op) into `natives/` and set `cooppassword` in its `ersc_settings.ini`.
3. Build the mod: run `python -m pip install cryptography pillow numpy`, then double-click `1-install.bat` (or run
   `python tools/install.py`). The games are found through Steam (otherwise use `--er "<Game folder>"` and `--nr "<Game folder>"`) and are
   never modified. At the end, the result is compared with the one other players get: in co-op, everyone must have exactly the same files.
4. Play: double-click `2-play.bat` (or run `.\launch.ps1`). `.\launch.ps1 -CheckOnly` checks everything without starting the game.

Always start the game with `2-play.bat` or `launch.ps1`, not by double-clicking the `.me3` file: the script adds `--no-boot-boost`, without
which me3 0.14.0 crashes at startup with Elden Ring 1.17.2. `start_online = false` must stay in `NightreignPort.me3`.

When the mod is loaded, the title screen shows the Nightreign lettering, "Nightreign Port", the version and the author. The lettering
comes from your Steam library; if it is not there, the Elden Ring logo is left as it is and the mod still works.

## In game
- **Skill**: hold the action button and press the left trigger (A + LT), or **T** on the keyboard.
- **Ultimate art**: hold the action button and press the right trigger (A + RT), or **G** on the keyboard.
- **Sprint**: click the left stick while running; click again, or stop, to end it.
- Nightreign's round gauges show what is ready. The ultimate gauge fills as you fight.
- **Revive**: a hero with no health left crawls for a while; allies revive them by hitting them. Heavy attacks count double, an ultimate art
  that reaches them is enough on its own, and the gauge fills up again if nobody hits them for 3 seconds.
  Arrows, Wylder's hook and the Guardian's whirlwind count too. The Guardian's ultimate revives where he lands, Ironeye's all along the arrow;
  the Duchess's revives nobody.
- **Character creation**: a Nightreign class has its own body, face and voice, so the menu no longer offers to change them.
- **Critical hits**: an enemy caught in a critical hit still takes the blows of everyone else, so no ultimate is wasted on it.
- **Ultimate arts make you invulnerable while you perform them**, as in Nightreign.
- **Outfits**: a hero's outfit protects better as you level up: 2 % less damage every 12 levels, up to 20 %.
- **Quick rest** (off by default, `quick_rest = yes`): walking up to a site of grace you have discovered heals you and refills your
  flasks, with no need to sit, as long as no enemy is within 15 metres. Enemies you killed stay dead. Sitting down is still the long rest
  that brings them back.
- **Spells**: a staff or a seal carries two spells of its own, as in Nightreign: light attack for the first, heavy attack for the second.
  Nothing to memorize. The [guide](docs/GUIDE.md#staffs-seals-and-spells) lists them all.
- **Climbing**: jump, then press jump again against any wall to run up it, about 5 metres. A ledge within reach is grabbed and climbed;
  if there is none, the hero falls back.
- **Falls**: as in Nightreign, falling is harmless on normal ground from any height; the game's bottomless pits are still deadly. With
  `fall_damage = yes`, falls hurt and kill as in Elden Ring.
- A character is recognised by its starting class: a save created before the Nightreign weapons were added keeps its old weapons.

Each of these can be changed in `natives/Nightfarer/nightfarer.ini`: `fall_damage`, `climbing`, `sprint`, `revive`, `unlimited_spirits`,
`infinite_arrows`, `gauges`, `ultimate_invincibility`, `relics`, `grail_relic_slots`, `armor_scaling`, `carried_spells`,
`quick_rest`, `skill_key`, `ultimate_key` and `log`. In co-op, every player must have the same file.

| Character | Skill | Ultimate art | Passive ability |
|---|---|---|---|
| Wylder | Claw Shot | Onslaught Stake | Sixth Sense |
| Guardian | Whirlwind | Wings of Salvation | Steel Guard |
| Ironeye | Marking | Single Shot | Eagle Eye |
| Duchess | Restage | Finale | Magnificent Poise |
| Raider | Retaliate | Totem Stela | Fighter's Resolve |
| Revenant | Summon Spirit | Immortal March | Necromancy |
| Recluse | Magic Cocktail | Soulblood Song | Elemental Defense |
| Executor | Cursed Sword | Aspects of the Crucible: Beast | Tenacity |
| Scholar | Analyse | Communion | Bagcraft |
| Undertaker | Trance | Loathsome Hex | Confluence |

### Relics
Each character has four of their Nightreign relics, sold as talismans. A relic only works for its own character. The stronger it is, the
further its merchant; the strongest ones of most characters also have a drawback, as in Nightreign.

| Tier | Merchant | Price |
|---|---|---|
| 1 | Nomadic merchant on the west coast of Limgrave, near the Coastal Cave | 2,000 runes |
| 2 | Nomadic merchant near the Liurnia Lake Shore site of grace | 6,000 runes |
| 3 | Nomadic merchant by the Forest-Spanning Greatbridge, Altus Plateau | 12,000 runes |
| 4 | Hermit merchant in the east of the Mountaintops of the Giants, south of Stargazers' Ruins | 25,000 runes |

**The 40 relics, the way to each merchant and how to use the Grail are in the [guide](docs/GUIDE.md).**

**Sacred Erdtree Grail** (1,000 runes, Merchant Kalé, Church of Elleh): gives three slots for relics, shown in a row of their own in the
equipment screen, so that your four talisman slots stay free. Put on the relics you want to keep, use the Grail, then put on something else.
The Grail keeps the effects of up to three relics (the oldest one leaves first); its description lists them. It never takes Elden Ring's own
talismans. Use it with no relic on to empty it. Its content is saved per character name in `natives/Nightfarer/vessels.txt`.

### Good to know
- **Wylder**: once per rest, a fatal blow triggers his real Nightreign dodge, and he keeps the health he had.
- **Wylder's hook** brings small enemies to him, and takes him to those too big to be pulled, if the way is clear.
- **Ironeye**: unlimited arrows and fast locked-on shots. The mark is the red cross; it stores the damage dealt, then breaks. The ultimate
  hits twice.
- **Duchess**: Restage deals again half of what enemies within 6 m lost in the last three seconds, whoever dealt it, while a phantom of her
  plays her last moves again. Finale hides her and her
  allies from enemies for 15 s.
- **Raider**: the stela stays for 20 s and can be climbed.
- **Revenant**: the skill brings out the lyre, then R1 calls Helen, R2 Frederick and L1 Sebastian; the same button again, or L2, sends the
  spirit away. Spirits heal slowly while away, and fully at a rest. They try to revive her when she is down. An enemy she kills may
  rise and fight for her for a while. The ultimate makes nearby allies immortal and instantly revives those who are down (30 m).
- **Recluse**: Soulblood Song costs her health, never the last of it, and marks the enemies around her; hitting them gives back health and FP.
- **Executor**: parrying earns points; at 50, the cursed sword is unleashed. L2 ends the stance.
- **Scholar**: Analyse opens a view of its own: left trigger (L2) weakens the enemy in sight, right trigger (R2) helps allies, the skill again
  closes it. During Communion, each blow on a linked enemy also heals. Besides, the more an item is used, the stronger it gets (two extra levels, seen in its effect and not in its name). The count starts
  over with each game session.
- **Undertaker**: the trance lasts 8 s; with a full gauge, hold the skill and press the right trigger for an enhanced 15 s trance that
  dodges on its own. An ally's ultimate offers the Undertaker theirs for 4 s (45 m), without emptying the gauge.

## Playing in co-op (Seamless Co-op)
- Every player must have the same version of this mod, the same `natives/Nightfarer` folder (settings included) and the same version of
  Seamless Co-op.
- The mod does not change any data row that Seamless Co-op changes: this was checked in the memory of the running game.
- Each computer only computes its own player. Effects placed on enemies and allies go through the game, like Elden Ring's own.
- What to look at first in a first session: reviving, the Revenant's ultimate on a downed ally, the ultimate offered to the Undertaker,
  Ironeye's mark hit by several players, the Scholar's Communion, the Revenant's spirits seen by an ally, an ally on the stela.

## Known differences from Nightreign
- Relics are bought and worn as talismans; where to find them and what they cost were chosen for balance.
- The 0.1.1 fixes and what later versions add have not been played in co-op yet (see above for what to look at).
- An enemy counts as too big for Wylder's hook above 2.65 m tall or 1.5 m wide, and every boss does: these limits were chosen.
- In co-op, two effects are simplified, because an extra character cannot be shown on every computer: Necromancy calls a spectre instead of
  raising the enemy itself, and Restage has no phantom (its damage is the same).
- Ironeye's mark breaks once the enemy has lost a tenth of its health, and takes another 6 %: these values were chosen, as Nightreign's
  could not be found in its data.
- The beast form lasts 25 s (a chosen value; Nightreign's could not be found). Using the ultimate again, or L2, ends it.
- A few visual effects need shaders that Elden Ring does not have (s82040, s82045, s83220, s83250, s84150) and may be missing.
- Levelling is Elden Ring's: runes raise attributes one by one, not the whole character at once.
- Weapons found in both games keep Elden Ring's attack timings; starting weapons have Nightreign's.

## Tools (Python 3.12+)
- `tools/install.py`: runs all the others. `--sceller` (for the author) records the fingerprints of the result in `docs/empreintes.json`.
- `tools/extract.py`: reads the game archives without writing to them. The keys come from the game executable and the paths from
  `tools/chemins.txt`; to explore other files, put the [BinderKeys](https://github.com/JKAnderson/BinderKeys) lists in `tools/keys/`,
  renamed `nr_<archive>.txt` and `er_<archive>.txt`.
- `tools/analyze.py`: lists the materials missing from Elden Ring and the bones of each outfit.
- `tools/convert.py`: converts outfits (`mod/parts`, `mod/material`), replaces the shaders missing from Elden Ring and adds the shared
  textures; `convert.py ... sfx`: effect models; `convert.py ... aeg302_000`: the stela.
- `tools/flver.py`: rewrites meshes the way Elden Ring lays them out (used by `convert.py`).
- `tools/portraits.py`: adds the character illustrations to the class selection screen (`mod/menu`). Run it before `classes.py`.
- `tools/classes.py`: adds the characters to the starting classes (stats, outfit, weapons, texts in 15 languages); writes
  `mod/regulation.bin` and `mod/msg`. The 12 original classes are unchanged.
- `tools/beast.py`: turns creature c0010 (the beast) into outfit 5971 and player animations; then run `convert.py ... 5971`.
- `tools/moveset.py`: Nightreign movesets; `tools/skills.py`: skills, ultimates and passives (rules in `skilldata.py`, animation graph in
  `skillgraph.py`, game script in `nightfarer.lua`). Run in this order: `moveset.py`, `classes.py`, `skills.py`.
- `tools/hkx.py`, `tools/tagfile.py`, `tools/fxr.py`: skeletons and animations, behaviour graph, visual effects.
- `tools/hud.py`: gauges, the Recluse's cocktail, spirit health bars; `tools/title.py`: title screen lettering.
- `tools/relics.py`: relics, Grail and their merchants (used by `skills.py`).
- `tools/family.py`: the Revenant's family; `tools/sound.py`: sounds.
- `native/`: the companion DLL (Rust), for what game files cannot do: climbing, falls, gauges, keys, arrows,
  the Grail, the spells carried by staffs. It needs
  [Rust](https://rustup.rs); `native/build.ps1` compiles it and puts it in `natives/Nightfarer/`.
- `tools/regulation.py`: reads and writes `regulation.bin` and the texts (needs Node.js 22.15+).

## Added IDs
For hero n (1 = Wylder), class c = 11 + n: `CharaInitParam` 3000+c, 3100+2c, 3101+2c; `BaseChrSelectMenuParam` 2000+c;
`CharMakeMenuListItemParam` 100200+c; `EquipParamProtector` 9500100+10000(n-1); texts 288100+c and 298000+c; images `MENU_Ch_13` to
`MENU_Ch_22` (`imageId` 17+n).
Items (`EquipParamGoods`): 270000 to 274010 (the Revenant's spirits) and 90000000 + 10 x item + level (Scholar), all new; the game's own are
not changed in the files, because Seamless Co-op uses them.

Skills: `SpEffectParam` 9700000 to 9700544 (540 to 544: Nightreign effects whose number Elden Ring already uses); `Bullet` 97000010 to
97000050, 97100000+ (arrows), 97200000+ (beast); `AtkParam`: Nightreign's +200000000, 880000000+ for the beast; behaviours: Nightreign's
6xxx/7xxx moved to 8xxx/9xxx, arrows 600-799, beast 9900-9918; `LockCamParam` 1500; `EquipParamProtector` 9690000 to 9690300; visual effect
9700370; effect icons 20801 to 20834; animations a289 to a299, a382 to a396; attach points 320 to 336 and 998; `PhantomParam` 1000;
`SwordArtsParam` 1056; `WepAbsorpPosParam` 3 to 11; texts 273000 and 274000 to 274003; effect models 78240 and 78880; images `MENU_NF_*`.

Relics: `EquipParamAccessory` 7700000 to 7700390 (every 10), `EquipParamGoods` 7700000, `SpEffectParam` 9700571 to 9700580 and 9700600 to
9700675; new rows in `ShopLineupParam` in the free numbers of merchants 100500, 100575, 100625, 100750 and 100900.

Outfit IDs are tracked in `docs/registre_ids.csv`.
