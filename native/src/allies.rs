//! What this computer sees of the other players, and what it deduces from it.
//!
//! In co-op, an effect that one player's script gives to others never reaches them: only their moves, position and health
//! cross the network. So each computer watches the other heroes by itself: who is standing, who revives whom by hitting, who casts an
//! ultimate art. Nothing is sent, but for a few effects a hero puts on for the others to see (rescue.rs, risen.rs), and everyone reaches the same conclusions with the same version of the mod.
use super::*;
use std::sync::atomic::AtomicUsize;

/// Players of the session, just before the local player in the same array; six slots, the first one is ours.
const SESSION: usize = 0xD628;
#[cfg(feature = "trial")]
pub static FAKE: AtomicUsize = AtomicUsize::new(0);           // a game character standing in for an ally

pub unsafe fn session() -> Vec<*mut u8> {
    let Some(me) = player() else { return vec![] }; let world = *(WORLD.load(Relaxed) as *const *mut u8);
    let set = world.add(PLAYER.load(Relaxed) - SESSION); let room = (set.add(0x10) as *const u32).read_unaligned() as usize;
    let list = *(set.add(0x18) as *const *const *mut u8); if list.is_null() || room > 16 { return vec![] }
    #[allow(unused_mut)]
    let mut all: Vec<*mut u8> = (0..room).map(|k| *list.add(2 * k)).filter(|c| !c.is_null() && *c != me && !phantom::is(*c) && physics(*c).is_some()).collect();
    #[cfg(feature = "trial")]
    { let f = FAKE.load(Relaxed) as *mut u8; if !f.is_null() && crowd().contains(&f) { all.push(f) } }
    all
}

/// Animation pieces played lately: (number without the category, category, start, end), most recent first.
pub unsafe fn moves(c: *mut u8) -> Vec<(i32, i32, f32, f32)> {
    let m = *((*(c.add(0x190) as *const *mut u8)).add(0x18) as *const *mut u8); if m.is_null() { return vec![] }
    let last = (m.add(0xC0) as *const u32).read_unaligned() as usize;
    (1..=6).map(|k| { let e = m.add(0x20 + 16 * ((last + 20 - k) % 10)); let n = (e as *const i32).read_unaligned(); let t = |o| (e.add(o) as *const f32).read_unaligned(); (n % 1_000_000, n / 1_000_000, t(4), t(8)) }).collect()
}
pub unsafe fn place(c: *mut u8) -> Option<[f32; 3]> { Some((physics(c)?.add(0x70) as *const [f32; 3]).read_unaligned()) }
pub fn apart(a: [f32; 3], b: [f32; 3]) -> f32 { ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt() }

/// Is `c`'s move passing its instant `at` right now? Only once per pass: `key` tells the questions apart.
static SEEN: Mutex<Option<HashMap<(usize, i32), Instant>>> = Mutex::new(None);
pub unsafe fn crossing(c: *mut u8, key: i32, at: f32, rest: f32, wanted: impl Fn(i32, i32) -> bool) -> Option<i32> {
    let (n, ..) = moves(c).into_iter().find(|(n, cat, from, to)| *from <= at && *to > at && to - from < 0.5 && wanted(*n, *cat))?;
    let Ok(mut seen) = SEEN.lock() else { return None }; let seen = seen.get_or_insert_with(HashMap::new); let now = Instant::now();
    if seen.get(&(c as usize, key)).is_some_and(|t| t.elapsed().as_secs_f32() < rest) { return None }
    seen.insert((c as usize, key), now); Some(n)
}

/// When each attack lands, read in its animation by tools/hits.py (mod/hits.bin): (number, second it strikes, second it shoots), -1 = never.
pub static HITS: Mutex<Vec<(u32, f32, f32)>> = Mutex::new(vec![]);
pub fn learn(raw: &[u8]) -> usize {
    let word = |b: &[u8]| [b[0], b[1], b[2], b[3]];
    let list: Vec<_> = raw.chunks_exact(12).map(|r| (u32::from_le_bytes(word(r)), f32::from_le_bytes(word(&r[4..])), f32::from_le_bytes(word(&r[8..])))).collect();
    let n = list.len(); if let Ok(mut h) = HITS.lock() { *h = list } n
}
/// The same for a spirit of the Revenant, 0 to 2 in FAMILY's order; an attack that is not listed never lands.
unsafe fn spirit_lands(c: *mut u8, k: usize, key: i32) -> bool {
    let Some((n, cat, from, _)) = moves(c).into_iter().find(|(n, cat, from, to)| {
        if !(to > from && to - from < 0.5 && (3000..4000).contains(n)) { return false }
        let at = HITS.lock().ok().and_then(|all| all.binary_search_by_key(&((k as u32 + 1) * 1_000_000_000 + (cat * 1_000_000 + n) as u32), |h| h.0).ok().map(|i| all[i].1)).unwrap_or(-1.0);
        at >= 0.0 && *from <= at && *to > at
    }) else { return false };
    let Ok(mut seen) = LANDED.lock() else { return false }; let what = (cat * 1_000_000 + n, from);
    seen.get_or_insert_with(HashMap::new).insert((c as usize, key), what) != Some(what)
}
/// The second an attack strikes (or shoots); without the list, or for a move it does not hold, `usual`.
fn instant(cat: i32, n: i32, shoots: bool, usual: f32) -> f32 {
    let Ok(all) = HITS.lock() else { return usual };
    all.binary_search_by_key(&((cat * 1_000_000 + n) as u32), |h| h.0).map_or(usual, |k| if shoots { all[k].2 } else { all[k].1 })
}
/// Is one of `c`'s attacks landing right now, at the instant its animation says? Once per attack.
static LANDED: Mutex<Option<HashMap<(usize, i32), (i32, f32)>>> = Mutex::new(None);
unsafe fn landing(c: *mut u8, key: i32, shoots: bool, usual: f32, wanted: impl Fn(i32, i32) -> bool) -> Option<i32> {
    let (n, _, from, _) = moves(c).into_iter().find(|(n, cat, from, to)| {
        if !(to > from && to - from < 0.5 && wanted(*n, *cat)) { return false }
        let at = instant(*cat, *n, shoots, usual); at >= 0.0 && *from <= at.max(0.001) && *to > at.max(0.001)
    })?;
    // a move that was cut short stays in the list as it was: the same passage never counts twice
    let Ok(mut seen) = LANDED.lock() else { return None };
    (seen.get_or_insert_with(HashMap::new).insert((c as usize, key), (n, from)) != Some((n, from))).then_some(n)
}
/// Arrows and spells on their way to a body: (its key, when they arrive, what they are worth).
static FLIGHTS: Mutex<Vec<(i32, Instant, i32)>> = Mutex::new(vec![]);

