//! Bosses: their defeat gets downed heroes back on their feet, with their runes.
//!
//! A boss is recognized from the game's own tables. Elden Ring's scripts reward the players a few seconds after its death, then raise the flag of that
//! victory, which co-op shares: a hero on the ground at that moment can be left out.
use super::*;
use allies::{apart, foe, place, team};

const NAMES: [&[u8]; 2] = [b"NPC_PARAM_ST\0", b"GAME_AREA_PARAM_ST\0"];
static RANKS: [AtomicI32; 2] = [const { AtomicI32::new(-1) }; 2];
/// One of the game's tables, recognized by its name rather than by its rank.
unsafe fn table(k: usize) -> Option<*const u8> {
    let named = |t: *const u8| std::slice::from_raw_parts(t.add((t.add(0x10) as *const usize).read_unaligned()), NAMES[k].len()) == NAMES[k];
    let known = RANKS[k].load(Relaxed); if known >= 0 { return rows(known as usize) }
    if TABLES.load(Relaxed) == 0 { return None }
    let r = (0..180).find(|r| rows(*r).is_some_and(|t| named(t)))?; RANKS[k].store(r as i32, Relaxed); rows(r)
}
unsafe fn size(t: *const u8) -> usize { (t.add(10) as *const u16).read_unaligned() as usize }
unsafe fn entry(t: *const u8, k: usize) -> (i32, *const u8) { let e = t.add(0x40 + 24 * k); ((e as *const i32).read_unaligned(), t.add((e.add(8) as *const usize).read_unaligned())) }
unsafe fn row(t: *const u8, id: i32) -> Option<*const u8> {
    let (mut a, mut b) = (0, size(t)); while a < b { let m = (a + b) / 2; if entry(t, m).0 < id { a = m + 1 } else { b = m } }
    (a < size(t)).then(|| entry(t, a)).filter(|e| e.0 == id).map(|e| e.1)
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
/// 1 for a few seconds after a boss is defeated nearby.
pub fn won() -> i32 { STATE.lock().ok().and_then(|s| s.as_ref().and_then(|s| s.won)).is_some_and(|t| t.elapsed().as_secs_f32() < 5.0) as i32 }
