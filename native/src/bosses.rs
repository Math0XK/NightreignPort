//! Bosses: their defeat gets downed heroes back on their feet, with their runes; with several players, they are at least as tough as in Nightreign.
//!
//! A boss is recognized from the game's own tables. Elden Ring's scripts reward the players a few seconds after its death, then raise the flag of that
//! victory, which co-op shares: a hero on the ground at that moment can be left out.
use super::*;
use allies::{apart, foe, place, team};

const NAMES: [&[u8]; 7] = [b"NPC_PARAM_ST\0", b"GAME_AREA_PARAM_ST\0", b"BULLET_PARAM_ST\0", b"ATK_PARAM_ST\0", b"EQUIP_PARAM_WEAPON_ST\0", b"WEP_ABSORP_POS_PARAM_ST\0", b"REINFORCE_PARAM_WEAPON_ST\0"];
static RANKS: [AtomicI32; 7] = [const { AtomicI32::new(-1) }; 7];
/// One of the game's tables, recognized by its name rather than by its rank.
pub unsafe fn table(k: usize) -> Option<*const u8> {
    let named = |t: *const u8| std::slice::from_raw_parts(t.add((t.add(0x10) as *const usize).read_unaligned()), NAMES[k].len()) == NAMES[k];
    let known = RANKS[k].load(Relaxed); if known >= 0 { return rows(known as usize) }
    if TABLES.load(Relaxed) == 0 { return None }
    // two tables hold attacks: the players' is the one with the cocktails
    let r = (0..180).find(|r| rows(*r).is_some_and(|t| named(t) && (k != 3 || row(t, powers::SONG).is_some())))?; RANKS[k].store(r as i32, Relaxed); rows(r)
}
unsafe fn size(t: *const u8) -> usize { (t.add(10) as *const u16).read_unaligned() as usize }
unsafe fn entry(t: *const u8, k: usize) -> (i32, *const u8) { let e = t.add(0x40 + 24 * k); ((e as *const i32).read_unaligned(), t.add((e.add(8) as *const usize).read_unaligned())) }
pub unsafe fn row(t: *const u8, id: i32) -> Option<*const u8> {
    let (mut a, mut b) = (0, size(t)); while a < b { let m = (a + b) / 2; if entry(t, m).0 < id { a = m + 1 } else { b = m } }
    (a < size(t)).then(|| entry(t, a)).filter(|e| e.0 == id).map(|e| e.1)
}
/// Wylder's claw: the blow that comes with the chain leaves level, over or under an enemy standing on a slope. A second one leaves
/// with it, tilted by `angle` degrees (0: none).
pub unsafe fn tilt(angle: i32) {
    let Some(r) = table(2).and_then(|t| row(t, 97_000_051)) else { return }; let r = r as *mut u8;
    (r.add(128) as *mut u16).write_unaligned(1 + (angle != 0) as u16); (r.add(136) as *mut i16).write_unaligned(angle as i16);
}
/// The Executor's cursed sword. As in Nightreign (events 719 of its animations): 4 in the right hand, during the stance and the strike; 2 on the point its parry pose is made for; 3 in the left one, on its way back to the sheath; 1 at the hip (point of the outfit).
/// 0: no stance, the sword is at the hip as soon as one hand holds the weapon. The game reads one point when one hand holds it (+28), another for both (+32), and the way
/// back to the sheath begins by letting go with the left hand (event 32): both have to follow. Row and points: see HELD in tools/classes.py.
pub unsafe fn cursed(place: i32) {
    if let Some(r) = table(5).and_then(|t| row(t, 8)) {
        let at = match place { 1 => 2454, 2 => 21, 3 => 452, _ => 20 };
        (r.add(28) as *mut i16).write_unaligned(if place == 0 { 2454 } else { at }); (r.add(32) as *mut i16).write_unaligned(at);
    }
}
/// The Raider's stela: do its two projectiles (the second one with a relic) leave their stone standing? See THINGS in tools/skilldata.py.
pub unsafe fn stone(stands: bool) {
    for id in [30_904_002, 30_904_202] { if let Some(r) = table(2).and_then(|t| row(t, id)) { (r.add(204) as *mut i32).write_unaligned(if stands { 302_000 } else { -1 }) } }
}
/// Is `c` a boss? Its runes come with its victory (NpcParam), or it stands on the bosses' side.
pub unsafe fn boss(c: *mut u8) -> bool {
    team(c) == 7 || table(0).and_then(|t| row(t, (c.add(0x60) as *const i32).read_unaligned())).is_some_and(|r| *r.add(349) & 1 != 0)
}