const BOWS: [i32; 6] = [44, 45, 46, 50, 51, 272];         // categories of bows and crossbows: they hit from afar
/// What a hit takes off a downed hero's gauge, in Nightreign's points (rescue::TOTAL): so much for the kind of weapon, whatever its strength, times so much
/// for the attack, times 0.9. The first and the last come from Nightreign's tables (EquipParamWeapon, position 192; GameSystemCommonParam, position 796), the
/// attacks from its players' measures (spreadsheet "NR Revive Damage", linked from the wiki's page on the near-death gauge).
unsafe fn worth(c: *mut u8, n: i32) -> i32 { if (541000..541030).contains(&n) { 25 } else { (weight(c, n) * 0.9) as i32 } }       // the Raider's counter, the rest
unsafe fn weight(c: *mut u8, n: i32) -> f32 {
    let arm = spells::held(c, 1); if !(30000..45000).contains(&n) { return 13.0 }                                          // skills
    let kind = arm.and_then(|w| bosses::table(4).and_then(|t| bosses::row(t, w - w % 100))).map_or(3, |r| (r.add(422) as *const u16).read_unaligned());
    let base = if arm.is_some_and(|w| w / 10_000 == 2175) { 20.0 } else { match kind {                         // the Revenant's claws weigh as much as a greatsword
        1 | 35 | 37 | 87 | 88 => 10.0, 50 | 51 | 55 => 12.0, 5 | 7 | 11 | 16 | 19 | 23 | 28 | 29 | 31 | 53 | 69 => 20.0, 41 | 56 => 25.0, _ => 13.0 } };
    let (set, way) = (n / 1000, n % 1000);
    let times = match (set, way / 100) {
        (31 | 33, 2) => 1.27, (31 | 33, _) => 1.07,                    // jumping: heavy, light
        (34 | 35, _) => 1.9,                                          // a weapon in each hand: both strike
        (_, 5) => if way % 10 == 5 { 1.6 } else { 1.25 },             // heavy, charged or not
        (_, 3 | 4) => 0.9, (_, 6) => 1.2, _ => 1.0,                   // after a dodge; running heavy; the rest
    };
    base * times
}
/// Hits the heroes of `from` just landed on the body of `target`: an attack aimed at it, within reach. Ultimate arts have points of their own: the
/// Guardian's where he lands, Ironeye's all along the arrow. `key` tells the bodies apart (a multiple of 100).
pub unsafe fn blows(target: *mut u8, from: &[*mut u8], key: i32) -> i32 {
    let Some(at) = place(target) else { return 0 }; let mut n = 0; let crossing = |c, k: i32, at, rest, wanted: &dyn Fn(i32, i32) -> bool| crossing(c, key + k, at, rest, wanted);
    for &c in from {
        let (Some(p), Some(b)) = (place(c), physics(c)) else { continue }; let (dx, dz) = facing(b);
        let (x, y, z) = (at[0] - p[0], at[1] - p[1], at[2] - p[2]); let flat = x.hypot(z); let front = if flat < 0.05 { 1.0 } else { (x * dx + z * dz) / flat };
        let near = y.abs() < 2.5 && (flat < 1.2 || flat < 3.5 && front > 0.5);
        // an arrow: from as far as a downed ally can be aimed at (rescue::extend), straight at them and with nothing in the way
        let aimed = if flat < 25.0 { y.abs() < 6.0 && front > 0.97 } else { flat < 56.0 && y.abs() < 25.0 && front > 0.995 && !hit([p[0], p[1] + 1.5, p[2]], [x, y - 0.7, z]) };
        let swing = |n: i32, _: i32| (30000..45000).contains(&n) || (510000..526000).contains(&n) || (540000..550000).contains(&n) || (570000..580000).contains(&n);
        if let Some(k) = near.then(|| landing(c, key + 1, false, 0.3, swing)).flatten() { n += worth(c, k) }
        if let Some(k) = aimed.then(|| landing(c, key + 4, true, 0.6, |n, cat| (45000..46000).contains(&n) || (30000..45000).contains(&n) && BOWS.contains(&cat))).flatten() {
            let speed = if (45000..46000).contains(&k) { 30.0 } else { 60.0 };             // m/s, a spell or an arrow
            let points = if (45000..46000).contains(&k) { 17 } else { worth(c, k) };         // a common spell
            if let Ok(mut f) = FLIGHTS.lock() { f.push((key, Instant::now() + std::time::Duration::from_secs_f32(flat / speed), points)) }
        }
        if y.abs() < 6.0 && flat < 25.0 && front > 0.95 && crossing(c, 12, 0.3, 1.0, &|n, _| n == 500005 || n == 505005).is_some() { n += 14 }       // Wylder's claw shot
        if flat < 12.0 && crossing(c, 2, 0.06, 2.0, &|n, _| n == 610012).is_some() { n += 1399 }                                // the Guardian lands: always enough
        if flat < 80.0 && front > 0.97 && crossing(c, 2, 0.06, 2.0, &|n, _| n == 620005).is_some() { n += 90 }                 // Single Shot
        // the Duchess's does not strike, nor does Communion; Immortal March has its own rule (ask, 3)
        if let Some(k) = (flat < 9.0).then(|| landing(c, key + 2, true, 0.6, |n, _| [60, 64, 66, 67, 69].contains(&(n / 10_000)))).flatten() {
            n += match k / 10_000 { 60 => 90, 66 => 40, 67 => 32, _ => 60 }                  // Wylder, Recluse, Executor; the Raider's stela, the Undertaker (estimated)
        }
    }
    if let Ok(mut f) = FLIGHTS.lock() {
        let now = Instant::now(); f.retain(|(k, due, points)| { if *k == key && *due <= now { if (now - *due).as_secs_f32() < 1.0 { n += points } false } else { true } });
    }
    // the Revenant's spirits revive too: her, and her allies
    for c in crowd() {
        if !kin(c) { continue } let (Some(p), Some(k)) = (place(c), FAMILY.iter().position(|f| *f == (c.add(0x60) as *const i32).read_unaligned())) else { continue };
        if apart(p, at) < girth(c).1 + 4.0 && spirit_lands(c, k, key + 1) { n += 14 }
    }
    n
}

pub unsafe fn ask(what: i32, _x: i32) -> i32 {
    let Some(at) = player().and_then(|p| place(p)) else { return 0 };
    let near = |far: f32| session().into_iter().filter(move |c| place(*c).is_some_and(|p| apart(p, at) < far));
    match what {
        0 => near(100.0).filter(|c| vitality(*c).is_some_and(|h| *h > 1)).count() as i32,           // allies standing
        1 => { let n = player().map_or(0, |p| blows(p, &session(), 0)); if n > 0 { pad::pulse(n) } n }      // hits that revive me: the controller shakes
        2 => near(45.0).filter(|c| crossing(*c, 3, 0.1, 3.0, |n, _| (600000..690000).contains(&n) || n == 690000 || n == 695000).is_some()).count() as i32,       // an ally's ultimate art; not the one another Undertaker was offered (690010)
        3 => near(30.0).filter(|c| crossing(*c, 4, 1.4, 3.0, |n, _| (650000..660000).contains(&n)).is_some()).count() as i32,       // Immortal March
        4 => grabs::dodged() as i32,                                                                    // a grab dodged (Confluence)
        5 => player().map_or(0, |p| moves(p)[0].0),                                                     // my move
        6 => player().map_or(0, |p| (moves(p)[0].3 * 1000.0) as i32),                                   // for how long (ms)
        7 => session().len() as i32,
        8 => player().map_or(0, |p| moves(p)[0].1),                                                     // its category: the weapon
        10 => battle() as i32,
        11 => player().is_some_and(|p| rescue::fell(p)) as i32,                                         // am I really on the ground?
        9 => near(30.0).filter(|c| worn(*c, |e| e == _x).is_some() && crossing(*c, _x, if _x == PACT { 1.4 } else { 0.3 }, 3.0, |n, _| if _x == PACT { (650000..660000).contains(&n) } else { n == 581020 }).is_some()).count() as i32,
        #[cfg(feature = "trial")]
        98 => { FAKE.store(player().map_or(0, |p| p as usize), Relaxed); 1 }                             // my own hits, as if they were an ally's
        #[cfg(feature = "trial")]
        99 => { let far = |c: *mut u8| place(c).map_or(1e9, |p| apart(p, at)); let mut all: Vec<_> = crowd().into_iter().filter(|c| Some(*c) != player() && ((c.add(0x60) as *const i32).read_unaligned() - _x).abs() < 64).collect();       // the script's numbers are rounded
                all.sort_by(|a, b| far(*a).total_cmp(&far(*b))); FAKE.store(all.first().map_or(0, |c| *c as usize), Relaxed); all.len() as i32 }
        #[cfg(feature = "trial")]
        96 => { bosses::pretend(_x); 1 }                                                  // pretend to be that many players
        #[cfg(feature = "trial")]
        92 => { let f = FAKE.load(Relaxed) as *mut u8; if crowd().contains(&f) { powers::affect(f, 9_700_000 + _x); 1 } else { 0 } }       // the stand-in wears an effect
        #[cfg(feature = "trial")]
        90 => { risen::SURE.store(_x, Relaxed); 1 }                                                      // Necromancy: at least this chance
        #[cfg(feature = "trial")]
        93 => { WAY.store(_x, Relaxed); 1 }
        #[cfg(feature = "trial")]
        94 => { let Some((q, b)) = crowd().into_iter().filter(|c| foe(*c)).filter_map(|c| place(c)).min_by_key(|p| (apart(*p, at) * 100.0) as i32).zip(body()) else { return 0 };       // turn to the nearest enemy
            let half = (at[0] - q[0]).atan2(at[2] - q[2]) / 2.0; (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]); 1 }
        95 => crowd().into_iter().filter(|c| foe(*c) && bosses::boss(*c)).min_by_key(|c| place(*c).map_or(i32::MAX, |p| (apart(p, at) * 100.0) as i32))      // the nearest boss: health, or the effect of a range it wears
            .map_or(-1, |c| if _x == 0 { vitality(c).map_or(0, |h| *h.add(1)) } else if _x == 1 { vitality(c).map_or(0, |h| *h) } else { worn(c, |e| (_x.._x + 20).contains(&e)).map_or(0, |e| e.1) }),
        #[cfg(feature = "trial")]
        97 => { rescue::LYING.store(_x, Relaxed); 1 }                                                    // the stand-in lies on the ground, or not
        _ => 0,
    }
}

/// Relics an ally may carry, seen through their effect (tools/relics.py): family and allies strengthened; stronger or extra Restages.
const PACT: i32 = 9700623;
const CROWN: i32 = 9700613;
const DEW: i32 = 9700614;
/// Does any player of the session carry this effect?
pub unsafe fn wears(id: i32) -> bool { session().into_iter().chain(player()).any(|c| worn(c, |e| e == id).is_some()) }
/// Remembers where the hero stands (the stela), or tells how many centimeters away from it they are.
static SPOT: Mutex<Option<([f32; 3], [f32; 3])>> = Mutex::new(None);
pub unsafe fn spot(set: bool) -> i32 {
    let (Ok(mut s), Some(at)) = (SPOT.lock(), player().and_then(|p| place(p))) else { return 99999 }; let now = drift();
    if set { *s = Some((at, now)); return 0 }
    s.map_or(99999, |(p, base)| (apart(moved(p, base, now), at) * 100.0).min(99999.0) as i32)
}

/// Each hero's ultimate gauge, in tenths: the script starts over at every rest or travel, the DLL does not.
static GAUGES: [AtomicI32; 11] = [const { AtomicI32::new(-1) }; 11];
pub fn gauge(hero: i32, new: i32) -> i32 { let Some(g) = GAUGES.get(hero as usize) else { return -1 }; if new >= 0 { g.store(new, Relaxed) } g.load(Relaxed) }

