//! Downed allies, as this computer sees them: who is down, how much is left to strike, how long they still hold. Their gauge is drawn above them
//! (hud.rs), and the lock-on, which refuses allies, accepts them as long as they lie on the ground.
//!
//! The downed player's own script decides. It wears an effect that says its count (TOLD + 10 x falls + ninths of the gauge left); should that effect not
//! cross the network, each computer counts by itself what everyone sees: the fall, the hits, the time.
use super::*;
use allies::{moves, place, session};

const TOLD: i32 = 9_700_700;                                  // 9700711 to 9700739
const RESTED: i32 = 9_700_675;                                // quick rest: the falls are forgotten
// Nightreign's rules, as in nightfarer.lua
pub const HOLD: f32 = 15.0;                                   // seconds before a downed hero dies; they stop while someone strikes
pub const TOTAL: [f32; 4] = [0.0, 40.0, 90.0, 240.0];         // points to strike off at the first, second and third fall
const REFILL: [f32; 4] = [0.0, 2.0, 9.0, 36.0];               // points that come back per second (5, 10 then 15 % of the total)...
const PAUSE: f32 = 3.5;                                       // ...once nobody has struck for this long
const FORGIVEN: f32 = 180.0;                                  // on their feet for this long, a hero has one fall less

/// The stand-in for an ally, in tests, has no move of its own for this.
#[cfg(feature = "trial")]
pub static LYING: AtomicI32 = AtomicI32::new(0);

/// Is this hero on the ground, waiting for help? The mod leaves them a single health point, but a standing hero may have one too: their last move tells.
pub unsafe fn down(c: *mut u8) -> bool {
    #[cfg(feature = "trial")]
    if allies::FAKE.load(Relaxed) == c as usize && player() != Some(c) { return LYING.load(Relaxed) != 0 }
    if !vitality(c).is_some_and(|h| *h == 1) { return false }
    moves(c).into_iter().find_map(|(n, cat, ..)| match (cat, n) {
        (0, 17600..=17660) => Some(false),                    // dies, or gets up
        (0, 18300 | 20500 | 70020 | 70021 | 17002..=17599) => Some(true),
        (0, 0..=17001 | 20000..=30000) => Some(false),
        _ => None,
    }).unwrap_or(false)
}

/// Has this computer's hero really fallen? Another move asked for on the same frame, such as a roll, can take the place of the fall: the script then asks again.
/// Getting up and dying belong to it too.
pub unsafe fn fell(c: *mut u8) -> bool {
    moves(c).into_iter().find_map(|(n, cat, ..)| match (cat, n) {
        (0, 18300 | 20500 | 70020 | 70021 | 17002..=17660) => Some(true),
        (0, 0..=17001 | 20000..=30000) => Some(false),
        _ => None,
    }).unwrap_or(false)
}

/// Enemies turn away from a downed hero, towards those still standing. Nightreign gives the hero a side its enemies do not fight, which Elden Ring does
/// not know: there, the lower priority that comes with the move only makes a poorer target. But it notes, for each player an enemy looks at, whether
/// they are hidden, and whether their noises count. Every computer answers for the enemies it drives, about everyone on the ground.
static LAID: [AtomicUsize; 8] = [const { AtomicUsize::new(0) }; 8];
const DROPPED: f32 = 2.0;
unsafe fn hidden(part: *const *mut u8, all: &AtomicUsize) -> bool {
    let c = *part.add(1) as usize; let all = all.load(Relaxed) as *const u8;
    c != 0 && LAID.iter().any(|l| l.load(Relaxed) == c) || !all.is_null() && all.read_volatile() != 0
}
/// Only the player of this computer, and some others, are ever hidden by the game: the downed are too.
pub static LOCAL: AtomicUsize = AtomicUsize::new(0);
pub unsafe extern "system" fn hideable(c: *mut u8) -> bool {
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> bool>(LOCAL.load(Relaxed))(c) || !c.is_null() && LAID.iter().any(|l| l.load(Relaxed) == c as usize)
}
/// `sheet`: what an enemy knows of the player `part` belongs to.
pub unsafe extern "system" fn sight(part: *const *mut u8, sheet: *mut u8) { *sheet.add(0xA1) = hidden(part, &allies::HIDE) as u8 }
/// Must this noise stay unheard?
pub unsafe extern "system" fn hearing(part: *const *mut u8) -> bool { hidden(part, &allies::HUSH) }

