# Validation tests

*[Version française](TESTING.fr.md)* · [Back to the overview](../README.md)

To go through before publishing a version. A version is validated when **every line of parts A to F passes**, and part G with at least two players.
Tick what works; for anything else, note the character, what you did, what you saw, and join the ZIP made by
`scripts/3-report.bat`.

"Checked" means the author's computer already passed the test for 0.2.1, solo and offline. It still has to be confirmed by a player.

## A. Installation (each tester, about 15 minutes)
- [ ] A1. Extract the ZIP in a new folder and follow the README only, without help. Note every unclear step.
- [ ] A2. `NightreignPort.bat` opens its window; "Build the mod" ends on "Ready to play". Change a setting: the game follows it at its next start.
- [ ] A3. Without the window: `python tools/install.py` ends on "Done"; `scripts/2-play.bat` shows only `[OK]` lines, then the game starts.
- [ ] A4. The title screen shows "Elden Ring Nightreign Port v0.4.1 by Math0XK".
- [ ] A5. The main menu does not offer the official online mode, and no Easy Anti-Cheat window appears.
- [ ] A6. Without the `SeamlessCoop` folder, `scripts/2-play.bat` starts the mod solo, and the characters of the ordinary game do not appear.
  *(checked: loading, moving, a skill, separate save)*
- [ ] A7. A game missing from the Steam libraries: "Choose the folder" accepts its folder, refuses another one, and the game starts from there.
- [ ] A8. The search for new versions is off at first. Turned on, it answers; without internet, it says so and the game still starts.
  The Nexus Mods ZIP does not show it. *(checked)*

## B. Each character, solo (5 minutes each)
Do these seven checks for Wylder, Guardian, Ironeye, Duchess, Raider, Revenant, Recluse, Executor, Scholar and Undertaker.
- [ ] B1. Creation: right illustration and description; body, face and voice cannot be changed.
- [ ] B2. In game: outfit, face and starting weapon are right, with no missing or black part.
- [ ] B3. Voice: the hero shouts with their own voice when attacking, hurt and dying.
- [ ] B4. Light, heavy, charged, running and jumping attacks are Nightreign's, and all deal damage.
- [ ] B5. Skill: right animation, visual effect and sound; the gauge empties, then comes back. *(cast checked for all ten)*
- [ ] B6. Ultimate art: same, and no damage taken during the move. *(cast checked for all ten)*
- [ ] B7. Passive ability: works as in the [guide](GUIDE.md).