/// Horizontal speed, in cm/s, of character `c` (another player's too), averaged over a quarter of a second.
static PACES: Mutex<Option<HashMap<usize, (Instant, [f32; 3], f32)>>> = Mutex::new(None);
pub unsafe fn pace(c: *mut u8) -> i32 {
    let (Ok(mut all), Some(at)) = (PACES.lock(), place(c)) else { return 0 }; let all = all.get_or_insert_with(HashMap::new);
    if all.len() > 64 { all.clear() }
    let e = all.entry(c as usize).or_insert((Instant::now(), at, 0.0)); let dt = e.0.elapsed().as_secs_f32();
    if dt > 1.0 { *e = (Instant::now(), at, 0.0) } else if dt > 0.12 { let v = (at[0] - e.1[0]).hypot(at[2] - e.1[2]) / dt; *e = (Instant::now(), at, if v > 25.0 { e.2 } else { (e.2 + 2.0 * v) / 3.0 }) }
    (e.2 * 100.0) as i32
}

// ---- Wylder's claw shot ----------------------------------------------------------------------------------------------
/// Size of a body: (height, radius); a large character cannot be pulled, Wylder goes to it instead.
pub unsafe fn girth(c: *mut u8) -> (f32, f32) { physics(c).map_or((1.5, 0.4), |b| ((b.add(0x2E0) as *const f32).read_unaligned(), (b.add(0x2E4) as *const f32).read_unaligned())) }
pub unsafe fn team(c: *mut u8) -> u8 { *c.add(0x6C) }
pub unsafe fn foe(c: *mut u8) -> bool { !matches!(team(c), 0 | 1 | 2 | 26 | 47) && !FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) && vitality(c).is_some_and(|h| *h > 0) }
unsafe fn large(c: *mut u8) -> bool { let (tall, wide) = girth(c); tall > 2.65 || wide > 0.75 || team(c) == 7 }
/// An enemy's body right next to the hero who jumps, as high as their feet at least: where it is from them (x, z). In Nightreign it is a wall like any other.
pub unsafe fn body_near() -> Option<(f32, f32)> {
    let me = player()?; let p = place(me)?;
    crowd().into_iter().filter(|c| *c != me && foe(*c)).filter_map(|c| {
        let q = place(c)?; let (tall, wide) = girth(c); let (x, z) = (q[0] - p[0], q[2] - p[2]); let gap = x.hypot(z) - wide;
        (gap < 0.75 && x.hypot(z) > 0.05 && p[1] + 0.3 < q[1] + tall && p[1] + 1.6 > q[1]).then_some((gap, (x, z)))
    }).min_by(|a, b| a.0.total_cmp(&b.0)).map(|n| n.1)
}
/// The enemy in front of `hero`, within reach of the chain: 21 m, like the scenery (skilldata.hook), and as high as one can aim.
const CHAIN: f32 = 21.0;
unsafe fn hooked(hero: *mut u8) -> Option<*mut u8> { sought(hero, false) }
/// `sure`: the blow has landed, someone is there. A large body reaches far from its center, and over the furniture.
unsafe fn sought(hero: *mut u8, sure: bool) -> Option<*mut u8> {
    let (p, b) = (place(hero)?, physics(hero)?); let (dx, dz) = facing(b); let mut best = None;
    for c in crowd() {
        if c == hero || !foe(c) { continue } let Some(q) = place(c) else { continue }; let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z).max(0.01);
        let front = (x * dx + z * dz) / flat; let wide = girth(c).1; if flat - wide > CHAIN || (q[1] - p[1]).abs() > 3.0 + flat * 0.6 || (x * dz - z * dx).abs() > wide + if sure { 3.0 } else { 1.2 } || front < 0.5 { continue }
        if !sure && RAY.load(Relaxed) != 0 && PHYSICS.load(Relaxed) != 0 && hit([p[0], p[1] + 1.2, p[2]], [x * 0.95, q[1] - p[1] + girth(c).0 * 0.6 - 1.2, z * 0.95]) { continue }        // a wall in between
        let rank = flat * (3.0 - 2.0 * front); if best.map_or(true, |(r, _)| rank < r) { best = Some((rank, c)) }
    }
    best.map(|b| b.1)
}
/// Turns the hero towards the enemy that is caught, by `most` degrees at once: the blow that comes with the chain goes straight ahead.
unsafe fn aim(c: *mut u8, most: f32) {
    let (Some(p), Some(q), Some(b)) = (player().and_then(|p| place(p)), place(c), body()) else { return }; let (dx, dz) = facing(b); let (x, z) = (q[0] - p[0], q[2] - p[2]);
    let gap = x.atan2(z) - dx.atan2(dz); let most = most.to_radians(); let gap = gap.sin().atan2(gap.cos()).clamp(-most, most);
    let half = (-dx).atan2(-dz) / 2.0 + gap / 2.0; (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]);
}
/// The Undertaker's charge: 1 once she is within 1.5 m of the enemy it is meant for, where Nightreign stops it and throws her backwards. The locked enemy,
/// whoever stands in between; otherwise the first one straight ahead. Chosen just before she leaves, 0.93 s into the move (0.63 s in the air).
/// `t`: time into the move (ms).
static STAKED: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn stake(t: i32, air: bool) -> i32 {
    let Some(me) = player() else { return 0 }; let (Some(p), Some(b)) = (place(me), physics(me)) else { return 0 }; let leaves = if air { 630 } else { 930 };
    if t < leaves {
        let locked = crowd().into_iter().find(|c| *c.add(0xC9) != 0 && foe(*c) && place(*c).is_some_and(|q| apart(p, q) < 45.0));
        STAKED.store(locked.or_else(|| hooked(me)).map_or(0, |c| c as usize), Relaxed); return 0
    }
    if t > leaves + 800 { return 0 } let c = STAKED.load(Relaxed) as *mut u8;
    if c.is_null() || !crowd().contains(&c) { return 0 } let Some(q) = place(c) else { return 0 };
    let (dx, dz) = facing(b); let (x, z) = (q[0] - p[0], q[2] - p[2]); let wide = girth(c).1;
    // beside or behind her already: one frame of the charge is up to 1.5 m
    (x.hypot(z) - wide < 1.5 || x * dx + z * dz < 0.0 && x.hypot(z) - wide < 4.0) as i32
}
#[cfg(feature = "trial")]
pub static WAY: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(1);
/// Tilt of the blow, from the hand to the middle of the enemy.
unsafe fn slope(c: *mut u8) {
    let (Some(p), Some(q)) = (player().and_then(|p| place(p)), place(c)) else { return };
    let angle = (q[1] + girth(c).0 * 0.55 - p[1] - 1.2).atan2((q[0] - p[0]).hypot(q[2] - p[2])).to_degrees().round() as i32;
    #[cfg(feature = "trial")] let angle = angle * WAY.load(Relaxed);
    bosses::tilt(if angle.abs() < 4 { 0 } else { angle });
}
/// Kind of catch, as in Nightreign: 21 the enemy is pulled, 20 it is too heavy and the hero goes to it, 0 nobody.
static PREY: AtomicUsize = AtomicUsize::new(0);
/// Enemy the chain has touched, and when: Nightreign asks its engine nothing else.
static TOUCHED: Mutex<Option<(usize, Instant)>> = Mutex::new(None);
unsafe fn touched(t: i32) -> Option<*mut u8> {
    let (c, at) = (*TOUCHED.lock().ok()?)?; let c = c as *mut u8; (at.elapsed().as_millis() < t.min(700) as u128 && crowd().contains(&c) && foe(c)).then_some(c)
}
/// `t`: time since the throw (ms). The chain leaves the hand at 0.17 s and covers its 21 m in 0.3 s: a close enemy is caught at once.
/// `sure`: the script has seen the blow land.
pub unsafe fn hook(t: i32, sure: bool) -> i32 {
    let near = |c: &*mut u8| player().and_then(|p| Some((place(p)?, place(*c)?))).is_some_and(|(p, q)| (q[0] - p[0]).hypot(q[2] - p[2]) - girth(*c).1 <= (t - 170) as f32 / 300.0 * CHAIN + 0.5);
    let Some(c) = touched(t).or_else(|| player().and_then(|p| sought(p, sure)).filter(|c| sure || near(c))) else { PREY.store(0, Relaxed); return gripped(t) };
    PREY.store(c as usize, Relaxed); if large(c) { 20 } else { aim(c, 20.0); slope(c); 21 }
}

