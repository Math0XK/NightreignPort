//! Quick rest: near a discovered site of grace, with no enemy around, the hero is healed and the flasks refilled, without sitting down.
//!
//! When you sit down, Elden Ring does four things in a row: bring enemies back, heal, recharge, refill the flasks.
//! Only the last three are requested here, through the game function that gathers them; sitting down remains the long rest, unchanged.
use super::*;
use std::sync::atomic::AtomicBool;

pub static REFILL: AtomicUsize = AtomicUsize::new(0);         // (player, flasks at most)
pub static FLAGS: AtomicUsize = AtomicUsize::new(0);          // what the game remembers of the session
pub static RAISED: AtomicUsize = AtomicUsize::new(0);         // (FLAGS, number) -> true or false
const GRACES: usize = 43;                                     // rank of the table of sites of grace
const SITE: i32 = 1000;                                       // model of the invisible character the game puts on each site
const NEAR: f32 = 3.5;
const LEAVE: f32 = 10.0;
const DANGER: f32 = 15.0;
const WILD: u8 = 6;                                           // wild animals, which do not attack

/// Is this event of the game's story over? Nothing if it cannot be told.
unsafe fn raised(flag: i32) -> Option<bool> {
    let (man, ask) = (FLAGS.load(Relaxed), RAISED.load(Relaxed)); if man == 0 || ask == 0 { return None } let man = *(man as *const *mut u8); if man.is_null() { return None }
    Some(std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *const i32) -> bool>(ask)(man, &flag))
}

const ARRIVED: i32 = 101;                                     // the hero has reached the Stranded Graveyard, after the first map
const SCION: i32 = 4690;
static FATED: AtomicBool = AtomicBool::new(false);
/// The first fight of the game, against the Grafted Scion, is meant to be lost: the game keeps the hero at one health point and plays a
/// cutscene. Returns 1 during that fight, and until the hero has their health back on the other side: nobody is downed there.
pub unsafe fn fated() -> i32 {
    let Some(life) = player().and_then(|p| vitality(p)) else { return FATED.load(Relaxed) as i32 };
    if raised(ARRIVED) == Some(false) && crowd().iter().any(|c| (c.add(0x188) as *const i32).read_unaligned() == SCION) { FATED.store(true, Relaxed) }
    else if *life > 1 { FATED.store(false, Relaxed) }
    FATED.load(Relaxed) as i32
}

unsafe fn found(site: i32) -> bool {
    let Some(t) = rows(GRACES) else { return false }; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let read = |r: *const u8, o: usize| (r.add(o) as *const i32).read_unaligned();
    (0..count).map(|k| t.add((t.add(0x48 + 24 * k) as *const usize).read_unaligned())).find(|r| read(*r, 8) == site + 1000)
        .is_some_and(|r| { let flag = read(r, 4); flag > 0 && raised(flag) == Some(true) })
}

/// Sites where the hero sat down on this computer: discovered, whatever the session says. In co-op, nothing guarantees that a guest's game
/// remembers its own sites as the host's does.
static SAT: Mutex<Vec<i32>> = Mutex::new(vec![]);
fn seated(n: i32) -> bool { matches!(n, 67000 | 67010 | 67011 | 68010 | 68011 | 68110 | 68111) }
/// Log (log = yes): why nothing happens near a site, once per change.
static WHY: Mutex<String> = Mutex::new(String::new());
fn note(why: String) {
    if VALUES[7].load(Relaxed) == 0 { return } let Ok(mut last) = WHY.lock() else { return }; if *last == why { return }
    if let Ok(d) = DIR.try_lock() { if let Some(d) = d.as_ref() {
        use std::io::Write;
        if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(d.join("nightfarer.log")) { let _ = writeln!(f, "quick rest: {why}"); }
    } }
    *last = why;
}

/// Site where the hero last rested without leaving it since, and when.
static LAST: Mutex<Option<(i32, Instant)>> = Mutex::new(None);
/// Returns 1 at the instant the hero is restored. If they stay and get hurt again, they are restored again, once the danger is over.
pub unsafe fn quick() -> i32 {
    let (go, Some(me), Ok(mut last)) = (REFILL.load(Relaxed), player(), LAST.lock()) else { return 0 }; if go == 0 { return 0 }
    let (Some(at), Some(life)) = (allies::place(me), vitality(me)) else { return 0 }; if *life <= 0 { return 0 }
    let crowd = crowd(); let far = |c: *mut u8| allies::place(c).map_or(f32::MAX, |p| allies::apart(p, at)); let read = |c: *mut u8, o: usize| (c.add(o) as *const i32).read_unaligned();
    let site = crowd.iter().filter(|c| read(**c, 0x64) == SITE && read(**c, 0x1E8) > 0).map(|c| (far(*c), read(*c, 0x1E8))).min_by(|a, b| a.0.total_cmp(&b.0));
    let Some((away, site)) = site else { *last = None; return 0 }; if away > LEAVE { *last = None }
    if away > NEAR { return 0 }
    let known = { let Ok(mut sat) = SAT.lock() else { return 0 }; if seated(allies::moves(me).first().map_or(0, |m| m.0)) && !sat.contains(&site) { sat.push(site) } sat.contains(&site) };
    if let Some((s, when)) = *last { if s == site && (*life >= *life.add(1) || when.elapsed().as_secs_f32() < 5.0) { return 0 } }
    if !known && !found(site) { note(format!("site {site} not discovered")); return 0 }
    let friends = allies::session();                          // a companion is never a danger, whatever side the session puts them on
    if let Some(c) = crowd.iter().find(|c| **c != me && !friends.contains(c) && allies::team(**c) != WILD && allies::foe(**c) && far(**c) < DANGER) {
        note(format!("site {site}, danger: model {}, side {}", read(*c, 0x64), allies::team(*c))); return 0
    }
    note(format!("site {site}, done"));
    *last = Some((site, Instant::now()));
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> bool>(go)(me, 99); 1
}