struct Fall { who: usize, down: bool, falls: i32, need: f32, since: Instant, struck: Instant, stood: Instant, seen: Vec<i32>, told: Option<Instant> }
static FALLS: Mutex<Vec<Fall>> = Mutex::new(vec![]);
static LAST: Mutex<Option<Instant>> = Mutex::new(None);
/// At every frame.
pub unsafe fn tick() {
    let Ok(mut all) = FALLS.lock() else { return }; let (now, friends) = (Instant::now(), session()); all.retain(|f| friends.iter().any(|c| *c as usize == f.who));
    let past = LAST.lock().ok().and_then(|mut l| l.replace(now)).map_or(std::time::Duration::ZERO, |l| now - l);
    let fight = bosses::fight() == 1; for f in all.iter_mut() { if fight || (now - f.struck).as_secs_f32() < PAUSE && f.need < TOTAL[f.falls.clamp(0, 3) as usize] { f.since += past } }          // no limit during a boss fight
    let laid: Vec<_> = friends.iter().copied().chain(player()).filter(|c| down(*c)).map(|c| c as usize).collect(); let known: Vec<_> = LAID.iter().map(|l| l.load(Relaxed)).collect();
    for (k, l) in LAID.iter().enumerate() { l.store(laid.get(k).copied().unwrap_or(0), Relaxed) }
    if laid.iter().any(|c| !known.contains(c)) { allies::oblivion(DROPPED) }                      // or they would strike the same spot for ten seconds
    for &c in &friends {
        if !all.iter().any(|f| f.who == c as usize) { all.push(Fall { who: c as usize, down: false, falls: 0, need: 0.0, since: now, struck: now, stood: now, seen: vec![], told: None }) }
        let slot = all.iter().position(|f| f.who == c as usize).unwrap_or(0); let f = &mut all[slot]; let lies = down(c);
        if !lies {
            if f.down { f.stood = now } f.down = false; f.told = None; f.seen.clear();
            if f.falls > 0 && (now - f.stood).as_secs_f32() > FORGIVEN { f.falls -= 1; f.stood = now }
            if vitality(c).is_some_and(|h| *h <= 0) || moves(c).first().is_some_and(|m| rest::seated(m.0)) || worn(c, |e| e == RESTED).is_some() { f.falls = 0 }
            continue
        }
        if !f.down { f.down = true; f.falls = (f.falls + 1).min(3); f.need = TOTAL[f.falls as usize]; f.since = now; f.struck = now }
        let mut from: Vec<_> = friends.iter().copied().filter(|a| *a != c).collect(); from.extend(player());
        let blows = allies::blows(c, &from, 100 * (slot as i32 + 1));
        if blows > 0 { f.struck = now; f.need -= blows as f32 }
        else if (now - f.struck).as_secs_f32() > PAUSE { f.need += REFILL[f.falls as usize] * past.as_secs_f32() }
        // what the downed player says comes first; an effect that has just come replaces those about to end
        let list = std::cell::RefCell::new(vec![]); worn(c, |e| { if (TOLD + 11..TOLD + 40).contains(&e) { list.borrow_mut().push(e) } false }); let worn_now = list.into_inner();
        if let Some(e) = worn_now.iter().find(|e| !f.seen.contains(e)) {
            f.falls = (e - TOLD) / 10; let ninth = TOTAL[f.falls as usize] / 9.0; let most = ((e - TOLD) % 10) as f32 * ninth; f.need = f.need.clamp(most - ninth, most); f.told = Some(now)
        }
        f.seen = worn_now; f.need = f.need.clamp(1.0, TOTAL[f.falls as usize]);
    }
}

/// Downed allies: (who, place, falls, points left, share of the time left; 2: no limit, during a boss fight).
pub unsafe fn shown() -> Vec<(usize, [f32; 3], i32, i32, f32)> {
    let Ok(all) = FALLS.lock() else { return vec![] }; let endless = all.iter().any(|f| f.down) && bosses::fight() == 1;
    all.iter().filter(|f| f.down).filter_map(|f| Some((f.who, place(f.who as *mut u8)?, f.falls, f.need.ceil() as i32, if endless { 2.0 } else { (1.0 - f.since.elapsed().as_secs_f32() / HOLD).clamp(0.0, 1.0) }))).collect()
}

/// The lock-on asks whether `to` may be aimed at by `from`: those it accepts, and allies on the ground. Standing allies stay out of its reach.
pub static HOSTILE: AtomicUsize = AtomicUsize::new(0);
pub unsafe extern "system" fn aimed(from: *mut u8, to: *mut u8) -> i32 {
    let usual = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8) -> i32>(HOSTILE.load(Relaxed))(from, to);
    if usual != 0 || VALUES[2].load(Relaxed) == 0 || player() != Some(from) || !session().contains(&to) { return usual }
    let lies = down(to); extend(to, lies); lies as i32
}
/// A target can be aimed at from 15 m, plus a bonus written on each of its aim points: 30 to 50 m for many enemies, nothing for a player, who would
/// then be out of reach of a bow. A downed ally gets one, for as long as they lie there; the same bonus tells from how far the lock-on lets go.
pub static AIMS: AtomicUsize = AtomicUsize::new(0);           // where the game keeps its list of aim points
const FARTHER: u8 = 40;
static EXTENDED: Mutex<Vec<(u64, u8)>> = Mutex::new(vec![]);   // (ally, their own bonus)
unsafe fn extend(ally: *mut u8, lies: bool) {
    let Ok(mut known) = EXTENDED.lock() else { return }; let who = allies::mark(ally); let slot = known.iter().position(|k| k.0 == who);
    if !lies && slot.is_none() || AIMS.load(Relaxed) == 0 { return }
    let list = *(AIMS.load(Relaxed) as *const *const u8); if list.is_null() { return }
    let mut p = *(list.add(0x10) as *const *mut u8);
    for _ in 0..4096 {
        if p.is_null() { break }
        if (p.add(0x78) as *const u64).read_unaligned() == who {
            let bonus = p.add(0x74);
            if !lies { if *bonus == FARTHER { *bonus = slot.map_or(0, |s| known[s].1) } }
            else if *bonus < FARTHER { if slot.is_none() && !known.iter().any(|k| k.0 == who) { known.push((who, *bonus)) } *bonus = FARTHER }
        }
        p = *(p.add(0x80) as *const *mut u8);
    }
    if !lies { known.retain(|k| k.0 != who) }
}