/// Where the chain grips when it meets no enemy, as Nightreign's own code looks for it: a ray of 20 m from the chest, the way the hero faces, tilted
/// towards what the camera looks at (40 degrees down, 50 up). If it meets nothing, 5 m downwards, every 2 m, from its end back to the hero: on open ground the claw
/// bites far ahead. `wall`: met by the first ray. The second value is false if there is nothing to grip.
#[derive(Clone, Copy)]
struct Grip { at: [f32; 3], wall: bool }
const REACH: f32 = 20.0;
const VIEW: f32 = 60.0;
const DOWN: f32 = 5.0;
const STEP: f32 = 2.0;
const CHEST: f32 = 1.2;
/// How far along `way` the scenery is, from 0 to 1.
unsafe fn first(from: [f32; 3], way: [f32; 3]) -> Option<f32> {
    if !hit(from, way) { return None } let (mut a, mut b) = (0.0f32, 1.0f32);
    for _ in 0..9 { let m = (a + b) / 2.0; if hit(from, way.map(|w| w * m)) { b = m } else { a = m } } Some(b)
}
unsafe fn grip(hero: *mut u8) -> Option<(Grip, bool)> {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return None }
    let (p, b) = (place(hero)?, physics(hero)?); let (dx, dz) = facing(b); let from = [p[0], p[1] + CHEST, p[2]];
    let tilt = hud::gaze().map_or(0.0, |(eye, look)| {                 // what stands between the camera and the hero does not count
        let gap = (0..3).map(|k| (from[k] - eye[k]) * look[k]).sum::<f32>().max(0.0); let start = [0, 1, 2].map(|k| eye[k] + look[k] * gap); let far = look.map(|v| v * VIEW);
        let part = first(start, far).unwrap_or(1.0); let to = [0, 1, 2].map(|k| start[k] + far[k] * part - from[k]); to[1].atan2(to[0].hypot(to[2]))
    }).clamp(-40f32.to_radians(), 50f32.to_radians());
    let way = [dx * tilt.cos(), tilt.sin(), dz * tilt.cos()]; let along = |m: f32| [0, 1, 2].map(|k| from[k] + way[k] * m);
    if let Some(part) = first(from, way.map(|w| w * REACH)) { return Some((Grip { at: along(REACH * part), wall: true }, true)) }
    let mut m = REACH;
    while m > 0.0 { let q = along(m); if let Some(part) = first(q, [0.0, -DOWN, 0.0]) { return Some((Grip { at: [q[0], q[1] - DOWN * part, q[2]], wall: false }, true)) } m -= STEP }
    Some((Grip { at: along(REACH), wall: false }, false))
}
/// The grip of the throw in progress: where, the drift of the coordinates back then, when it was chosen.
static GRIP: Mutex<Option<(Grip, [f32; 3], Instant)>> = Mutex::new(None);
/// 1 once the chain has reached the scenery. The place is chosen as it leaves the hand; an enemy within reach comes first.
unsafe fn gripped(t: i32) -> i32 {
    let (Some(me), Ok(mut g)) = (player(), GRIP.lock()) else { return 0 }; let now = drift();
    if g.is_none_or(|g| g.2.elapsed().as_millis() > t.max(0) as u128) {
        *g = grip(me).filter(|g| g.1).map(|(g, _)| (g, now, Instant::now()));
    }
    let (Some((g, base, _)), Some(p)) = (*g, place(me)) else { return 0 }; if hooked(me).is_some() { return 0 }
    let at = moved(g.at, base, now); let far = (at[0] - p[0]).hypot(at[2] - p[2]).hypot(at[1] - p[1] - CHEST); (far <= (t - 170) as f32 / 300.0 * CHAIN + 0.5) as i32
}
/// The hero follows the chain to the place it grips: the move carries them straight ahead, this bends it up or down and stops it there.
/// `t`: time into the move (ms), `dt`: 0 while paused. Returns 1 once arrived.
pub unsafe fn pull(t: i32, dt: f32) -> i32 {
    let Some((g, base, _)) = GRIP.lock().ok().and_then(|g| *g) else { return 0 }; let (Some(p), Some(b)) = (player().and_then(|p| place(p)), body()) else { return 0 };
    if !(150..=1100).contains(&t) || dt <= 0.0 { return 0 }
    let at = moved(g.at, base, drift()); let (x, z) = (at[0] - p[0], at[2] - p[2]); let flat = x.hypot(z); let near = if g.wall { 0.7 } else { 0.3 };
    let left = flat - near; let (dx, dz) = facing(b); if left < 0.15 || x * dx + z * dz < 0.0 { return 1 }
    // in front of a wall, the ground at its foot if the chain bit that low; otherwise as high as the chest was aimed
    let (sx, sz) = (p[0] + x / flat * left, p[2] + z / flat * left);
    let foot = if g.wall { first([sx, at[1] + 0.6, sz], [0.0, -0.6 - CHEST - 0.3, 0.0]).map_or(at[1] - CHEST, |k| at[1] + 0.6 - k * (0.9 + CHEST)) } else { at[1] };
    let stop = [sx, foot, sz]; if !floor(stop, 25.0) { return 0 }                                           // over a chasm: the move alone, as the game allows it
    let now = t as f32 / 1000.0; let own = rush(now) - rush(now - dt); let far = left / (17.0 - rush(now)).max(1.0);
    let step = (own * far.clamp(1.0, 1.6)).min(left);
    let to = [p[0] + x / flat * step - dx * own, p[1] + (stop[1] - p[1]) * step / left, p[2] + z / flat * step - dz * own];
    let over = [0.0, 0.5, 1.0, 1.5].into_iter().find(|up| passes([p[0], p[1] + up, p[2]], [stop[0], stop[1] + up, stop[2]], 0.3));
    if let Some(up) = over { (b.add(0x70) as *mut [f32; 3]).write_unaligned([to[0], to[1] + f32::min(up, 6.0 * dt), to[2]]); risk() } 0
}

/// While the claw shot is aimed: the enemy the chain would reach from here, 1 if there is one. The display surrounds it (hud.rs).
static SIGHT: AtomicUsize = AtomicUsize::new(0);
/// 2: no enemy, but something to grip; 3: nothing within reach. The place is then that of the other reticle.
static LANDING: Mutex<Option<[f32; 3]>> = Mutex::new(None);
pub unsafe fn aiming() -> i32 {
    let Some(me) = player() else { return 0 }; let c = hooked(me); SIGHT.store(c.map_or(0, |c| c as usize), Relaxed); let g = if c.is_none() { grip(me) } else { None };
    if let Ok(mut s) = LANDING.lock() { *s = g.map(|g| g.0.at) } if c.is_some() { 1 } else { g.map_or(0, |g| if g.1 { 2 } else { 3 }) }
}
pub fn spotted() -> Option<[f32; 3]> { LANDING.lock().ok().and_then(|s| *s) }
pub unsafe fn sighted() -> Option<*mut u8> { let c = SIGHT.load(Relaxed) as *mut u8; (!c.is_null() && crowd().contains(&c) && foe(c)).then_some(c) }

/// Can a body go from `a` to `b`? Rays at thigh and head height, in the center and on both sides; the game steps over the rest.
unsafe fn passes(a: [f32; 3], b: [f32; 3], wide: f32) -> bool {
    let (x, y, z) = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); let flat = x.hypot(z); if flat < 0.001 { return true }
    let (ux, uz) = (x / flat, z / flat); let far = flat + wide;
    [0.7, 1.45].iter().all(|h| [-0.7, 0.0, 0.7].iter().all(|s| !hit([a[0] - uz * s * wide, a[1] + h, a[2] + ux * s * wide], [ux * far, y, uz * far])))
}
unsafe fn floor(p: [f32; 3], down: f32) -> bool { hit([p[0], p[1] + 0.6, p[2]], [0.0, -0.6 - down, 0.0]) }