const AROUND: f32 = 120.0;
struct Victory { fell: Option<Instant>, won: Option<Instant>, looked: Option<Instant>, flags: HashMap<i32, bool>, lying: Option<(Instant, i32)>, missed: Option<(Instant, i32)>, due: Option<(Instant, i32, i32)> }
static STATE: Mutex<Option<Victory>> = Mutex::new(None);
/// The hero's runes: those held, and all those ever earned, which only go up.
unsafe fn runes() -> Option<*mut i32> { let g = *(player()?.add(0x580) as *const *mut u8); (!g.is_null()).then(|| g.add(0x6C) as *mut i32) }

/// An enemy just died, here or on another computer.
pub unsafe fn fell(c: *mut u8) {
    let (Some(at), Some(p)) = (player().and_then(|p| place(p)), place(c)) else { return }; if apart(at, p) > AROUND { return }
    let Ok(mut s) = STATE.lock() else { return }; let Some(s) = s.as_mut() else { return }; s.fell = Some(Instant::now());
    let another = |o: *mut u8| o != c && foe(o) && boss(o) && place(o).is_some_and(|q| apart(p, q) < 60.0);              // a duo is only defeated with its last one
    if boss(c) && !crowd().into_iter().any(another) { s.won = Some(Instant::now()); if let Some((_, had)) = s.lying { s.missed = Some((Instant::now(), had)) } }
}
/// At every frame.
pub unsafe fn tick() {
    let Ok(mut s) = STATE.lock() else { return }; let Some(me) = player() else { return }; let since = |t: Option<Instant>, max: f32| t.is_some_and(|t| t.elapsed().as_secs_f32() < max);
    let s = s.get_or_insert_with(|| Victory { fell: None, won: None, looked: None, flags: HashMap::new(), lying: None, missed: None, due: None });
    // on the ground since when it is known how much the hero had earned: a reward received meanwhile shows
    if rescue::down(me) { let had = s.lying.map(|l| l.1).or_else(|| runes().map(|r| *r.add(1))); s.lying = had.map(|h| (Instant::now(), h)) } else if !since(s.lying.map(|l| l.0), 1.0) { s.lying = None }
    if let Some((when, soul, before)) = s.due { if when.elapsed().as_secs_f32() > 8.0 {
        s.due = None;                                         // the game has had time to reward the hero: if it did not, their share is given
        if let Some(r) = runes() { if *r.add(1) - before < soul / 2 { for k in 0..2 { let v = r.add(k); *v = (*v).saturating_add(soul).min(999_999_999) } } }
    } }
    if since(s.looked, 0.25) { return } s.looked = Some(Instant::now());
    let Some(t) = table(1) else { return };
    for k in 0..size(t) {
        let r = entry(t, k).1; let read = |o: usize| (r.add(o) as *const i32).read_unaligned(); let flag = read(68); if flag <= 0 { continue }
        let Some(now) = rest::raised(flag) else { return }; if s.flags.insert(flag, now) != Some(false) || !now { continue }
        if !since(s.fell, 60.0) { continue }                  // elsewhere, or another save
        s.won = Some(Instant::now());
        if let Some((_, before)) = s.missed.take().filter(|m| m.0.elapsed().as_secs_f32() < 60.0).or(s.lying) { s.due = Some((Instant::now(), read(if allies::session().is_empty() { 4 } else { 8 }), before)) }
    }
}
// ---- Nightreign's scaling, where it is harder than Seamless Co-op's --------------------------------------------------
/// For 2 players, then 3 and more: health, posture damage received, and ailment build-up received (Nightreign's own effects).
const HARDER: [(f32, f32, f32); 2] = [(2.0, 0.55, 0.85), (3.0, 0.30, 0.70)];
const POSTURE: i32 = 9_700_750;                               // +k: posture damage received x (0.95 - 0.05 k), k < 15 (skilldata.markers)
const AILMENT: i32 = 9_700_770;                               // +0, +1: the two rates above
const HEALTH: i32 = 9_700_780;                                // +k: health x (1.1 + 0.1 k), k < 20
/// What Seamless Co-op adds to bosses for each other player: health, posture (percent). Its own defaults if its settings are missing.
static ADDED: [AtomicI32; 2] = [AtomicI32::new(100), AtomicI32::new(20)];
pub static PLAYERS: AtomicI32 = AtomicI32::new(0);            // trial version: number of players to pretend
/// `x` players; from 10 up, x - 10 of them, as if Seamless Co-op added no health.
#[cfg(feature = "trial")]
pub fn pretend(x: i32) { if x >= 10 { ADDED[0].store(0, Relaxed) } PLAYERS.store(if x >= 10 { x - 10 } else { x }, Relaxed) }
pub fn read(dir: &std::path::Path) {
    let Ok(text) = fs::read_to_string(dir.join("../SeamlessCoop/ersc_settings.ini")) else { return };
    for line in text.lines() {                                // these two lines only
        let Some(k) = ["boss_health_scaling", "boss_posture_scaling"].iter().position(|n| line.trim_start().starts_with(n)) else { continue };
        if let Some(v) = line.split_once('=').and_then(|v| v.1.trim().parse().ok()) { ADDED[k].store(v, Relaxed) }
    }
}
/// Effects a boss must carry with `n` players: only what is missing for Seamless Co-op's scaling to reach Nightreign's.
fn harder(n: usize) -> [Option<i32>; 3] {
    if n < 2 { return [None; 3] }
    let (health, posture, _) = HARDER[(n - 2).min(1)]; let theirs = |k: usize| 1.0 + ADDED[k].load(Relaxed).max(0) as f32 / 100.0 * (n - 1) as f32;
    let step = ((1.0 - posture * theirs(1)) * 20.0).round() as i32; let more = ((health / theirs(0) - 1.0) * 10.0).round() as i32;
    [(step > 0).then(|| POSTURE + step.min(15) - 1), Some(AILMENT + (n > 2) as i32), (more > 0).then(|| HEALTH + more.min(20) - 1)]
}
struct Scaling { looked: Instant, n: usize, since: Instant, full: Vec<(usize, i32)> }
static SCALING: Mutex<Option<Scaling>> = Mutex::new(None);
/// Every computer does it for itself, as a boss's posture and ailments are counted by the one whose hero hits it.
pub unsafe fn scale() {
    if VALUES[14].load(Relaxed) == 0 { return } let Ok(mut s) = SCALING.lock() else { return }; let now = Instant::now();
    let s = s.get_or_insert_with(|| Scaling { looked: now, n: 0, since: now, full: vec![] });
    if !s.full.is_empty() {                                   // the health just added is not missing: the boss was unharmed
        let all = crowd(); s.full.retain(|(c, had)| all.contains(&(*c as *mut u8)) && vitality(*c as *mut u8).is_some_and(|h| if *h == *had && *h.add(1) > *had { *h = *h.add(1); false } else { *h == *had }));
    }
    if now.duration_since(s.looked).as_secs_f32() < 0.5 { return } s.looked = now;
    let fake = PLAYERS.load(Relaxed) as usize; let n = if fake > 0 { fake } else { allies::session().len() + 1 }; if n != s.n { s.n = n; s.since = now }
    let moved = now.duration_since(s.since).as_secs_f32() < 5.0; if n < 2 && !moved { return }
    let wanted = harder(n);
    for c in crowd() {
        if !foe(c) || !boss(c) { continue }
        for (k, (from, count)) in [(POSTURE, 15), (AILMENT, 2), (HEALTH, 20)].into_iter().enumerate() {
            let has = worn(c, |e| (from..from + count).contains(&e)).map(|e| e.1); if has == wanted[k] { continue }
            if has.is_some() && !moved { continue }           // another computer counts the players differently for a moment: no tug of war
            let Some(h) = vitality(c) else { continue }; if k == 2 && *h != *h.add(1) { continue }          // never in the middle of a fight
            if let Some(e) = has { powers::cure(c, e) }
            if let Some(e) = wanted[k] { if k == 2 { s.full.push((c as usize, *h)) } powers::affect(c, e) }
        }
    }
}

/// 1 while a boss is being fought nearby: alive, and already hurt. Kept for ten seconds, for the change from one phase to the next.
static FOUGHT: Mutex<Option<Instant>> = Mutex::new(None);
pub unsafe fn fight() -> i32 {
    let (Ok(mut f), Some(at)) = (FOUGHT.lock(), player().and_then(|p| place(p))) else { return 0 };
    let hurt = |c: *mut u8| vitality(c).is_some_and(|h| *h > 0 && *h < *h.add(1));
    if crowd().into_iter().any(|c| foe(c) && hurt(c) && place(c).is_some_and(|p| apart(p, at) < AROUND) && boss(c)) { *f = Some(Instant::now()) }
    f.is_some_and(|t| t.elapsed().as_secs_f32() < 10.0) as i32
}
/// 1 for a few seconds after a boss is defeated nearby.
pub fn won() -> i32 { STATE.lock().ok().and_then(|s| s.as_ref().and_then(|s| s.won)).is_some_and(|t| t.elapsed().as_secs_f32() < 5.0) as i32 }