### Other outfits
- [ ] B8. Each of the ten merchants of the [guide](GUIDE.md#the-outfits) sells five outfits, at the right price, with their name, icon and large image.
- [ ] B9. Each of the 50 outfits: right looks from the front and from behind, cloth that moves, no missing or black part, and the hero keeps their skill.

Particular points:
- [ ] B8. Revenant: Helen, Frederick and Sebastian come, attack, leave; the box of one that fell turns grey and keeps its own portrait; a killed enemy sometimes rises.
- [ ] B8a. Revenant's claws: the trails pass far from the hands, and hit an enemy about two metres away; every attack still deals damage: light, heavy, running, jumping, both hands, claws in the left hand.
- [ ] B8b. Executor, cursed sword drawn: attack, press the skill's keys before the end and release them. The sword goes back to its sheath, without a strike. The left trigger alone still strikes. Same with a skill of each other character: it follows the attack, once.
- [ ] B8c. Executor: draw the cursed sword just before a blow lands. It is parried: hardly any stamina lost, and it counts towards revealing the blade.
- [ ] B8d. Executor, beast form: the skill's keys, at rest, running and during a blow. The final blow comes out each time, once. Same with the ultimate art's keys: the form ends. On the keyboard too.
- [ ] B9. Duchess: Restage shows a phantom of the enemies hit, which go through their last seconds again; during Finale, enemies no longer turn to her.
- [ ] B10. Scholar: in Analyse's view, the hero walks and faces the locked target; the lens and the dials show without flickering, even full; the skill closes the view and costs nothing. L2 weakens the enemies observed and starts the recharge.
- [ ] B10b. Scholar: full dial, R2, then take a hit: no damage, no flinch, a shockwave hurts the enemies around and their stance suffers.
- [ ] B10c. Scholar, rapier: a dodge during a light thrust steps back unhurt, and a light attack then strikes twice. *(checked with one player)*
- [ ] B10d. Scholar: the symbol of Communion shows on a troll as on a soldier; a linked enemy loses a fifth of what the others lose. *(checked with one player)*
- [ ] B11. Recluse: heavy attack casts the second spell, on foot, on horseback, and with the staff held in both hands.
- [ ] B11b. Recluse: before its first use, the skill gauge shows black circles; the cocktails hurt; Soulblood Song is as strong with a staff as with another weapon.
- [ ] B11j. Recluse: the same cocktail hurts clearly more with an upgraded staff, or at a higher level. The blade of magic and lightning touches an enemy two metres away. *(checked)*
- [ ] B11k. Recluse: after Soulblood Song, each blow on a marked enemy gives back FP as well as health. *(checked alone)*
- [ ] B11e. Recluse, a torch in the left hand: after the cocktail of three magic affinities, the enemy gives magic, not fire. A blow of the torch gives fire.
- [ ] B11f. Recluse: kill an enemy in one spell and use the skill while it falls: its affinity is collected.
- [ ] B11g. Wylder: hold the skill's keys. The recharge has not started, and three points surround the enemy in front, up to 21 m. Release one key: nothing. Release both: the claw
  leaves, the points vanish and the recharge starts. Hit while aiming: the skill is still ready.
- [ ] B11c. Wylder, Slate Whetstone: a light attack right after Claw Shot, on the ground and in the air, is a special attack that sets the greatsword on fire; the claw alone does not. *(checked on the ground)*
- [ ] B11h. Wylder, no enemy around: hold the skill's keys on open ground. A thin blade of light points at the place ahead; raise and lower the camera, it moves. Release: the hero flies
  there. Same with a wall, a ledge above, and a cliff edge: red light and no flight if nothing is within reach.
- [ ] B11i. Wylder, Slate Whetstone: take a blow, or guard one, then Claw Shot and a light attack at once: the blade points forwards.
- [ ] B12. Ironeye: arrows never run out; critical hits with the bow, on a large boss too. Aiming (left bumper held), then shooting, sends an arrow.
- [ ] B13. Guardian: the ultimate takes off, dives and hits the ground; the halberd stays in hand; the wings last as long as the gauge. With the shield up, a dodge to the side plants the heavy stance. *(checked)*
- [ ] B13b. Guardian: the blow from behind the shield deals damage with every halberd. With Stone Stake, each hit of the longer whirlwind deals real damage. *(checked)*
- [ ] B14. Executor: the cursed sword is seen and hurts before it is unleashed. The beast lasts 15 s, sprints and jumps high; ended early, the rest of the gauge is kept. The list of saved games shows the hero's face. *(checked)*
- [ ] B13b. Guardian, then Raider: lock an enemy and walk around it, back, left and right, shield up or not: the hero keeps facing it, and stamina only drops on a blocked blow. *(checked)*
- [ ] B14b. Executor, cursed sword drawn: the guard takes Nightreign's pose, standing and walking. Raised again and again, it still parries perfectly. With L2, the blade follows the left hand to its sheath.
- [ ] B14a. Executor: strike without a pause in beast form: it ends after 15 s, once the last blow has landed. No critical hit on a staggered enemy. Used during the cursed sword's stance, the ultimate ends the stance.
- [ ] B14c. Undertaker: a roll through an enemy's grab lights the ultimate art for 4 seconds, whatever the gauge. An ordinary attack dodged does not.
- [ ] B14e. Undertaker: lock an enemy about 10 m away, with another one in between, and use the ultimate art: she stops at the locked one and leaps backwards. Without an enemy, she goes all the way.
- [ ] B14f. Executor: reveal the cursed sword and strike with it: its shine stays around the blade.
- [ ] B14g. Every hero: run and sprint next to an ordinary enemy: the stamina rises slowly. Against a boss already hurt, it goes down.
- [ ] B14h. Every hero: jump against the body of a large enemy, then press jump again: the hero kicks off from it.
- [ ] B14i. Every hero: with the skill recharging, press its keys during an attack: nothing more comes out.
- [ ] B14f. Undertaker: during the trance, she runs fast as soon as the stick is pushed. The 14 seconds of her skill only start once the trance is over. *(checked)*
- [ ] B14d. Scholar: more than 10 of the same grease or meat can be carried (20), more than 40 throwing daggers (60). Another hero keeps the ordinary limits.
- [ ] B15. Each hero stands in their own way, feet included, with one weapon, with both hands and with a shield.
- [ ] B16. Sizes: the Revenant is clearly the smallest, the Guardian the tallest. Feet stay on the ground, weapons in the hands, and blows land where they are seen.

## C. Rules shared by all
- [ ] C1. Sprint with the left stick; it stops with a second click or when stopping. Jumping during a sprint gives the long jump, every time. *(checked)*
- [ ] C2. Climb a low, a middle and a high ledge: the hero hangs, then pulls themselves up without a jump; on a high ledge the legs follow the move to the top. Run up a wall, fall from high ground without damage.
- [ ] C2a. Ledges are caught from about a metre away, under a ceiling, and on uneven rocks. *(checked on one ruined wall)*
- [ ] C2d. Wall jump: quick, about 2 m high. With the stick towards the wall, the hero comes back to it and catches the ledge; with the stick released or to the side, they move away.
- [ ] C2f. Jump, then push the stick another way: the hero drifts that way. Off a high ledge, they fall fast, without going through the ground or a wall.
- [ ] C2g. Landing on the move: from 5 or 6 m the run goes on; from 9 m the hero rolls; sprinting goes on from any height, also after the roll. Recluse, Scholar and Guardian do the ordinary roll. Standing still, only beyond 8 m is the landing heavy.
- [ ] C2b. Sprinting makes the sound of footsteps.
- [ ] C2c. After a very long fall without damage, the camera still turns freely.
- [ ] C2e. Spiritspring, on foot: jump in the stream standing, walking and sprinting. The hero soars, the stick steers, no wall is crossed, and the landing never hurts. Torrent still uses it.
  *(checked on a 47 m rise, standing and running; not with Torrent, nor in co-op)*
- [ ] C3. Bottomless pits still kill, about three seconds into the fall. *(checked)*
- [ ] C3b. A deadly pit that has a floor kills too.
- [ ] C5b. While an enemy holds the hero, neither the skill nor the ultimate art comes out; both work again as soon as the hero is free. *(checked by forcing the state, not with a real grab)*
- [ ] C4. Travel, die and load a save: the hero always stands on the ground. *(checked)*
- [ ] C5. Critical hit on an enemy while a spirit hits it: its health drops and the move ends normally. *(checked on soldiers, not on a boss)*
- [ ] C6. One hour of play without a crash.

## D. Relics
- [ ] D1. The merchants of the four tiers sell ten relics each, at the prices of the guide.
- [ ] D2. On the equipment screen, the Grail's three slots take relics, one by one; the title says "Relic 1" to "Relic 3". Replacing, taking off
  and moving one all work, with the keyboard, the controller and the mouse.
- [ ] D3. The list of a talisman slot shows no relic, and the list of a Grail slot shows nothing else. Everything is still there after a reload.
- [ ] D4. A relic of another character does nothing.
- [ ] D5. A merchant sells the Grail and each relic once: what is bought, carried or in the chest, leaves the stall. Another player can still buy theirs. *(checked with one player)*

## E. Languages
- [ ] E1. In each language you can read: class names, weapons, relics, Grail. Nothing in another language, no cut text.
  *(the 249 added texts exist in all 15 languages; only French was read in game)*
- [ ] E2. The launcher and the settings file are entirely in English; the window is entirely in the chosen language, English or French.

## F. Settings and controller
- [ ] F1. With a controller: skill (action + LT), ultimate (action + RT), and quick items still work.
- [ ] F2. Each line of `nightfarer.ini` set to the opposite value does what it says.
- [ ] F3. `skill_key` and `ultimate_key` accept another key.
- [ ] F4. `nightreign_title_music = yes`: Nightreign's music, as loud as Elden Ring's, and blue smoke around the logo on the title screen. `no`: neither. *(checked)*
- [ ] F5. The welcome message shows the first time the game starts with the mod, in the game's language, and never again. One press closes it. The game's own notices still come after it, one at a time. *(checked in French)*

## G. Co-op (two players at least, three if possible)
- [ ] G1. Everyone sees the others with the right outfit, weapon, moves and voice.
- [ ] G1b. Everyone sees the others at their right size and in their own standing posture.
- [ ] G2. A downed hero is revived by an ally's blows: 4 with a sword on a first fall, 9 on a second, 22 on a third; fewer with heavy attacks or a heavier weapon.
- [ ] G2k. The Guardian's ultimate always revives; Ironeye's is not enough on a third fall. Without help, the hero dies after 15 seconds.
- [ ] G2b. A downed ally can be locked onto; an ally on their feet never can, and the lock ends when they get up.
- [ ] G2c. Everyone sees the gauge above a downed ally, with the same number of steps; the downed player's controller shakes at each blow.
- [ ] G2d. A boss is defeated while a hero is down: they get up, with as many runes as the others.
- [ ] G2e. Quick rest: the host discovers a site of grace, a player joins, and that site still heals the host.
- [ ] G2f. `nightreign_boss_scaling`: with two or three players, a boss's stance takes longer to break than with `no`.
- [ ] G2g. A downed ally can be locked onto from far away with a bow (about 50 m), and arrows revive them from there.
- [ ] G2h. The gauge goes down when the blow lands: try a dagger, a colossal weapon, a bow and each of the Revenant's spirits. *(Helen checked)*
- [ ] G2i. Let the time run out: the hero dies once and is not downed again before coming back to life.
- [ ] G2j. During a boss fight, there is no time limit and the ring around the gauge is empty, for the downed hero and for allies.
- [ ] G2l. The gauge has three parts from the first fall: one filled, two dark. *(checked alone)*
- [ ] G2m. When a hero falls, the enemies around leave them and go for someone still standing. Once back on their feet, the hero is attacked again. *(checked with one of the Revenant's spirits standing)*
- [ ] G2n. Wylder: the first killing blow is dodged, the second downs him, and every player sees his gauge and can revive him. *(checked alone; to be confirmed in co-op)*
- [ ] G2o. A hero put down in the middle of a roll falls every time, and allies see them on the ground with their gauge. *(checked alone; to be confirmed in co-op)*
- [ ] G3. When everyone is down, everyone dies, and the game goes on normally.
- [ ] G3b. New game, Revenant with a spirit out: losing to the first Grafted Scion plays the cutscene, with no revive gauge nor spirit left after it.
- [ ] G4. The Revenant's ultimate revives a downed ally at once.
- [ ] G4b. The Guardian's ultimate, landing within 12 m, revives a downed ally at once, even with a gauge of three parts.
- [ ] G5. An ally's ultimate offers the Undertaker theirs for 4 seconds. Their own gauge is the same before and after, for the ultimate art and for the enhanced trance.
- [ ] G6. Ironeye's mark, hit by several players, breaks once for everybody.
- [ ] G7. The Scholar's Communion heals the allies who hit linked enemies; Analyse helps allies.
- [ ] G8. The Revenant's spirits are seen by the others, at the same place.
- [ ] G8b. Necromancy: an enemy she or her spirit wounded sometimes rises (35%), whoever kills it. The others see it rise too, ghostly; it hurts enemies, and it leaves within a minute everywhere.
- [ ] G8c. The risen enemy attacks and walks smoothly for everybody, also when an ally is closer to it than the Revenant.
- [ ] G9. An ally standing where the Raider's stela rises is lifted with it, and never caught inside. *(checked with a character of the game)*
- [ ] G9b. In a small room, a corridor or under a low ceiling, the Raider's stela breaks as it comes out: it strikes, but nobody is lifted or pushed through the scenery. In the open, next to a single wall or on a slope, it stands as before.
- [ ] G10. An ally's ultimate damages a boss during another player's critical hit.
- [ ] G11. Two hours of play together, boss included, without a crash or a disconnection.