/// Enemy with its guard up, towards `at`. The game notes it on every computer, from the move being played.
unsafe fn guards(c: *mut u8, at: [f32; 3]) -> bool {
    let flags = *((*(c.add(0x190) as *const *mut u8)).add(8) as *const *mut u8); if flags.is_null() || *flags.add(0x40) & 0x40 == 0 { return false }
    let (Some(q), Some(b)) = (place(c), physics(c)) else { return false }; let (dx, dz) = facing(b); (at[0] - q[0]) * dx + (at[2] - q[2]) * dz > 0.0
}
/// Throws in progress (hero, enemy, it had its guard up): as in Nightreign, the claw breaks a guard and leaves the enemy where it stands.
static THROWS: Mutex<Vec<(usize, usize, bool)>> = Mutex::new(vec![]);
/// During the pulling move, every computer brings the enemy closer to Wylder, wherever they play: the one controlling the enemy decides.
unsafe fn haul(dt: f32) {
    let Some(me) = player() else { return };
    for hero in session().into_iter().chain([me]) {
        if !moves(hero).iter().any(|(n, _, _, t)| (*n == 500005 || *n == 505005) && *t < 0.8) { if let Ok(mut l) = THROWS.lock() { l.retain(|t| t.0 != hero as usize) } continue }
        let prey = PREY.load(Relaxed) as *mut u8; let prey = (hero == me && !prey.is_null() && crowd().contains(&prey) && foe(prey)).then_some(prey);
        let Some(c) = prey.or_else(|| hooked(hero)) else { continue }; if large(c) { continue }
        if hero == me && moves(hero).iter().any(|(n, _, _, t)| (*n == 500005 || *n == 505005) && *t < 0.2) { aim(c, 20.0) }
        let Ok(mut l) = THROWS.lock() else { continue }; let key = (hero as usize, c as usize);
        if !l.iter().any(|t| (t.0, t.1) == key) { l.push((key.0, key.1, place(hero).is_some_and(|p| guards(c, p)))) }
        let Some(throw) = l.iter_mut().find(|t| (t.0, t.1) == key) else { continue };
        let early = moves(hero).iter().any(|(n, _, _, t)| (*n == 500005 || *n == 505005) && *t < 0.08);       // the chain tightens: the blow lands first
        throw.2 |= early && place(hero).is_some_and(|p| guards(c, p)) || moves(c).iter().take(3).any(|(n, _, _, t)| (matches!(*n % 1_000_000, 8200..=8229 | 8410)) && *t < 0.5);
        if throw.2 || early { continue } drop(l);
        let (Some(p), Some(q), Some(b)) = (place(hero), place(c), physics(c)) else { continue };
        let (x, z) = (p[0] - q[0], p[2] - q[2]); let flat = x.hypot(z); let (_, wide) = girth(c); let left = flat - (wide + 1.3).max(2.2); if left < 0.02 { continue }          // Nightreign stops it 2.5 m away, at sword's length
        let step = (left * (1.0 - (-9.0 * dt).exp())).min(45.0 * dt); let to = [q[0] + x / flat * step, q[1] + ((p[1] - q[1]) * step / flat).max(0.0), q[2] + z / flat * step];
        // debris or a bump in the way: the chain lifts the enemy over it
        let Some(to) = [0.0, 0.3, 0.7, 1.1].iter().map(|up| [to[0], to[1] + up, to[2]]).find(|to| passes([q[0], to[1].max(q[1]), q[2]], *to, wide.min(0.4))) else { continue };
        if floor(p, 1.0) || floor(to, 3.6) { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to) }
    }
}
/// Way covered by the move at each quarter of a second (m): Nightreign's own rush, slow to start, then faster and faster.
const RUSH: [f32; 7] = [0.0, 0.55, 3.86, 9.6, 14.25, 16.33, 17.29];
fn rush(t: f32) -> f32 { let k = (t * 4.0).clamp(0.0, 5.999); let i = k as usize; RUSH[i] + (RUSH[i + 1] - RUSH[i]) * (k - i as f32) }
/// The hero rushes to the enemy that is too heavy, if there is ground, then stays in contact: the momentum would carry them through. The move itself
/// carries the body straight ahead; what is added here only bends it towards the enemy, over the furniture and the debris. Where nothing passes, the
/// move goes on by itself, and the game stops it against the wall.
/// `t`: time into the move (ms), `dt`: 0 while paused. Returns 1 once arrived.
pub unsafe fn fly(t: i32, dt: f32) -> i32 {
    let c = PREY.load(Relaxed) as *mut u8; if c.is_null() || !crowd().contains(&c) || t < 150 && dt > 0.0 { return 0 }
    let (Some(p), Some(q), Some(b)) = (player().and_then(|p| place(p)), place(c), body()) else { return 0 }; let (_, wide) = girth(c);
    let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z); let near = wide + 1.0; let left = flat - near;
    if left < 0.1 && flat > 0.1 { (b.add(0x70) as *mut [f32; 3]).write_unaligned([q[0] - x / flat * near, p[1], q[2] - z / flat * near]); return 1 }
    if t > 1100 || dt <= 0.0 { return 0 }
    let stop = [p[0] + x / flat * left, q[1], p[2] + z / flat * left]; if !floor(stop, 4.0) { PREY.store(0, Relaxed); return 1 }
    let now = t as f32 / 1000.0; let own = rush(now) - rush(now - dt); let far = (flat - near) / (17.0 - rush(now)).max(1.0);     // farther than the move carries: a little faster
    let step = (own * far.clamp(1.0, 1.6)).min(left); let (dx, dz) = facing(b);
    let to = [p[0] + x / flat * step - dx * own, p[1] + (q[1] - p[1]) * step / left.max(step).max(0.1), p[2] + z / flat * step - dz * own];
    let over = [0.0, 0.5, 1.0, 1.5].into_iter().find(|up| passes([p[0], p[1] + up, p[2]], [stop[0], stop[1] + up, stop[2]], 0.3));
    if let Some(up) = over { (b.add(0x70) as *mut [f32; 3]).write_unaligned([to[0], to[1] + f32::min(up, 6.0 * dt), to[2]]); risk() } 0
}

/// Out of the claw shot, the hero leaps ahead. In Nightreign the leap's own move only rises: the way forward is the momentum of the rush, of which its engine
/// keeps 80% (event 784, found in no other move). Elden Ring's drops it, so the leap would go straight up: the DLL carries the hero instead.
/// Only what the game does not cover by itself is added, and nothing against a wall or an enemy: past the edge, the momentum goes on.
struct Leap { base: [f32; 3], last: [f32; 3], speed: f32, rushed: Option<Instant>, since: Option<(Instant, f32)> }
static LEAP: Mutex<Option<Leap>> = Mutex::new(None);
const KEPT: f32 = 0.8;
const LEAPS: (f32, f32) = (10.0, 17.0);                          // slowest and fastest start (m/s): a leap goes further than a sprinting jump
const DRAG: f32 = 0.5;
unsafe fn vault(dt: f32) {
    let (Ok(mut own), Some(me)) = (LEAP.lock(), player()) else { return }; let (Some(at), Some(b)) = (place(me), physics(me)) else { return };
    let list: Vec<i32> = moves(me).iter().take(2).map(|m| m.0).collect(); let now = drift();
    let l = own.get_or_insert(Leap { base: now, last: at, speed: 0.0, rushed: None, since: None });
    let was = moved(l.last, l.base, now); l.base = now; l.last = at; if dt <= 0.0 { return }
    let (x, z) = (at[0] - was[0], at[2] - was[2]); let v = x.hypot(z) / dt;
    if matches!(list.first(), Some(500010 | 505010)) { l.speed = if v < 40.0 { v.max(l.speed - 20.0 * dt) } else { l.speed }; l.rushed = Some(Instant::now()); l.since = None; return }
    let leaps = list.iter().any(|n| (202060..=202062).contains(n));
    if l.since.is_none() && leaps && l.rushed.is_some_and(|t| t.elapsed().as_secs_f32() < 0.5) { l.since = Some((Instant::now(), (KEPT * l.speed).clamp(LEAPS.0, LEAPS.1))) }
    if l.rushed.is_some_and(|t| t.elapsed().as_secs_f32() >= 0.5) { l.rushed = None; l.speed = 0.0 }
    let Some((since, start)) = l.since else { return }; let t = since.elapsed().as_secs_f32();
    // in the air: the leap, the fall that follows, an attack on the way. Landing, climbing, dodging or another throw ends it
    let aloft = leaps || list.iter().any(|n| matches!(*n, 202000..=202099 | 31000..=31999));
    if !aloft || t > 2.5 || t > 0.35 && floor(at, 0.15) || vitality(me).is_some_and(|h| *h <= 0) { l.since = None; l.rushed = None; l.speed = 0.0; return }
    let (dx, dz) = facing(b); let step = start * (-DRAG * t).exp() * dt - (x * dx + z * dz).max(0.0); if step < 0.005 { return }
    let to = [at[0] + dx * step, at[1], at[2] + dz * step];
    let free = passes(at, to, 0.35) && !hit([at[0], at[1] + 0.15, at[2]], [dx * (step + 0.35), 0.0, dz * (step + 0.35)]);
    let met = crowd().into_iter().any(|c| c != me && foe(c) && place(c).is_some_and(|q| { let (tall, wide) = girth(c); (q[0] - to[0]).hypot(q[2] - to[2]) < wide + 0.5 && to[1] < q[1] + tall && to[1] + 1.7 > q[1] }));
    if free && !met { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to); l.last = to; risk() }
}

/// Carried up by a spiritspring, the hero steers. Nightreign's engine pushes the body where the stick points (FallControlParam: row 201 going up, 202
/// afterwards) and lets the momentum go on; Elden Ring's only moves it as the animation says, which here is straight up. Same rule as `vault`: only what the
/// game does not cover by itself is added, and nothing against a wall. `push`: how far the stick is, `angle`: where it points, in degrees from the gaze.
struct Glide { base: [f32; 3], last: [f32; 3], speed: [f32; 2], seen: Instant }
static GLIDE: Mutex<Option<Glide>> = Mutex::new(None);
const STREAM: [(f32, f32); 2] = [(20.0, 15.0), (10.0, 8.0)];     // acceleration (m/s2), highest speed (m/s)
pub unsafe fn glide(push: f32, angle: f32) {
    let (Ok(mut own), Some(me)) = (GLIDE.lock(), player()) else { return }; let (Some(at), Some(b)) = (place(me), physics(me)) else { return }; let now = drift();
    let list: Vec<i32> = moves(me).iter().take(2).map(|m| m.0).collect(); let rising = matches!(list.first(), Some(202070..=202079));
    if own.as_ref().is_none_or(|g| g.seen.elapsed().as_secs_f32() > 0.3) { *own = Some(Glide { base: now, last: at, speed: [0.0; 2], seen: Instant::now() }); return }
    let Some(g) = own.as_mut() else { return }; let dt = g.seen.elapsed().as_secs_f32(); g.seen = Instant::now();
    let was = moved(g.last, g.base, now); g.base = now; g.last = at; if dt <= 0.0 || rising && moves(me).first().is_some_and(|m| m.3 < 0.63) { return }          // feet still on the ground
    let (gain, top) = STREAM[!rising as usize]; let (fx, fz) = facing(b); let (s, c) = angle.to_radians().sin_cos();
    if push > 0.1 { let step = gain * push.min(1.0) * dt; g.speed[0] += (fx * c + fz * s) * step; g.speed[1] += (fz * c - fx * s) * step }
    let v = g.speed[0].hypot(g.speed[1]); if v < 0.05 { return } if v > top { let k = (v - 2.0 * gain * dt).max(top) / v; g.speed = g.speed.map(|x| x * k) }
    let v = g.speed[0].hypot(g.speed[1]); let (dx, dz) = (g.speed[0] / v, g.speed[1] / v);
    let step = v * dt - ((at[0] - was[0]) * dx + (at[2] - was[2]) * dz).max(0.0); if step < 0.002 { return }
    let to = [at[0] + dx * step, at[1], at[2] + dz * step];
    if passes(at, to, 0.35) && !hit([at[0], at[1] + 0.15, at[2]], [dx * (step + 0.35), 0.0, dz * (step + 0.35)]) { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to); g.last = to; risk() }
    else { g.speed = [0.0; 2] }
}

