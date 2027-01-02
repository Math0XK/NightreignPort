![Nightreign Port: Elden Ring mod with the ten Nightreign characters](docs/images/banner.png)

# Nightreign Port: play the Nightreign characters in Elden Ring

*[Version française](README.fr.md)* · **[Guide: where to find everything](docs/GUIDE.md)** · [Changelog](CHANGELOG.md)

**Nightreign Port is a free Elden Ring mod that brings the ten playable characters of Elden Ring Nightreign, the Nightfarers, to the base game and Shadow of the Erdtree**:
Wylder, Guardian, Ironeye, Duchess, Raider, Revenant, Recluse, Executor, Scholar and Undertaker, with their skills, ultimate arts, movesets, outfits and relics, and Nightreign's
sprint and wall climbing.

[![Watch the 0.4.0 trailer: the ten Nightfarers in Elden Ring](docs/images/clip.jpg)](https://youtu.be/p2_5QK7N_3Y)

**[Watch the 0.4.0 trailer on YouTube](https://youtu.be/p2_5QK7N_3Y)**

# MADE TO WORK WITH SEAMLESS CO-OP
**Play the ten Nightfarers with your friends, across the whole of Elden Ring.** The mod also runs without Seamless Co-op, solo and offline.

> ### ⚠️ Pre-release
> **Version 0.4.1 is a test version, not a final one.** It has been played solo, but its co-op changes are still being tested: expect bugs, and keep a
> copy of your saves. Something wrong? Click *Report a problem* in `NightreignPort.bat` (or run `scripts/3-report.bat`) and open an [issue](https://github.com/Math0XK/NightreignPort/issues).

> ## Read this first
> **This mod is FREE.** If you paid to play it, something is very wrong. Always download it from its official source:
> [github.com/Math0XK/NightreignPort](https://github.com/Math0XK/NightreignPort).
>
> - **You must own your own copy of both games**, installed on your computer: *Elden Ring* (with *Shadow of the Erdtree*) **and**
>   *Elden Ring Nightreign* (with *The Forsaken Hollows*). In co-op, this applies to **every player**.
> - **This repository contains no game files**: no models, textures, sounds or data. `NightreignPort.bat` builds the mod on your computer from
>   your own copies. It never changes the game folders and never uploads anything.
> - **Do not share the `mod/` folder once it is built**: it contains data taken from the games. Share the project instead; everyone builds
>   their own.
> - **Never on the official servers.** The mod is played offline or with Seamless Co-op, with Easy Anti-Cheat off, always started with
>   `NightreignPort.bat` or `scripts/2-play.bat`. Connecting a modified game to FromSoftware's servers can get your account banned.
> - **Free, unofficial fan project**, not affiliated with or endorsed by FromSoftware, Bandai Namco or the author of Seamless Co-op.
>   *Elden Ring* and *Nightreign* are trademarks of their respective owners.
> - **Made with the help of AI.** Artificial intelligence was used to create this mod.
> - **Provided as is, without warranty, at your own risk.** Your saves are copied to `_backup/` when the mod starts the game, if they have
>   changed; only the last copies are kept (five, and one for each of the last five days of play). Keep a separate copy as well.

Brings the characters of Elden Ring Nightreign to Elden Ring, with Mod Engine 3 and Seamless Co-op.
The 10 characters are extra starting classes, with their own outfit, starting weapon, moveset, skill, ultimate art and passive ability.
All of them have been created and played in game, offline and solo. Several co-op sessions took place, and the problems they showed have been worked on.
**What versions 0.3.0 to 0.4.1 change has not been played in co-op yet**.

In game, everything the mod adds is translated into the 15 languages of Elden Ring. Names and descriptions are Nightreign's official ones; only
the descriptions of the Grail and of the outfits, and the welcome message, were written for this mod.

> If you notice a translation mistake, please report it in the [Issues of the official GitHub](https://github.com/Math0XK/NightreignPort/issues).

## Installation
What you need, on Windows:

| | Version |
|---|---|
| Elden Ring with Shadow of the Erdtree, on Steam | up to date (executable 2.7.2.0) |
| Elden Ring Nightreign with The Forsaken Hollows, on Steam | up to date (executable 1.3.3.0) |
| [me3](https://github.com/garyttierney/me3/releases) (Mod Engine 3) | 0.14.0 or later |
| [Seamless Co-op](https://www.nexusmods.com/eldenring/mods/510) | latest; needed to play together, optional to play solo |
| [Python](https://www.python.org/downloads/windows/) | 3.12 or later; [one more step after installing it](#installing-python) |
| [Node.js](https://nodejs.org) | 22.15 or later |
| Free space | 20 GB on the drive that holds the mod |
| Internet connection | to install these programs and the Python add-ons; building the mod needs none |

#### Installing Python
Python's website now offers the **Python install manager** first. It does not contain Python itself, which it downloads the first time it is used:
1. Install it, then open a terminal (right-click the Start button, then *Terminal*).
2. Type `py` and press Enter. If it asks a question, the answer it suggests is fine.
3. Wait until `>>>` shows, then close the terminal. Python is ready.

If you take the older "standalone installer" instead, tick "Add python.exe to PATH" in its first window; the steps above are then not needed.

1. Extract the mod in a folder of its own, **outside the game folders**.
2. Double-click `NightreignPort.bat`. A window opens, in English or French like your Windows (you can change it at the top right), and guides you to the end:
   - **Get ready**: it finds both games through Steam and shows what is missing, with a button for each thing: the program's website, the Python add-ons,
     Seamless Co-op and its password. It installs none of these programs by itself.
   - **Build the mod**: it took 14 minutes on the author's computer; allow half an hour or more on a slower one. The window shows the step, the file being read or written, and the time left. The game folders are only read. At the end, the result is compared with the one
     other players get: in co-op, everyone must have exactly the same files.
   - **Settings**: all the mod's options, each explained when you point at it.
   - **Play**: in co-op or solo.
   Windows may first ask whether you want to run this file, because it comes from the Internet and the mod carries no paid signature: click *Run*. To avoid the question,
   right-click the ZIP before extracting it, then *Properties*, *Unblock*, *OK*.
   A text window shows for less than a second, then the mod's own. Windows reads that window from [`tools/setup/Program.cs`](tools/setup/Program.cs) each time: the mod has no `.exe`.
   If you would rather not run it, use [the scripts](#without-the-window-the-scripts).
3. The next times, open `NightreignPort.bat` again: it goes straight to **Play**.

**A game that is not in your Steam libraries** (moved, or on another drive): the window asks for its folder and remembers it. You still need your own copy of both games.

**Without Seamless Co-op**, the mod starts solo by itself. If it is installed, the window has a button for each. Solo characters are kept in
`NightreignPort.sl2`, and co-op ones in Seamless Co-op's own save (`.co2`): neither sees the other's, and the save of the
unmodified game (`ER0000.sl2`) is never used.

Always start the game with `NightreignPort.bat`, `scripts/2-play.bat` or `launch.ps1`, not by double-clicking the `.me3` file: the script adds `--no-boot-boost`, without
which me3 0.14.0 crashes at startup with Elden Ring 1.17.2. `start_online = false` must stay in both `.me3` files.

When the mod is loaded, the title screen shows the Nightreign lettering, "Nightreign Port", the version and the author. The lettering
comes from your Steam library; if it is not there, the Elden Ring logo is left as it is and the mod still works.

### Without the window: the scripts
Everything the window does can be done with the files it uses itself:

| To | Do this |
|---|---|
| Build the mod | `py -m pip install cryptography pillow numpy` once, then double-click `scripts/1-install.bat`; or run `py tools/install.py` in the mod's folder, with `--er "<Game folder>" --nr "<Game folder>"` if a game is not found |
| Play | Double-click `scripts/2-play.bat`; it is co-op if Seamless Co-op is in `natives/`, solo otherwise |
| Play solo with Seamless Co-op installed | `.\launch.ps1 -Solo` |
| Check everything without starting the game | `.\launch.ps1 -CheckOnly` |
| Change the settings | Edit `natives/Nightfarer/nightfarer.ini` with Notepad |
| Make a problem report | Double-click `scripts/3-report.bat` |

Seamless Co-op then has to be put in place by hand: copy its `SeamlessCoop` folder into `natives/` and set the password in `ersc_settings.ini`.

## In game
- **Skill**: hold the action button and press the left trigger (A + LT), or **T** on the keyboard.
- **Ultimate art**: hold the action button and press the right trigger (A + RT), or **G** on the keyboard.
- **Sprint**: click the left stick while running; click again, or stop, to end it. As in Nightreign, running and sprinting use no stamina, except in boss fights.
  Jumping during a sprint gives Nightreign's long jump.
- Nightreign's round gauges show what is ready. The ultimate gauge fills with each blow, whatever its damage: about 85 with a sword,
  45 with a colossal weapon. As in Nightreign, it also fills by itself in combat (0.3% per second), and with each enemy killed: 1.5%, or 0.5% when an ally kills it.
- **Revive**: a hero with no health left crawls for a while; allies revive them by hitting them. As in Nightreign, the gauge holds 40 points
  on a first fall, 90 on a second and 240 from the third; a blow takes off about 9 (dagger, claws) to 22 (colossal weapon), more with a heavy or charged attack.
  It fills up again if nobody hits them for 3.5 seconds, and they die after 15 seconds without help. Three minutes on their feet, or a rest, forgive a fall.
  Arrows, Wylder's hook and the Guardian's whirlwind count too. The Guardian's ultimate always revives where he lands, Ironeye's takes off 90 points all along the arrow;
  the Duchess's revives nobody. Everyone sees the gauge above a downed ally, who can be locked onto as long as they lie there, and whose controller
  shakes at each blow. There is no time limit during a boss fight. Defeating a boss gets everybody back up, with their runes.
- **Co-op bosses** (`nightreign_boss_scaling`): they have at least the health, posture and resistances Nightreign gives them for your number of
  players. Seamless Co-op's own scaling stays in charge where it is harder.
- **Character creation**: a Nightreign class has its own body, face and voice, so the menu no longer offers to change them.
- **Critical hits**: an enemy caught in a critical hit still takes the blows of everyone else, so no ultimate is wasted on it.
- **Ultimate arts make you invulnerable while you perform them**, as in Nightreign.
- **Outfits**: a hero's outfit protects better as you level up: 2 % less damage every 12 levels, up to 20 %.
- **Quick rest** (on by default, `quick_rest = no` turns it off): walking up to a site of grace you have discovered heals you and refills your
  flasks, with no need to sit, as long as no enemy is within 15 metres. Enemies you killed stay dead. Sitting down is still the long rest
  that brings them back.
- **Spells**: a staff or a seal carries two spells of its own, as in Nightreign: light attack for the first, heavy attack for the second.
  Nothing to memorize. The [guide](docs/GUIDE.md#staffs-seals-and-spells) lists them all.
- **Climbing**: jump, then press jump again against any wall to run up it, about 5 metres. A ledge within reach is grabbed and climbed;
  if there is none, the hero falls back. Wall jumps also work against the body of an enemy.
- **In the air**: the stick steers the hero, who falls as fast as in Nightreign. Landing from 8 metres or more is heavy: a hero on the move rolls, or
  keeps sprinting, instead of stopping. The roll is the ordinary one, also for heroes with a dodge of their own.
- **Spiritsprings**: no need for Torrent: jump in the stream, and steer with the stick.
- **Falls**: as in Nightreign, falling is harmless on normal ground from any height; the game's bottomless pits are still deadly. With
  `fall_damage = yes`, falls hurt and kill as in Elden Ring.
- A character is recognised by its starting class: a save created before the Nightreign weapons were added keeps its old weapons.

Each of these can be changed in the "Settings" page of `NightreignPort.bat`, or by hand in `natives/Nightfarer/nightfarer.ini`: `fall_damage`, `climbing`, `sprint`, `revive`, `unlimited_spirits`,
`infinite_arrows`, `gauges`, `ultimate_invincibility`, `relics`, `grail_relic_slots`, `armor_scaling`, `carried_spells`,
`quick_rest`, `nightreign_boss_scaling`, `skill_key`, `ultimate_key` and `log`. In co-op, every player must have the same settings.
Two more are up to each player: `nightreign_title_music = no` brings back Elden Ring's title screen, without Nightreign's music and blue smoke,
and `welcome_message = no` hides the welcome message of the first start.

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

### How playable is each character?
These gauges are estimates from play sessions. **100% means fully playable**, not identical to Nightreign: small differences and bugs remain, listed in
the [issues](https://github.com/Math0XK/NightreignPort/issues) and in [Known differences](#known-differences-from-nightreign).

| Character | Playable | Main things left to fix |
|---|---|---|
| Wylder | `████████████████████` 100% |  |
| Ironeye | `████████████████████` 100% |  |
| Duchess | `████████████████████` 100% |  |
| Revenant | `████████████████████` 100% |  |
| Scholar | `████████████████████` 100% |  |
| Undertaker | `████████████████████` 100% |  |
| Recluse | `███████████████████░` 95% | Cocktails and ultimate confirmed in play, solo: to be confirmed in co-op |
| Raider | `███████████████████░` 95% | The Totem Stela now lifts allies: to be confirmed in co-op |
| Guardian | `███████████████████░` 95% | In co-op, his ultimate may fail to revive a downed ally ([#48](https://github.com/Math0XK/NightreignPort/issues/48)) |
| Executor | `███████████████████░` 95% | Cursed sword and beast form corrected: to be confirmed in play |

### Other outfits
Each character's five other Nightreign outfits are sold by ten merchants off the beaten track, for 1,500 to 25,000 runes: the further the merchant, the rarer
the outfit. Only the looks change. Where to find them: [guide](docs/GUIDE.md#the-outfits).

### Relics
Each character has four of their Nightreign relics, sold by merchants. A relic only works for its own character. The stronger it is, the
further its merchant; the strongest ones of most characters also have a drawback, as in Nightreign.

| Tier | Merchant | Price |
|---|---|---|
| 1 | Nomadic merchant on the west coast of Limgrave, near the Coastal Cave | 2,000 runes |
| 2 | Nomadic merchant near the Liurnia Lake Shore site of grace | 6,000 runes |
| 3 | Nomadic merchant by the Forest-Spanning Greatbridge, Altus Plateau | 12,000 runes |
| 4 | Hermit merchant in the east of the Mountaintops of the Giants, south of Stargazers' Ruins | 25,000 runes |

**The 40 relics, the way to each merchant and how to use the Grail are in the [guide](docs/GUIDE.md).**

**Sacred Erdtree Grail** (1,000 runes, Merchant Kalé, Church of Elleh): gives three slots for relics, in a row of their own in the equipment
screen. Relics are put on and taken off there, like any equipment; talisman slots do not accept them, and stay free for Elden Ring's talismans.
Its content is saved per character name in `natives/Nightfarer/vessels.txt`.

### Good to know
- **Wylder**: once per rest, a fatal blow triggers his real Nightreign dodge, and he keeps the health he had.
- **Wylder's hook** brings small enemies to him, and takes him to those too big to be pulled, if the way is clear. Jump during the flight to leap
  on; keep the stick forward to land sprinting. It also grips walls and the ground. While aiming, Nightreign's reticles show the enemy or the place it would
  reach, in red if nothing is within reach.
- **Ironeye**: unlimited arrows and fast locked-on shots. The heavy attack looses three arrows in a fan: up close, all three hit. The mark is the red cross; it stores the damage dealt, then breaks. The ultimate
  hits twice.
- **Duchess**: Restage deals again half of what enemies within 15 m lost in the last three seconds, whoever dealt it: a phantom of each enemy
  hit goes through its last seconds again while the hits land. Finale hides her and her allies from enemies for 15 s: they are neither seen
  nor heard.
- **Guardian**: with the shield up, a dodge to any side plants a heavy stance: slower steps, but blows cost far less stamina, and any halberd strikes from
  behind the shield. Lowering the guard ends it. The wings of the ultimate protect as long as its gauge lasts.
- **Raider**: the stela lifts whoever stands where it rises, allies and characters included. It stays for 20 s and can be climbed.
  Where there is no room for it (low ceiling, narrow corridor), it breaks as it comes out: it still strikes, but lifts nobody.
- **Revenant**: the skill brings out the lyre, then R1 calls Helen, R2 Frederick and L1 Sebastian; the same button again, or L2, sends the
  spirit away. Spirits heal slowly while away, and fully at a rest. They try to revive her when she is down. An enemy she kills may
  rise and fight for her for a while. The ultimate makes nearby allies immortal and instantly revives those who are down (30 m).
- **Recluse**: Soulblood Song costs her health, never the last of it, and marks the enemies around her; hitting them gives back health and FP.
  Her cocktails grow with her level or her staff's upgrades, whichever is further along.
- **Executor**: parrying earns points; at 50, the cursed sword is unleashed. L2 ends the stance. The beast form empties the ultimate gauge in 15 s;
  using the ultimate again, or L2, ends it and keeps what is left.
- **Scholar**: Analyse opens a lens: left trigger (L2) weakens the enemies observed, right trigger (R2) strengthens the Scholar and their allies,
  the skill again closes it at no cost. With a full dial, R2 gives a brief shield that sends the next hit back as a shockwave. During Communion, linked heroes recover 30 % of the damage linked enemies take. Besides, the more an item is used, the stronger it gets (two extra levels, seen in its effect and not in its name). The count starts
  over with each game session. The Scholar also carries twice as many of these items, and half as many more throwing knives, 99 at most; a pot still needs a free cracked pot.
- **Undertaker**: the trance lasts 8 s; with a full gauge, hold the skill and press the right trigger for an enhanced 15 s trance that
  dodges on its own. An ally's ultimate offers the Undertaker theirs for 4 s (45 m), without emptying the gauge. So does dodging an enemy's grab.

## Playing in co-op (Seamless Co-op)
- Every player must have the same version of this mod, the same `natives/Nightfarer` folder (settings included) and the same version of
  Seamless Co-op.
- The mod does not change any data row that Seamless Co-op changes: this was checked in the memory of the running game.
- Each computer only computes its own player. Effects placed on enemies and allies go through the game, like Elden Ring's own.
- What to look at first in a first session: reviving, the Revenant's ultimate on a downed ally, the ultimate offered to the Undertaker,
  Ironeye's mark hit by several players, the Scholar's Communion, the Revenant's spirits seen by an ally, an ally on the stela.

## Known differences from Nightreign
- Where to find relics and what they cost were chosen for balance.
- Some features have not been tested with Seamless Co-op yet.
- An enemy counts as too big for Wylder's hook above 2.65 m tall or 1.5 m wide, and every boss does.
- In co-op, Restage has no phantom (its damage is the same). Even alone, humans (the enemies that wear armor sets) have none, and at most three
  enemies of the same kind.
- Necromancy raises neither bosses nor humans, and three enemies at most at once. In co-op, each computer moves the risen enemy by itself: players may
  not see it at quite the same place, and only the one on the Revenant's computer deals damage.
- Ironeye's mark breaks once the enemy has lost a tenth of its health, and takes another 6 %: these values were chosen, as Nightreign's
  could not be found in its data.
- A few visual effects need shaders that Elden Ring does not have (s82040, s82045, s83220, s83250, s84150) and may be missing.
- Levelling is Elden Ring's: runes raise attributes one by one, not the whole character at once.
- Weapons found in both games keep Elden Ring's attack timings; starting weapons have Nightreign's.

## If your antivirus raises an alert
On 2026-12-29, Microsoft Defender started to block the download of version 0.3.4 as `Trojan:Script/Wacatac.B!ml`. That version was withdrawn.

**It is very probably a false alarm.** `!ml` means that the alert comes from an automatic guess (machine learning), not from a known virus. The blocked ZIP was, byte for byte,
the one made from the code published here. The same files, extracted or put in a new ZIP, raised no alert, and neither did version 0.3.3. Mods are often mistaken for something else:
this one is unsigned, little known, and has scripts and a DLL that changes the game while it runs.

Since version 0.3.5, the mod has no `.exe` any more: its window is opened by Windows itself, from code that you can read. This makes a new alert less likely, not impossible.

If it happens to you:
1. **Do not turn your antivirus off**, and do not force a file through that you have doubts about.
2. Check that the ZIP comes from [this project's versions page](https://github.com/Math0XK/NightreignPort/releases) or its Nexus Mods page, not from a copy elsewhere. GitHub shows the SHA-256 of each file; yours must be the same:
   `Get-FileHash .\NightreignPort-X.Y.Z-pre-release.zip` in PowerShell.
3. Update your antivirus, then download the file again: such alerts are often corrected within days.
4. [Open an issue](https://github.com/Math0XK/NightreignPort/issues) with the exact name of the alert, the file it names and the version of the mod. You can also [tell Microsoft](https://www.microsoft.com/en-us/wdsi/filesubmission) that the detection is wrong.

## If something goes wrong
| What you see | What to do |
|---|---|
| "Python was not found", or `python` opens the Microsoft Store | Follow [Installing Python](#installing-python), then open the window again |
| The window stays on "Checking…" the first time | Python may be downloading itself, without showing it: wait a few minutes. To see it happen, close the window and follow [Installing Python](#installing-python) |
| "A Python module is missing" | Run the command shown on screen, or use the "Install…" button of the window |
| "Smart App Control" of Windows 11 blocks the mod | It refuses programs without a paid signature, like this mod's, and has no button to go on. The mod cannot run while it is on |
| The window does not open | Use [the scripts](#without-the-window-the-scripts): they do the same work, as text |
| "Virus detected", `Trojan:Script/Wacatac.B!ml`, or a file removed by your antivirus | See [If your antivirus raises an alert](#if-your-antivirus-raises-an-alert) |
| "is at version ...; this mod is made for ..." | Update the game in Steam. If it is up to date, wait for a new version of the mod: it is tied to the game's version |
| "file(s) differ from those of the other players" | Check that both games are unmodified (Steam: *Verify integrity of game files*), then install again |
| The game closes at startup | Start it with `NightreignPort.bat` or `scripts/2-play.bat`, not from Steam nor with the `.me3` file |
| "Seamless Co-op found in natives" fails | The `SeamlessCoop` folder must be directly in `natives/`, with `ersc.dll` and `ersc_settings.ini` inside. Remove it to play solo without it |
| Your characters are missing | Solo and co-op use two different saves: start the game the same way as when you created them |
| A crash, or a feature that does nothing | Close the game, click *Report a problem* in the window or double-click `scripts/3-report.bat`, and [send the report](#reporting-a-problem-or-an-idea) |

## Reporting a problem or an idea
Everything goes in the [Issues of the project](https://github.com/Math0XK/NightreignPort/issues), one bug or idea each, with a form to fill in. If yours is
already there, add a 👍 to it instead: the most wanted ideas are looked at first.

For a bug, close the game and, before you play again, click *Report a problem* in the "Play" page of the window, or double-click `scripts/3-report.bat`. It makes a ZIP in `_reports/` to attach to the form, with the versions, your settings
and the logs of the last two sessions. It sends nothing, and leaves out your co-op password, your user name and your saves. A video helps a lot.
Never share `ersc_settings.ini`: it contains your co-op password.

## Updating and uninstalling
- **New versions**: they come out on [GitHub](https://github.com/Math0XK/NightreignPort/releases). The launcher warns you when Steam updated Elden Ring and the mod
  is not made for that version yet.
- **Looking for new versions** (off by default): turn it on in the "Settings" page of the window. The window and `scripts/2-play.bat` then ask GitHub for the list of versions, and
  tell you if yours is old. Nothing is downloaded or installed, and no personal information is sent; as with any website,
  GitHub sees your IP address. With the option off, the mod only goes online if you click *Check now* in the "Play" page.
  The Nexus Mods version does not have this option at all.
- **Update**: close the game, extract the new version over the old one, then open `NightreignPort.bat` and build the mod again (or run the scripts again). In co-op, everyone updates together.
  The settings go back to their default values; `natives/SeamlessCoop` is kept.
- **Uninstall**: delete the mod's folder. The game folders were never changed. Your saves stay in `%APPDATA%\EldenRing`; do not load a
  character made with this mod without it.

## For developers
How the mod is built, what each tool does and which IDs it adds: [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).
What to check before a release: [docs/TESTING.md](docs/TESTING.md).

## Credits
- FromSoftware and Bandai Namco, for both games.
- [Mod Engine 3](https://github.com/garyttierney/me3) by garyttierney, which loads the mod without touching the game.
- [Seamless Co-op](https://www.nexusmods.com/eldenring/mods/510) by LukeYui, not included here.
- [BinderKeys](https://github.com/JKAnderson/BinderKeys) (file names in the archives; Apache 2.0 license),
  [fromsoftware-rs](https://github.com/vswarte/fromsoftware-rs) and
  [The Grand Archives' table](https://github.com/The-Grand-Archives/Elden-Ring-CT-TGA) (knowledge of the game's memory).
- Everyone who took part in the test sessions.

## License
The code and documentation of this project are under the [PolyForm Noncommercial License 1.0.0](LICENSE): you may use, change and share them for any
noncommercial purpose, as long as you pass on the license and its notice ("Required Notice"). Selling the mod, or a work based on it, is not allowed.
Parts that come from other projects keep their own license. It does not cover what belongs to FromSoftware and Bandai Namco: names, texts and data of both games, and the `mod/` folder built from your copies,
which must not be shared.
