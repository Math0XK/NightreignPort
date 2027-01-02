# Changelog

In co-op, every player must have the same version.

## Unreleased

### Fixed
- Installation: the window could show a recent Node.js as right, then refuse to build because it was "too old". The build now looks for Node.js in the same places as the check
  ([#52](https://github.com/Math0XK/NightreignPort/issues/52)).
- Installation: when Node.js is refused, the message gives its version and where it is, and a Node.js that does not answer is no longer called too old.

## 0.4.1 (pre-release, 2027-01-02)
**Pre-release: played solo; not tested in co-op yet.** Every player needs this version, and the mod must be built again.

### Changed
- Recluse: the cocktails at last deal their own damage, in their own element. Only the strength of the weapon held counted: they were all equally weak, whatever
  the mix, her level or her staff. They now grow with her level or her staff's upgrades, whichever is further along, more than four times as strong at the end
  ([#12](https://github.com/Math0XK/NightreignPort/issues/12)).
- Every character: jumping during a sprint gives Nightreign's long jump.

### Fixed
- Recluse: the magic blade of the magic and lightning cocktail never touched anything.
- Every character: a hero put down while rolling could stay on their feet, invincible, with a single health point. They now always fall ([#50](https://github.com/Math0XK/NightreignPort/issues/50)).
- Guardian: the blow from behind the shield does damage with every halberd, not only his own ([#49](https://github.com/Math0XK/NightreignPort/issues/49)).
- Guardian: the whirlwind made longer by Stone Stake did less damage than the ordinary one. Each of its hits is stronger ([#51](https://github.com/Math0XK/NightreignPort/issues/51)).
- Climbing: on a high ledge the legs follow Nightreign's movement to the end, and the hero no longer hangs still before pulling themselves up ([#6](https://github.com/Math0XK/NightreignPort/issues/6)).
- Recluse: Soulblood Song gives focus points back again when a marked enemy is hit ([#47](https://github.com/Math0XK/NightreignPort/issues/47)).
- Every character: after a fall, the roll on landing is the ordinary roll, also for those with a dodge of their own ([#46](https://github.com/Math0XK/NightreignPort/issues/46)), and the sprint goes on after it ([#45](https://github.com/Math0XK/NightreignPort/issues/45)).
- Installation: the window and `scripts/1-install.bat` explain how to install Python with its new install manager, which has no "Add Python to PATH" box.
- Installation: the window announces 14 to 30 minutes for the build, instead of the 14 it took on the author's computer.

## 0.4.0 (pre-release, 2027-01-01)
**Pre-release: played solo; not tested in co-op yet.** Every player needs this version, and the mod must be built again.

### Added
- Every character can ride a spiritspring on foot, as in Nightreign: jump in the stream, whether standing, walking, running or sprinting. The rise has
  Nightreign's animations, the stick steers it, and the landing never hurts. Torrent still uses them as before ([#23](https://github.com/Math0XK/NightreignPort/issues/23)).
- Every character: the wall jump also works against the body of an enemy ([#40](https://github.com/Math0XK/NightreignPort/issues/40)).
- Wylder: while aiming the claw shot, Nightreign's other reticle shows where it would grip the walls or the ground, in red if nothing is within reach.

### Fixed
- Executor: striking without a pause kept the beast form forever. When its time is up, the blow under way lands and the form ends, whatever is pressed, as in Nightreign.
- Executor: no critical hit any more in beast form, where the hero showed through for a moment. Nightreign's beast has none.
- Executor: using the ultimate during the cursed sword's stance puts an end to the stance. The hero acted as if it were still there
  ([#22](https://github.com/Math0XK/NightreignPort/issues/22)).
- Executor: with the cursed sword drawn, guarding and walking use Nightreign's own poses. They were Elden Ring's ordinary ones.
- Executor: the cursed sword goes back to its sheath in the left hand. It jumped there at the first instant of the movement.
- Executor: a parry with the cursed sword is perfect during a third of a second, each time the guard is raised. This window was shorter, and shrank down to nothing when the guard was
  raised again and again: good parries counted as missed, and cost the stamina of an ordinary guard. A perfect parry lets no damage through any more, instead of a quarter.
- Every character: the skill's keys pressed during an attack are remembered until the next move can start, as in Nightreign, also on the keyboard. Once released, only the trigger
  was left: with the cursed sword drawn, sheathing it struck instead. In beast form, these keys were often lost, and never worked on the keyboard: they now give the final blow, or end the form for the
  ultimate art ([#34](https://github.com/Math0XK/NightreignPort/issues/34)).
- Executor: a perfect parry with the cursed sword costs a tenth of the stamina, as in Nightreign. It cost as much as an ordinary guard, also when drawing the sword just before a blow
  ([#33](https://github.com/Math0XK/NightreignPort/issues/33))
- The Executor's Blade guards as in Nightreign: physical damage blocked entirely (45% before), and slightly less stamina lost.
- Undertaker, Confluence: rolling through an enemy's grab now offers an ultimate art, as an ally's does ([#19](https://github.com/Math0XK/NightreignPort/issues/19)).
  The offer lasts 4 s, as in Nightreign's files, instead of 3. The ultimate art of another Undertaker counts too, unless it was itself offered.
- Scholar, Bagcraft: twice as many of each item with levels can be carried, and half as many more throwing knives, 99 at most. A pot still needs a free cracked pot.
- Wall jump: the hero rose twice as high as in Nightreign, in slow motion. They now fall as fast as there. With the stick held towards the wall, they come back against it instead
  of drifting away, and can catch the ledge above.
- Wylder: the claw shot starts to recharge when it is fired, on releasing the keys, not on pressing them: aiming and giving up costs nothing. While aiming, Nightreign's reticle
  surrounds the enemy the chain would reach ([#31](https://github.com/Math0XK/NightreignPort/issues/31)).
- Wylder: the claw shot grips the ground again, as well as walls, and pulls the hero to that place. It looks for it as Nightreign does: 20 m ahead, tilted like the camera, then
  downwards. Only what stood straight ahead counted, so that on open ground nothing did but enemies.
- Wylder: the flaming attack after the claw shot holds the greatsword the right way round. After a blow received or guarded, the wrist stayed in its resting grip, and the blade
  pointed backwards until the next ordinary attack. This concerned the moves of every character.
- Every character: running and sprinting no longer use stamina, which even comes back slowly, as in Nightreign. Only the fight against a boss makes them tiring.
- Undertaker, Loathsome Hex: the charge stops at the locked enemy, or at the first one straight ahead, and she leaps backwards. It always went on for its 27 m
  ([#41](https://github.com/Math0XK/NightreignPort/issues/41)).
- Executor: the shine of the cursed sword no longer fills the screen. It was a hundred times too big ([#33](https://github.com/Math0XK/NightreignPort/issues/33)).
- Every character: the skill's keys pressed while it recharges do nothing, as in Nightreign. During an attack, the weapon's own skill came out instead
  ([#35](https://github.com/Math0XK/NightreignPort/issues/35)).
- Building the mod under Wine gives the same files as under Windows: one of them differed by the last digit of a few numbers ([#37](https://github.com/Math0XK/NightreignPort/issues/37)). **Not confirmed there yet.**
- Every character: in mid-air, after a jump or off an edge, the stick moves the hero, and they fall as fast as in Nightreign, nearly three times faster than in Elden Ring
  ([#30](https://github.com/Math0XK/NightreignPort/issues/30)).
- Every character: the heavy landing starts at 8 m, as in Nightreign. Elden Ring also has a middle one from 4 m, which stopped the hero. From 8 m, a hero on the move rolls instead of
  stopping, and a sprinting one keeps sprinting, with a roll beyond 10 m ([#30](https://github.com/Math0XK/NightreignPort/issues/30)).
- Every character: the ultimate gauge gains 0.3% per second in combat instead of 0.1%, and each enemy killed brings 1.5%, or 0.5% when an ally kills it, as in Nightreign.
- Undertaker, Loathsome Hex: the great spear of bones she throws herself forward with can be seen. Only its trail was, and she held nothing.
- Undertaker: black flashes across the screen and stutter, above all during Loathsome Hex, but whenever her hammer was in hand. The model of the bone
  spear, always loaded with it, carried data its Elden Ring material does not know.
- Every character: neither the skill nor the ultimate art can be used any more while an enemy holds the hero. They freed them from any grab
  ([#24](https://github.com/Math0XK/NightreignPort/issues/24)).
- Building the mod: each file read from the games is checked. A damaged one is read again, straight from the drive; if that is not enough, the build stops at once, names the file and says what to do.
  It used to stop later on "incomplete decompression", without a name ([#25](https://github.com/Math0XK/NightreignPort/issues/25)).
- Ironeye: shooting while aiming (left bumper, then right) fires again. The hero stood with their arms spread, and no arrow left ([#26](https://github.com/Math0XK/NightreignPort/issues/26)).
- Duchess and Revenant: attacks from a running jump had the same fault, and so did the heavy one with both hands, for the Duchess from a running jump, for everyone after a wall jump.
- Wylder: jump attacks right after the leap of the claw shot. The heavy one with both hands did nothing, nor did any with a good part of Elden Ring's weapons.
- Ironeye: Marking is given back when something, such as a blow, prevents its dash from starting. Its cooldown ran for nothing ([#27](https://github.com/Math0XK/NightreignPort/issues/27)).
- Revenant: the trails of her spectral claws and the blows themselves follow the tips of Nightreign's own claws, up to 2.7 m from the hand. The trails started at the hand, and the
  blows stopped at a fixed 1.5 m ([#32](https://github.com/Math0XK/NightreignPort/issues/32)).
- Recluse: an enemy hit by a cocktail holds the cocktail's own affinity, whatever weapon is held. A torch in the other hand left its fire there instead
  ([#28](https://github.com/Math0XK/NightreignPort/issues/28)).
- Recluse: affinities can still be collected from an enemy that just died, for four seconds, the time to react
  ([#29](https://github.com/Math0XK/NightreignPort/issues/29)).
- Guardian and Raider: a locked enemy is faced again while moving, also behind the shield, and a fight no longer empties their stamina. The game multiplies the tilt of the stick by
  the size of the body: these two, the tallest, kept starting to run fast, back turned.
- Undertaker: her skill starts to recharge when the trance ends, as in Nightreign. It did so when it started, and half of the wait was over by the end
  ([#42](https://github.com/Math0XK/NightreignPort/issues/42)). The Raider's waits for the end of his move too.
- Undertaker: during the trance, she runs fast as soon as she moves, as in Nightreign ([#43](https://github.com/Math0XK/NightreignPort/issues/43)).
- Executor: the shine of the cursed sword lies along its blade. It was a quarter turn off.
- Executor: the end of the beast form no longer shows the body untwisting for a moment.
- Every character: climbing a low ledge, the feet reach the stone at once. The hero floated up to it in the posture of a landing.
- Wylder: an attack right after the leap of the claw shot uses the current grip. It used that of the last jump.

## 0.3.5 (pre-release, 2026-12-29)
**Pre-release: played solo; what concerns allies since 0.3.0 is still to be confirmed in co-op.** Every player needs this version, and the mod must be built again.
Version 0.3.4 was withdrawn: everything it brought is here.

### Added
- `NightreignPort.bat`: opens a window, in English or French, that checks what is missing, builds the mod, file by file under your eyes, and starts it. Games are still found through Steam; one that is
  not in its libraries can be given by hand.
- Its "Settings" page changes every option of the mod, with an explanation for each. `nightfarer.ini` still works by hand.
- An option, off by default, to look for new versions of the mod on GitHub. Nothing is downloaded. The Nexus Mods version does not have it.

### Changed
- `1-install.bat`, `2-play.bat` and `3-report.bat` are now in the `scripts` folder: `NightreignPort.bat` is the only file to open.
- No `.exe` any more: 0.3.4 had one for its window. `NightreignPort.bat` opens the same window from its source code, with Windows' own PowerShell, and no text window stays open beside it.
- The saves are only copied to `_backup` when they have changed, and only the last copies are kept: five, and the last one of each of the last five days of play. There was one more at every start, up to 250 MB
  each. **Older copies are removed the first time the mod starts**: to keep one for good, give its folder another name first.

### Fixed
- Every hero walked, ran and sprinted (Elden Ring's own sprint) at half speed since 0.3.3, with feet that hardly moved: the standing postures counted as a movement of their own.
  They are back to the speed of an ordinary character ([#21](https://github.com/Math0XK/NightreignPort/issues/21)).
- The build could stop with "1 file(s) differ from those of the other players" on `chr/c0000_a9x.anibnd.dcx`: the last digits of a calculation, which can differ from one computer to another, were
  written into the beast's animations. They no longer are ([#20](https://github.com/Math0XK/NightreignPort/issues/20)).
- Executor: the beast form and the standing postures no longer share a variable, which could raise errors during the transformation.
- Walking while using an item, or while drawing or putting away a weapon, no longer makes the legs slide: this affected every hero.
- Executor, cursed sword: light and heavy strikes deal their damage again, parries fill the blade, and the blade revealed at 50 points burns from hilt to tip. While it is drawn,
  neither the grip nor the weapon can be changed, and only the flasks can be used, as in Nightreign.
- Executor: during the cursed sword's stance and strike, the sword is in his right hand with the blade up, as in Nightreign. It hung from his left hand,
  blade down ([#18](https://github.com/Math0XK/NightreignPort/issues/18)).
- Every hero has Nightreign's own build (shoulders, arms, legs), and their clothes are cut to their size: those of the Revenant and of the Guardian flickered, floated or sank into the body.
- The heroes' five other outfits give them their size and their voice, which only the first one did.
- Every hero has their own legs in their standing posture, not only their own torso.
- Wall jump: Nightreign's own height and speed, instead of a leap nearly twice too fast.
- Wylder: the claw pulls him to large enemies too, such as the Grafted Scion, instead of only hurting them.
- Necromancy: the risen ally follows the hero and fights, instead of standing still.
- The window and the `.bat` files only run Windows' own programs from Windows' folder: a file of the same name left in the mod's folder is never run.
- Microsoft Defender blocked the download of version 0.3.4 as `Trojan:Script/Wacatac.B!ml`, very probably by mistake. See
  [If your antivirus raises an alert](README.md#if-your-antivirus-raises-an-alert).

## 0.3.4 (pre-release, 2026-12-28, withdrawn)
Withdrawn on 2026-12-29, because Microsoft Defender blocked its download. Everything it brought is in 0.3.5.

## 0.3.3 (pre-release, 2026-12-28)
**Pre-release: played solo; what concerns allies is still to be confirmed in co-op.** Every player needs this version, and the installer must be run again.

### Added
- Every hero stands in their own way, as in Nightreign: its layer of standing postures is played over the ordinary pose, with any weapon.
- Every hero has their size from Nightreign, from the Revenant (0.85) to the Guardian (1.15). They were all as tall as each other.
- Scholar: Nightreign's feint. Dodging during a light thrust with his rapier steps back without being hit, and a light attack then strikes twice.

### Changed
- Climbing: ledges are found from as far as in Nightreign (up to 1.3 m ahead), under a ceiling, under a wall that goes on higher, and when they
  are not perfectly straight.
- Reviving follows Nightreign's own numbers: 40, 90 then 240 points to strike off, each weapon and attack worth what it is there, a refill of 5, 10 then 15 %
  a second after 3.5 seconds, and 15 seconds to be saved instead of 45. An ultimate art no longer revives whatever the fall, except the Guardian's. Three
  minutes on their feet forgive a hero one fall.
- Every character: the ultimate gauge fills as in Nightreign, by blow and no longer by damage: 1000 points, and 9 to 22 per blow depending on the weapon, more with
  heavy attacks. It fills by itself in combat only, by a point a second, and a kill gives nothing. It takes about three times longer than before.
- Executor: each parry with the cursed sword fills the ultimate gauge by 5 %, instead of 2 %.
- Scholar: allies in Analyse's lens no longer slow the dials down, and a dial fills twice as fast while its bearer is attacking, as in Nightreign.
- Undertaker: the ultimate art offered by an ally's lasts 3 seconds, instead of 4.
- The ring around the near-death gauge stays empty during a boss fight, since there is no time limit then.
- Enemies turn away from a downed hero, towards those still standing: they no longer see nor hear them, and forget them within seconds.

### Fixed
- Co-op, Wylder: at his first fall, the other players saw him get half of his health back while still on the ground, without a gauge, and could not
  revive him. His Sixth Sense now only works on his own computer, always before a fall, and nothing heals a hero who is down.
- Revenant: when one of her spirits revives someone, the near-death gauge goes down when its weapon lands, 0.5 to 4.7 seconds into the attack
  depending on the spirit, and no longer always after half a second.
- Falling into a deadly pit that has a floor kills the hero, instead of leaving them stuck there with a frozen camera. A few catacombs, whose maps
  are made differently, are not covered.
- Merchants sell one Grail of the Nightfarers and one of each relic per player. What the hero owns, carried or in the chest, leaves the stalls
  as soon as it is bought.
- Scholar: Communion has Nightreign's own shares. Linked enemies lose 20 % of the damage dealt to the others, and no longer all of it, and half of the stance
  damage. Each linked hero recovers 30 % of the damage, whoever hits, instead of a fixed amount for the one who does.
- The near-death gauge always shows its three parts, the unused ones dark, as in Nightreign.
- Scholar: the symbol of Communion shows on large enemies too.
- Revenant: her claws reach as far as in Nightreign (1.5 m from the hand instead of 0.9 m, to which the thickness of the blow adds 0.4 m).
- Revenant: Sebastian no longer jumps to a downed hero. He stays where he was called, and only revives those within his reach.
- Wylder, Slate Whetstone: a light attack right after Claw Shot is now Nightreign's special attack, on the ground and in the air, and that attack sets the greatsword
  on fire for 20 seconds. The attack never came out, and the claw lit the sword by itself.
- Raider: where there is no room for it (low ceiling, narrow corridor), the Totem Stela breaks as it comes out instead of standing. It still strikes, but lifts
  nobody. An ally a few metres away in a small room could be put on the floor above, through the ceiling.

## 0.3.2 (pre-release, 2026-12-28)
### Fixed
- Revenant: in co-op, Necromancy raises the enemy itself, as it does alone, instead of calling a spectre that struck once and vanished. An enemy she or
  her spirits wounded can rise whoever finishes it, and every player sees it. Tried alone with a stand-in for an ally: **still to be
  confirmed in a real co-op session**. Every player needs this version. The installer must be run again.

## 0.3.1 (pre-release, 2026-12-27)
**Pre-release: played solo; what concerns allies is still to be confirmed in co-op.** The installer must be run again.

### Added
- Guardian: Nightreign's heavy stance. With the shield up, a dodge to any side plants it: slower steps, blows that cost far less stamina, and the
  halberd striking from behind the shield. Lowering the guard ends it.

### Changed
- The time to be revived no longer runs during a boss fight.
- Executor: the beast form empties the ultimate gauge in 15 seconds; ended early, it leaves what remains. The beast can sprint.
- Recluse: the cocktails are stronger. Soulblood Song no longer depends on the weapon held, which made it far too strong with some of them.
- Climbing: the hero follows the ledge without jerks, up to standing on it.

### Fixed
- Raider: the Totem Stela lifts allies, spirits and characters instead of trapping them inside.
- Guardian: the ultimate really takes off, then dives and hits the ground. The halberd stays in his hands, and the protection of the wings follows the gauge.
- Executor: the cursed sword was invisible and harmless until it was unleashed. The beast jumps to its full height. The list of saved games shows
  the hero again instead of a close view of the beast.
- Recluse: before its first use, the skill gauge shows black circles instead of a picture.
- Sprinting makes the sound of footsteps again.
- The camera no longer freezes after a long fall that does not kill.
- A green square under the health bars: 17 status icons were missing.
- After some loadings, every gauge of the mod could show at once and stay on screen.

## 0.3.0 (pre-release, 2026-12-26)
**Pre-release: played solo, still being tested in co-op.** It also holds everything from 0.2.1, 0.2.2 and 0.2.3 below, which were never released.

The installer must be run again: it takes a few minutes more, and 20 GB of free space.

### Added
- The heroes' 50 other Nightreign outfits (Dawn, Darkness, Remembrance and two more for each), sold by ten merchants off the beaten track, with
  Nightreign's names and images.
- The heroes' first outfit has its own icon and image in the inventory.
- `3-report.bat` gathers versions, settings and logs in a ZIP to attach to a bug report, without the co-op password, the user name or the saves.
  `log` is now on by default.
- A short welcome message on the title screen, only the first time the game starts with the mod: it is free and can be configured. In the game's language;
  `welcome_message = no` turns it off.
- `2-play.bat` warns you when Steam updated Elden Ring beyond the version the mod is made for.

### Changed
- `quick_rest` and `nightreign_title_music` are now on by default.
- Wylder: jumping out of the Claw Shot now leaves the ground and carries him forward, as in Nightreign, 5 to 9 metres depending on his speed.
- Reviving an ally: the gauge goes down when the blow lands, not when the move starts. The instant is read in each attack's animation; an arrow
  or a spell counts when it reaches the ally. Drawing a bow no longer counts as a shot.
- A downed ally can be locked onto from 55 metres instead of 15, and arrows revive from that far.

### Fixed
- When the time to be revived ran out, the hero was downed again and again with a full gauge. They now die, once.
- The revive gauge no longer stays in the corner of the screen, nor plays in a loop.
- The Revenant's spirits wore the heads, clothes and weapons of several enemies at once: Helen, Frederick and Sebastian now look as in Nightreign.
- Frederick's head was bent and his hammer came out of his body: he now holds it, and his moves drive the right bones.
- Without Seamless Co-op, a spirit left after ten seconds when no summoning stake was near. The Revenant's family now stays with her anywhere.

## 0.2.3 (test version, not released)
### Added
- `nightreign_boss_scaling` setting (on by default): in co-op, bosses are at least as tough as in Nightreign for your number of players. The health,
  posture and ailment resistance missing from Seamless Co-op's own scaling are added; where Seamless Co-op is harder, nothing changes.
- When a boss is defeated, downed heroes get back up at once and receive the runes like everyone else.
- A downed ally can be locked onto, and only while they are down.
- The controller of a downed hero shakes at each blow that revives them.

### Changed
- Wylder's Claw Shot: it reaches 21 metres, starts slowly and speeds up as in Nightreign, bends towards the enemy, and leaves at sword's length those
  it pulls, who stagger. An enemy that is guarding has its guard broken and stays where it is. Jumping out of it is Nightreign's long leap, and Wylder lands sprinting.
- Ironeye's heavy attack looses three arrows in a fan, with Nightreign's power and stance damage, a shine at full draw, and the backward leap when
  dodge is held.
- Falling into a bottomless pit kills about three seconds into the fall instead of thirteen, when falls are harmless.
- Jumping while sprinting no longer breaks the sprint on landing.
- License: PolyForm Noncommercial 1.0.0 instead of MIT. The mod can be used, changed and shared, but not for a commercial purpose.

### Fixed
- Wylder's Claw Shot: a pulled enemy passes over debris and bumps instead of staying stuck behind them.
- Every player sees the revive gauge above a downed ally.
- Quick rest: the site of grace the host had just discovered no longer stops working when somebody joins.

## 0.2.2 (test version, not released)
### Fixed
- Undertaker: the ultimate art offered by an ally (Confluence) no longer uses her own gauge, neither as an enhanced trance, nor when the key is
  pressed twice, nor when both arts start together.

## 0.2.1 (test version, not released)
### Added
- Heroes have their Nightreign voices.
- Character creation no longer offers body type, age or appearance for a Nightreign class, which has its own.
- Restage shows a phantom of each enemy hit going through its last seconds again while the hits land, as in Nightreign (solo).
- An enemy the Revenant kills may rise and fight for her (solo; a spectre in co-op).
- The Revenant's spirits try to revive her, heal slowly while away and fully at a rest.
- The mod can be played without Seamless Co-op, solo and offline, in a save file of its own (`NightreignPort.sl2`).
- `nightreign_title_music` setting (off by default): Nightreign's music and blue smoke on the title screen.
- `requirements.txt`, a testing checklist, a troubleshooting section and this changelog.

### Changed
- Revive: heavy attacks count double, an ultimate that reaches the downed hero is enough, and the gauge fills up again after 3 seconds
  without help. Arrows, Wylder's hook and the Guardian's whirlwind count too.
- The ultimate gauge fills with the damage you deal.
- Scholar: Analyse has its own view and dials; during Communion each blow on a linked enemy heals.
- Recluse: Soulblood Song costs her health and marks enemies; hitting them gives back health and FP.
- Relics are equipped in the Grail's three slots, straight from the equipment screen. Talisman slots no longer accept them, and the Grail no longer
  has to be used. Relics worn as talismans move to the Grail when that screen opens. Item description rewritten in all 15 languages.
- Everything shown by the installer, the launcher and the log is in English. The installer names the exact command when a Python module is missing.

### Fixed
- Enemies caught in a critical hit now take everyone's blows. The 0.1.1 fix had no effect.
- Sebastian plays his own moves instead of standing still.
- Wall runs reach their full height, and ledges are grabbed more reliably.
- The hero no longer appears in the void after loading or travelling.
- An ally missing for an instant no longer kills a downed hero.
- During the Duchess's Finale, enemies no longer hear her steps and turn to look at her.
- Scholar: Analyse follows Nightreign's rules, read in its files and its code.
  - The parry works: with a full dial, R2 gives a shield; the next hit does nothing and leaves again as a shockwave that breaks stances.
  - Nightreign's lens, its dials (three sizes, three tiers, blue ring for allies) and its key guide are on screen; dials no longer flicker.
  - L2 fires at enemies, R2 at yourself and allies, the skill again closes the view for free. The recharge starts on firing, not on opening.
  - Dials fill and empty at Nightreign's speeds; each kind of enemy already analyzed makes them start 1% higher.
  - Each tier adds to the previous ones, so half a dial reduces the enemy's attack twice.
  - The hero walks, faces the locked target or where the camera looks, and the camera moves closer.
- Scholar: Communion's orb hangs from the head of linked enemies, so it can be seen on large ones too.
- Losing the first fight against the Grafted Scion plays its cutscene normally: the hero is not downed, and the Revenant's spirit leaves.
- Climbing: the hero hangs from the ledge, then pulls themselves up at the animation's pace instead of appearing on top of it.
- Revenant: once a spirit has fallen, its box at the bottom of the screen keeps its own portrait instead of showing all three in turn.

## 0.2.0
### Added
- 40 relics, four per character, and the Sacred Erdtree Grail, which keeps three of them working.
- Staffs and seals carry two spells, with nothing to memorize.
- Critical hits with Ironeye's bow.
- Invulnerability during ultimate arts, outfits that follow the level, optional quick rest.
- A guide to find everything.

### Changed
- Falls are harmless by default, as in Nightreign.

### Fixed
- Resting gives back once-per-rest passives.

## 0.1.1
### Fixed
- Co-op: reviving, the ultimate offered to the Undertaker, Immortal March, the Scholar's support and an ally's Restage now work from one computer to
  another; sprinting allies no longer slide.
- Wylder's hook pulls small enemies and takes him to big ones.
- Climbing is stricter about what a ledge is, and a stuck hero is brought back to safe ground.
- The ultimate gauge is kept when resting and travelling.

## 0.1.0
First version: the ten Nightreign characters as starting classes, with their weapons, movesets, skills, ultimate arts and passive abilities.