/// In mid-air, after a jump or off an edge. Nightreign's engine pulls the body down harder, 16.5 m/s2 on top of the ordinary 9.8, and lets the stick push it,
/// by 10 m/s2, up to 2 m/s in its direction (FallControlParam, row 100). Elden Ring's leaves it to the animation, then to gravity alone: a slower fall, and no
/// control. Only what the game does not cover by itself is added: the way it moves the body is measured from one frame to the next (`own`, `sink`).
/// The take-off itself is the same in both games, and already falls that fast.
struct Air { base: [f32; 3], last: [f32; 3], own: [f32; 2], sink: f32, push: [f32; 2], fall: f32, new: bool, seen: Instant }
static AIR: Mutex<Option<Air>> = Mutex::new(None);
const PULL: f32 = 9.8 + 16.5;
const FASTEST: f32 = 40.0;
const STICK: (f32, f32) = (10.0, 2.0);
pub unsafe fn air(push: f32, angle: f32) {
    let (Ok(mut own), Some(me)) = (AIR.lock(), player()) else { return }; let (Some(at), Some(b)) = (place(me), physics(me)) else { return }; let now = drift();
    let Some(&(n, _, _, t)) = moves(me).first() else { return }; let falls = matches!(n, 4000 | 4050 | 202040);
    let aloft = falls || matches!(n, 202000..=202039 | 202050) && t > 0.2 || matches!(n, 202410..=202439) && t > 0.07;
    // the leap out of the claw shot has its own rule (vault)
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 || !aloft || LEAP.lock().is_ok_and(|l| l.as_ref().is_some_and(|l| l.since.is_some())) { *own = None; return }
    if own.as_ref().is_none_or(|a| a.seen.elapsed().as_secs_f32() > 0.15) {
        *own = Some(Air { base: now, last: at, own: [0.0; 2], sink: 0.0, push: [0.0; 2], fall: 0.0, new: true, seen: Instant::now() }); return
    }
    let Some(a) = own.as_mut() else { return }; let dt = a.seen.elapsed().as_secs_f32(); if dt < 0.002 { return } a.seen = Instant::now();
    let was = moved(a.last, a.base, now); a.base = now; a.last = at; let part = if a.new { 1.0 } else { 0.4 }; a.new = false;
    a.own[0] += ((at[0] - was[0]) / dt - a.own[0]) * part; a.own[1] += ((at[2] - was[2]) / dt - a.own[1]) * part; a.sink += ((was[1] - at[1]) / dt - a.sink) * part;
    a.push = steer(a.own, a.push, push, angle, facing(b), dt); let [dx, dz] = a.push;
    a.fall = if !falls || a.sink < 0.3 { 0.0 } else if a.fall == 0.0 { a.sink } else { (a.fall + PULL * dt).min(FASTEST) };
    let mut down = if a.fall > 0.0 { (a.fall - a.sink).max(0.0) * dt } else { 0.0 }; let (sx, sz) = (dx * dt, dz * dt); let step = sx.hypot(sz); let mut to = at;
    if step > 0.001 {
        let (ux, uz) = (sx / step, sz / step); let next = [at[0] + sx, at[1], at[2] + sz];
        if passes(at, next, 0.35) && !hit([at[0], at[1] + 0.15, at[2]], [ux * (step + 0.35), 0.0, uz * (step + 0.35)]) { to = next } else { a.push = [0.0; 2] }
    }
    // the last stretch belongs to the game: it is the one that lands
    if down > 0.0 && [(0.0, 0.0), (0.25, 0.0), (-0.25, 0.0), (0.0, 0.25), (0.0, -0.25)].iter().any(|(x, z)| hit([to[0] + x, to[1] + 0.5, to[2] + z], [0.0, -0.7 - down, 0.0])) { down = 0.0 }
    to[1] -= down; if to != at { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to); a.last = to }
}
/// Speed the stick adds to the body's `own`, given what it had already added.
fn steer(own: [f32; 2], had: [f32; 2], push: f32, angle: f32, (fx, fz): (f32, f32), dt: f32) -> [f32; 2] {
    let mut p = had;
    if push > 0.1 {
        let (s, c) = angle.to_radians().sin_cos(); let way = [fx * c + fz * s, fz * c - fx * s];
        let along = (own[0] + p[0]) * way[0] + (own[1] + p[1]) * way[1]; let gain = (STICK.0 * push.min(1.0) * dt).min((STICK.1 - along).max(0.0));
        p = [p[0] + way[0] * gain, p[1] + way[1] * gain];
    }
    // the body's own speed changes under it: together, never more than the stick can give
    let long = p[0].hypot(p[1]); if long < 0.001 { return [0.0; 2] }
    let most = (STICK.1 - (own[0] * p[0] + own[1] * p[1]) / long).max(0.0); if long > most { p.map(|x| x * most / long) } else { p }
}

// ---- the Revenant's family ------------------------------------------------------------------------------------------
unsafe fn kin(c: *mut u8) -> bool { FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) && vitality(c).is_some_and(|h| *h > 0) }
/// Puts spirit `s` next to `goal`, facing it, on the side `from` comes from.
unsafe fn beside(s: *mut u8, goal: *mut u8, from: [f32; 3]) -> bool {
    let (Some(q), Some(b)) = (place(goal), physics(s)) else { return false }; if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return false }
    let (x, z) = (from[0] - q[0], from[2] - q[2]); let flat = x.hypot(z); let (x, z) = if flat < 0.1 { (1.0, 0.0) } else { (x / flat, z / flat) }; let far = girth(goal).1 + girth(s).1 + 0.7;
    for turn in [0.0f32, 40.0, -40.0, 80.0, -80.0, 125.0, -125.0, 180.0] {
        let (sin, cos) = turn.to_radians().sin_cos(); let way = [x * cos - z * sin, 0.0, z * cos + x * sin];
        if hit([q[0], q[1] + 0.9, q[2]], way.map(|v| v * (far + 0.4))) { continue }                  // a wall
        let Some(down) = reach([q[0] + way[0] * far, q[1] + 1.2, q[2] + way[2] * far], [0.0, -1.0, 0.0], 0.05, 3.5) else { continue };
        let half = way[0].atan2(way[2]) / 2.0;                                                    // it looks towards -way
        (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]);
        (b.add(0x70) as *mut [f32; 3]).write_unaligned([q[0] + way[0] * far, q[1] + 1.25 - down, q[2] + way[2] * far]); return true
    }
    false
}
unsafe fn fallen(at: [f32; 3], far: f32) -> Option<*mut u8> { session().into_iter().find(|c| rescue::down(*c) && place(*c).is_some_and(|p| apart(p, at) < far)) }
/// The arriving spirit appears next to the locked target: an enemy, otherwise a downed ally. Returns 1 if it goes there.
pub unsafe fn join() -> i32 {
    let (Some(s), Some(at)) = (ghost(), player().and_then(|p| place(p))) else { return 0 };
    let goal = crowd().into_iter().find(|c| *c.add(0xC9) != 0 && foe(*c) && place(*c).is_some_and(|p| apart(p, at) < 40.0)).or_else(|| fallen(at, 30.0));
    goal.is_some_and(|g| beside(s, g, at)) as i32
}
/// The spirit helping a downed hero: the Revenant (`down`), otherwise an ally near her. Returns 1 when joining them, 2 when close enough to revive;
/// `blow`: it then turns to them and strikes (see family.py). Sebastian never leaves the place he was called to, as in Nightreign: he only helps those he can reach.
const STRIKE: i32 = 9_700_680;
pub unsafe fn duty(down: bool, blow: bool) -> i32 {
    let Some(s) = ghost().filter(|c| kin(*c)) else { return 0 }; let Some(at) = place(s) else { return 0 };
    let Some(goal) = (if down { player() } else { fallen(at, 25.0) }) else { return 0 }; let Some(p) = place(goal) else { return 0 };
    if apart(p, at) > girth(s).1 + 3.5 { return ((s.add(0x60) as *const i32).read_unaligned() != FAMILY[2] && beside(s, goal, at)) as i32 }
    if blow { if let Some(b) = physics(s) {
        let half = (at[0] - p[0]).atan2(at[2] - p[2]) / 2.0; (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]); powers::affect(s, STRIKE)
    } }
    2
}

// ---- Duchess ---------------------------------------------------------------------------------------------------------
/// Restage: half of what nearby enemies took over the last three seconds, whatever the source, is dealt to them again,
/// hit after hit (powers::echo).
const AGAIN: (f32, f32, f32) = (3.0, 0.5, 15.0);          // seconds, share, distance to the Duchess (m)
struct Past { mine: Option<Instant>, life: i32, poise: f32, build: [i32; 7], hurts: Vec<powers::Hurt> }
static LOSSES: Mutex<Option<HashMap<usize, Past>>> = Mutex::new(None);
/// The number the game gives to a character.
pub unsafe fn mark(c: *mut u8) -> u64 { (c.add(8) as *const u64).read_unaligned() }
/// Hits from this computer's hero, or their spirit, since the last frame: (victim, damage). Recorded when the game applies them
/// (see witness): `part` handles the victim's damage, `from` is the attacker.
static STRUCK: Mutex<Vec<(usize, i32)>> = Mutex::new(vec![]);
pub unsafe extern "system" fn blow(part: *mut u8, from: *mut u8, hit: *mut u8) {
    if !part.is_null() && !from.is_null() { powers::met(*(part.add(8) as *const *mut u8), from) }
    if !hit.is_null() && risen::harmless(from) { (hit.add(0x228) as *mut i32).write_unaligned(0); return }        // an ally's risen enemy: it strikes on their computer
    if part.is_null() || from.is_null() || hit.is_null() { return } let victim = *(part.add(8) as *const *mut u8);
    if player() == Some(from) && !victim.is_null() && moves(from).iter().take(3).any(|m| matches!(m.0, 500000..=500019 | 505000..=505019)) { if let Ok(mut t) = TOUCHED.lock() { *t = Some((victim as usize, Instant::now())) } }
    let lost = (hit.add(0x228) as *const i32).read_unaligned(); if lost <= 0 { return } risen::strikes(from, lost);
    let mine = player() == Some(from); if (mine && !victim.is_null() && foe(victim) || player() == Some(victim) && foe(from)) && from != victim {
        if let Ok(mut f) = FOUGHT.lock() { *f = Some(Instant::now()) }
        if mine { let n = moves(from)[0].0; if n < 600_000 { DEALT.fetch_add((weight(from, n) * 9.0) as i32, Relaxed); } }          // an ultimate art does not fill the next one
    }
    if !mine && ghost() != Some(from) { return }
    if let Ok(mut s) = STRUCK.lock() { if s.len() < 64 { s.push((*(part.add(8) as *const usize), lost)) } }
}
/// Enemies that just died: (character, its number, when). The Recluse still absorbs the affinity left on them while they fall.
static FALLING: Mutex<Vec<(usize, u64, Instant)>> = Mutex::new(vec![]);
const FALL: f32 = 4.0;             // seconds: the time to fall, and to react. Our own choice: Nightreign's files give no duration for an enemy that died
pub unsafe fn falling(c: *mut u8) -> bool { let own = mark(c); FALLING.lock().is_ok_and(|f| f.iter().any(|(who, n, t)| *who == c as usize && *n == own && t.elapsed().as_secs_f32() < FALL)) }
unsafe fn remember() {
    let Ok(mut all) = LOSSES.lock() else { return }; let mut before = all.take().unwrap_or_default(); let mut now = HashMap::new();
    let struck = STRUCK.lock().map(|mut s| std::mem::take(&mut *s)).unwrap_or_default();
    for c in crowd() {
        let Some(h) = vitality(c) else { continue }; let known = before.remove(&(c as usize));
        if !foe(c) && !(*h <= 0 && known.is_some()) { continue } let (poise, build) = powers::state(c);
        let mut past = known.unwrap_or(Past { mine: None, life: *h, poise, build, hurts: vec![] }); let was = past.life;
        past.hurts.retain(|l| l.at.elapsed().as_secs_f32() < AGAIN.0);
        let hurt = powers::Hurt { at: Instant::now(), life: (was - *h).max(0), poise: (past.poise - poise).max(0.0), build: std::array::from_fn(|k| (past.build[k] - build[k]).max(0)) };
        if hurt.life > 0 || hurt.poise > 0.0 || hurt.build.iter().any(|b| *b > 0) { past.hurts.push(hurt); phantom::hurt(c) }
        let mine: i32 = struck.iter().filter(|(who, _)| *who == c as usize).map(|(_, lost)| *lost).sum();
        if mine > 0 && was > 0 { if let Some(me) = player() { powers::struck(me, c) } }
        let mine = if mine > 0 { Some(Instant::now()) } else { past.mine }; if *h <= 0 { if was > 0 { if let Ok(mut f) = FALLING.lock() { f.retain(|x| x.2.elapsed().as_secs_f32() < FALL); f.push((c as usize, mark(c), Instant::now())) } bosses::fell(c); risen::slain(c, mine.is_some()); reward(c, mine); } continue }
        now.insert(c as usize, Past { mine, life: *h, poise, build, hurts: past.hurts });
    }
    *all = Some(now)
}
/// What the hero's blows add to the ultimate gauge, in hundredths of a percent, as in Nightreign: its gauge holds 1000 points (HeroParam, position 112) and a
/// blow brings weapon x attack x 0.9 of them, whatever the damage and the enemy (see weight). Reset at each request.
static DEALT: AtomicI32 = AtomicI32::new(0);
pub fn earn(points: i32) { DEALT.fetch_add(points * 100, Relaxed); }
pub fn earned() -> i32 { DEALT.swap(0, Relaxed) }
/// An enemy just died. In Nightreign, every Nightfarer's outfit carries effect 602990: 15 points for an enemy they kill (602991), 5 for one an ally kills
/// (602992). The last blow decides; without one (poison, a fall), whoever wounded it, unless an ally stands near.
unsafe fn reward(c: *mut u8, mine: Option<Instant>) {
    let Some(at) = place(c) else { return };
    let ally = session().into_iter().any(|a| vitality(a).is_some_and(|h| *h > 1) && place(a).is_some_and(|p| apart(p, at) < 100.0));
    let points = if mine.is_some_and(|t| !ally || t.elapsed().as_secs_f32() < 0.3) { 15 } else if ally { 5 } else { return };
    DEALT.fetch_add(points * 10, Relaxed);
}
/// Is the hero fighting? The gauge only fills by itself in combat. Nightreign asks its enemies; here, a blow given or taken in the last ten seconds, or a boss.
static FOUGHT: Mutex<Option<Instant>> = Mutex::new(None);
unsafe fn battle() -> bool { bosses::fight() == 1 || FOUGHT.lock().is_ok_and(|f| f.is_some_and(|t| t.elapsed().as_secs_f32() < 10.0)) }
unsafe fn replay(who: *mut u8, floor: i32, share: f32) -> i32 {
    let (Ok(mut all), Some(at)) = (LOSSES.lock(), place(who)) else { return 0 }; let Some(all) = all.as_mut() else { return 0 }; let mut total = 0;
    for c in crowd() {
        let (Some(p), Some(e)) = (place(c), all.get_mut(&(c as usize))) else { continue }; if apart(p, at) > AGAIN.2 + girth(c).1 { continue }
        let past: Vec<_> = e.hurts.drain(..).filter(|l| l.at.elapsed().as_secs_f32() < AGAIN.0).collect(); total += past.iter().map(|l| (l.life as f32 * share) as i32).sum::<i32>();
        if let (Some(first), Some(last)) = (past.iter().map(|l| l.at).min(), past.iter().map(|l| l.at).max()) { phantom::show(c, first, last) }
        powers::echo(c as usize, &past, share, floor);
    }
    total
}
/// `share`: share in hundredths, 0 for the usual one.
pub unsafe fn restage(floor: i32, share: i32) -> i32 { player().map_or(0, |p| replay(p, floor, if share > 0 { share as f32 / 100.0 } else { AGAIN.1 })) }
pub const LAST: [i32; 3] = [30050, 32050, 35050];                // last hit of a dagger chain
pub const DAGGERS: [i32; 2] = [20, 273];

/// Finale: enemies lose sight of the Duchess and her allies. Elden Ring can hide players from its enemies, and keep
/// their steps from being heard (two debug settings that it turns on together): without the second one, they turn to whoever walks behind them;
/// they also forget faster, or they would search for ten seconds. Everything is put back afterwards.
pub static HIDE: AtomicUsize = AtomicUsize::new(0);
pub static HUSH: AtomicUsize = AtomicUsize::new(0);
const FINALE: f32 = 15.0;
const FORGET: [usize; 6] = [0x14, 0x18, 0x1C, 0x20, 0x48, 0x74];      // forgetting time of NpcThinkParam, in seconds
static VANISHED: Mutex<Option<Instant>> = Mutex::new(None);
static SHORT: Mutex<Option<(Instant, usize, Vec<(usize, f32)>)>> = Mutex::new(None);      // until when, the table, what it said
unsafe fn minds() -> Option<*mut u8> {
    let ptr = |a: *const u8, o: usize| { let p = *(a.add(o) as *const *const u8); (!p.is_null()).then_some(p) };
    let all = *(TABLES.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    ptr(ptr(ptr(all, 0x88 + 9 * 0x48)?, 0x80)?, 0x80).map(|p| p as *mut u8)
}
/// For this many seconds, enemies forget at once whoever they no longer see nor hear.
pub unsafe fn oblivion(seconds: f32) {
    let (Ok(mut short), Some(t)) = (SHORT.lock(), minds()) else { return }; let until = Instant::now() + std::time::Duration::from_secs_f32(seconds);
    if let Some(s) = short.as_mut().filter(|s| s.1 == t as usize) { s.0 = s.0.max(until); return }
    let mut list = vec![];
    for k in 0..(t.add(10) as *const u16).read_unaligned() as usize {
        let row = t as usize + (t.add(0x48 + 24 * k) as *const usize).read_unaligned();
        for o in FORGET { let v = ((row + o) as *const f32).read_unaligned(); if v > 0.1 && v < 1e6 { list.push((row + o, v)); ((row + o) as *mut f32).write_unaligned(0.1) } }
    }
    *short = Some((until, t as usize, list));
}
/// Enemies have their memory back once the time is over.
unsafe fn recall(now: bool) {
    let Ok(mut short) = SHORT.lock() else { return }; if !short.as_ref().is_some_and(|s| now || Instant::now() > s.0) { return }
    if let Some((_, t, list)) = short.take() { if minds().is_some_and(|m| m as usize == t) { for (a, v) in list { (a as *mut f32).write_unaligned(v) } } }
}
unsafe fn vanish() {
    let (Ok(mut gone), Some(me)) = (VANISHED.lock(), player()) else { return }; let (flag, silence) = (HIDE.load(Relaxed), HUSH.load(Relaxed)); recall(false); if flag == 0 { return }
    let Some(at) = place(me) else { return };
    let start = session().into_iter().chain([me]).any(|c| place(c).is_some_and(|p| apart(p, at) < 40.0) && crossing(c, 6, 1.6, 3.0, |n, _| (630000..640000).contains(&n)).is_some());
    if start { *gone = Some(Instant::now()); oblivion(FINALE); *(flag as *mut u8) = 1; if silence != 0 { *(silence as *mut u8) = 1 } }
    if gone.is_some_and(|g| g.elapsed().as_secs_f32() > FINALE || vitality(me).is_some_and(|h| *h <= 0)) { *gone = None; *(flag as *mut u8) = 0; if silence != 0 { *(silence as *mut u8) = 0 } recall(true) }
}

/// At every frame of this computer's player.
static FRAME: Mutex<Option<Instant>> = Mutex::new(None);
pub unsafe fn tick(floor: i32) -> i32 {
    let dt = { let Ok(mut f) = FRAME.lock() else { return 0 }; let now = Instant::now(); f.replace(now).map_or(0.0, |t| (now - t).as_secs_f32().min(0.05)) };
    drift(); haul(dt); vault(dt); settle(); ride(); carry(); remember(); rescue::tick(); bosses::tick(); bosses::scale(); pad::tick(); vanish(); powers::tick(dt); risen::tick(); phantom::tick(); figure::tick();
    powers::echoes(|who, lost| if let Ok(mut all) = LOSSES.lock() { if let Some(p) = all.as_mut().and_then(|a| a.get_mut(&who)) { p.life -= lost } });
    for c in session() { if crossing(c, 7, 0.0, 3.0, |n, _| (539000..539200).contains(&n) && n != 539001).is_some() { replay(c, floor, if worn(c, |e| e == DEW).is_some() { 0.6 } else { AGAIN.1 }); }
        if crossing(c, 8, 0.6, 1.0, |n, cat| LAST.contains(&n) && DAGGERS.contains(&cat)).is_some() && worn(c, |e| e == CROWN).is_some() { replay(c, floor, 0.4); } }
    (dt * 10000.0) as i32
}

// ---- safety net -------------------------------------------------------------------------------------------------
/// The game recenters its coordinates on the hero now and then, by multiples of eight meters: any remembered place becomes wrong. Sum of these
/// jumps since the start; add it, minus its value back then, to a remembered place.
static DRIFT: Mutex<(Option<(Instant, [f32; 3])>, [f32; 3])> = Mutex::new((None, [0.0; 3]));
pub unsafe fn drift() -> [f32; 3] {
    let Ok(mut d) = DRIFT.lock() else { return [0.0; 3] }; let Some(at) = player().and_then(|p| place(p)) else { return d.1 };
    if let Some((seen, was)) = d.0 { if seen.elapsed().as_secs_f32() < 0.5 {
        let jump = [0, 1, 2].map(|k| ((at[k] - was[k]) / 8.0).round() * 8.0); let rest = [0, 1, 2].map(|k| (at[k] - was[k] - jump[k]).abs());
        if jump.iter().any(|j| *j != 0.0) && rest[0] < 1.0 && rest[1] < 2.5 && rest[2] < 1.0 { for k in 0..3 { d.1[k] += jump[k] } }
    } }
    d.0 = Some((Instant::now(), at)); d.1
}
/// Place `p`, remembered when the sum was `base`, in the current coordinates.
pub fn moved(p: [f32; 3], base: [f32; 3], now: [f32; 3]) -> [f32; 3] { [0, 1, 2].map(|k| p[k] + now[k] - base[k]) }

struct Net { base: [f32; 3], good: Option<[f32; 3]>, risk: Option<Instant>, still: Option<(Instant, [f32; 3])>, lost: Option<Instant>, seen: Option<(Instant, [f32; 3])> }
const EMPTY: Net = Net { base: [0.0; 3], good: None, risk: None, still: None, lost: None, seen: None };
static NET: Mutex<Net> = Mutex::new(EMPTY);
/// The mod just moved the hero itself: watch closely where they arrive.
pub fn risk() { if let Ok(mut n) = NET.lock() { n.risk = Some(Instant::now()) } }
const AROUND: [(f32, f32); 8] = [(1.0, 0.0), (0.707, 0.707), (0.0, 1.0), (-0.707, 0.707), (-1.0, 0.0), (-0.707, -0.707), (0.0, -1.0), (0.707, -0.707)];
/// How many of the eight directions hit the scenery within `far` meters.
unsafe fn pressed([x, y, z]: [f32; 3], h: f32, far: f32) -> usize { AROUND.iter().filter(|(a, b)| hit([x, y + h, z], [a * far, 0.0, b * far])).count() }
/// Room for a standing hero.
pub unsafe fn roomy(p: [f32; 3]) -> bool { pressed(p, 0.55, 0.33) == 0 && pressed(p, 1.25, 0.33) == 0 && !hit([p[0], p[1] + 0.3, p[2]], [0.0, 1.5, 0.0]) }
/// Remembers the last safe place, and brings a stuck hero back to it: falling yet motionless for a second or, right after a move
/// made by the mod, caught in the scenery or with no ground left below. `state`: 1 on the ground, 2 falling, 0 other (climb, move). Returns 1 if brought back.
pub unsafe fn anchor(state: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let (Ok(mut n), Some(b), Some(at)) = (NET.lock(), body(), player().and_then(|p| place(p))) else { return 0 };
    let now = drift(); if now != n.base { n.good = n.good.map(|g| moved(g, n.base, now)); n.seen = n.seen.map(|(t, p)| (t, moved(p, n.base, now))); n.still = None; n.base = now }
    let risky = n.risk.is_some_and(|t| t.elapsed().as_secs_f32() < 4.0);
    if state == 9 { *n = EMPTY; return 0 }            // the script restarts: maybe another place
    // the game moved the hero (scene, loading): the remembered place is meaningless, and going back would throw them into the void
    if n.seen.is_some_and(|(t, p)| t.elapsed().as_secs_f32() > 0.5 || !risky && apart(p, at) > 4.0) { *n = Net { base: now, ..EMPTY } }
    n.seen = Some((Instant::now(), at));
    if state == 1 { n.still = None; n.lost = None; if n.good.map_or(true, |g| apart(g, at) > 0.5) && pressed(at, 0.9, 0.3) < 2 && floor(at, 0.4) { n.good = Some(at) } }
    let mut back = false;
    if state == 2 {
        if n.still.map_or(true, |s| apart(s.1, at) > 0.08) { n.still = Some((Instant::now(), at)) }
        back = n.still.is_some_and(|s| s.0.elapsed().as_secs_f32() > 1.0);
    }
    if risky && state != 0 {
        let boxed = pressed(at, 0.9, 0.22); let bottom = hit([at[0], at[1] + 1.0, at[2]], [0.0, -300.0, 0.0]);
        if boxed >= 5 || !bottom { let since = *n.lost.get_or_insert_with(Instant::now); back |= since.elapsed().as_secs_f32() > 0.4 } else { n.lost = None }
    }
    if !back { return 0 }
    let Some(good) = n.good.filter(|g| apart(*g, at) < 60.0 && floor(*g, 1.0)) else { n.good = None; return 0 };
    n.still = None; n.lost = None; n.risk = None; n.seen = Some((Instant::now(), good));
    (b.add(0x70) as *mut [f32; 3]).write_unaligned([good[0], good[1] + 0.05, good[2]]); (b.add(0x154) as *mut f32).write_unaligned(good[1]);
    if let Ok(mut d) = DRIFT.lock() { d.0 = None } 1
}

// ---- critical hits -----------------------------------------------------------------------------------------------------
/// Enemy caught in a critical hit: its move is one of 11xxx.
unsafe fn pinned(c: *mut u8) -> bool { !c.is_null() && (c.add(0x60) as *const i32).read_unaligned() > 0 && foe(c) && moves(c).iter().take(4).any(|(n, ..)| (11000..12000).contains(n)) }
/// During a critical hit, Elden Ring drops every other hit the victim takes: an ultimate art cast at that moment is
/// lost. True: hit `hit` applies as usual, without making the victim flinch, which would break the critical hit. `part`: the
/// victim's damage. A player grabbed by an enemy stays protected.
pub unsafe extern "system" fn lands(part: *mut u8, hit: *mut u8) -> bool {
    let yes = pinned(*(part.add(8) as *const *mut u8));
    if yes { *hit.add(0xD9) = 0; *hit.add(0x24) = 0 }       // an ordinary hit: it must not try a second grab
    yes
}
/// The game also puts the victim out of reach of weapons. True: its body stays among what can be touched. `body`: its collisions.
pub unsafe extern "system" fn exposed(body: *mut u8) -> bool {
    *body.add(0xF0) & 1 == 0 && pinned(*(body.add(0x10) as *const *mut u8))
}
