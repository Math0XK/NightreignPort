//! Powers that Nightreign's engine computes itself and Elden Ring ignores: the Scholar's Analyse, the Recluse's blood marks,
//! Communion and the Duchess's Restage.
//!
//! In co-op, each computer redoes these computations for every hero, from their moves: nothing is sent, and each one only heals
//! its own hero.
use super::*;
use allies::{apart, crossing, foe, girth, moves, place, session};
use std::time::Duration;

/// Gives an effect to a character: (character, number, without telling the other computers). Each one already does it on its side.
pub static GIVE: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn affect(c: *mut u8, id: i32) {
    let f = GIVE.load(Relaxed); if f == 0 || worn(c, |e| e == id).is_some() { return }
    std::mem::transmute::<usize, unsafe extern "C" fn(*mut u8, i32, bool) -> usize>(f)(c, id, true);
}
pub unsafe fn cure(c: *mut u8, id: i32) { relics::remove(c, id); }
unsafe fn heal(c: *mut u8, percent: i32) { if let Some(h) = vitality(c) { let full = *h.add(1); if *h > 0 { *h = (*h + (full * percent / 100).max(1)).min(full) } } }

// ---- Recluse and Scholar: hitting a marked enemy heals -----------------------------------------------------------
const BLOOD: i32 = 706100;                                    // blood mark
const GAIN: [i32; 2] = [706110, 706120];                      // red flash; twenty focus points
const BOND: i32 = 708110;                                     // heroes linked by Communion
const REST: f32 = 0.2;                                        // two heals cannot follow each other any closer
static CURED: Mutex<Option<Instant>> = Mutex::new(None);
/// `foe` just lost health to a hit from this computer's hero, or their spirit.
pub unsafe fn struck(me: *mut u8, foe: *mut u8) {
    if worn(foe, |e| e == WEAK).is_some() { cure(foe, WEAK); affect(foe, SHATTER) }
    let blood = worn(foe, |e| e == BLOOD).is_some(); let bond = worn(foe, |e| e == LINKED).is_some() && worn(me, |e| e == BOND).is_some(); if !blood && !bond { return }
    let Ok(mut last) = CURED.lock() else { return }; if last.is_some_and(|t| t.elapsed().as_secs_f32() < REST) { return } *last = Some(Instant::now());
    if blood { heal(me, 3); for e in GAIN { affect(me, e) } }
    if bond { heal(me, 3) }
}
/// Soulblood Song: the Recluse pays with her health, without ever dying from it, and marks nearby enemies.
const PRICE: i32 = 15;                                        // percent of her health
unsafe fn song(me: *mut u8) {
    let ult = |n: i32, _: i32| (660000..661000).contains(&n);
    for hero in session().into_iter().chain([me]) {
        if crossing(hero, 10, 2.65, 3.0, ult).is_none() { continue } let Some(at) = place(hero) else { continue };
        if hero == me { if let Some(h) = vitality(me) { if *h > 2 { *h = (*h - *h.add(1) * PRICE / 100).max(2) } } }
        for c in crowd() { if foe(c) && place(c).is_some_and(|p| apart(p, at) < 30.0) { affect(c, BLOOD) } }
    }
}

// ---- Scholar: Analyse ---------------------------------------------------------------------------------------------
/// While they observe, a dial fills up for each character they see, faster from up close, and it empties slowly once out of sight, view open
/// or not (Nightreign's PlayerCommonParam and its curve 80). The result depends on the dial: the enemy hits
/// less hard, then, dial full, becomes vulnerable to the next hit; for their own side, stamina, then an instant without damage.
const LOW: i32 = 708000; const HIGH: i32 = 708010;            // weakened attack: dial under, over half
const WEAK: i32 = 708020; const SHATTER: i32 = 708021;        // full dial: the next hit hurts much more
const AID: [i32; 3] = [708031, 708041, 708050];
/// Filling from which a dial counts as full: losing sight of the target for an instant must not deny the last bonus.
const FULL: f32 = 0.95;
struct Study { seen: Instant, at: (i32, f32), dials: HashMap<usize, f32> }
static STUDY: Mutex<Option<HashMap<usize, Study>>> = Mutex::new(None);
/// Part of a dial filled per second at this distance, among `seen` characters: twice as fast for one or two.
fn pace(far: f32, seen: usize) -> f32 {
    let near = if far < 12.0 { 4.0 - far / 4.0 } else if far < 20.0 { 1.0 } else { (1.0 - (far - 20.0) * 0.04).max(0.2) };
    near * if seen < 3 { 0.2 } else { 0.1 }
}
const FADING: f32 = 0.08;
/// The dials of this computer's hero, for the screen: drawn on another thread, which must never wait nor miss a frame.
static SHOWN: Mutex<Option<(Instant, HashMap<usize, f32>)>> = Mutex::new(None);
/// Is `c` in front of `hero`, within sight, with no wall between them? Returns its distance.
unsafe fn sees(hero: *mut u8, c: *mut u8) -> Option<f32> {
    let (p, q, b) = (place(hero)?, chest(c)?, physics(hero)?); let (dx, dz) = facing(b); let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z);
    if flat > 40.0 + girth(c).1 || (x * dx + z * dz) < 0.64 * flat { return None }
    if RAY.load(Relaxed) != 0 && PHYSICS.load(Relaxed) != 0 && hit([p[0], p[1] + 1.5, p[2]], [x * 0.95, q[1] - p[1] - 1.5, z * 0.95]) { return None }
    Some((flat - girth(c).1).max(0.0))
}
unsafe fn study(me: *mut u8, dt: f32) {
    let Ok(mut all) = STUDY.lock() else { return }; let all = all.get_or_insert_with(HashMap::new); let heroes: Vec<_> = session().into_iter().chain([me]).collect();
    all.retain(|h, _| heroes.contains(&(*h as *mut u8)));
    for &hero in &heroes {
        // the view is open: one of these moves is progressing
        if let Some((n, _, _, t)) = moves(hero).into_iter().find(|m| (581000..581003).contains(&m.0)) {
            let s = all.entry(hero as usize).or_insert_with(|| Study { seen: Instant::now() - Duration::from_secs(9), at: (n, t), dials: HashMap::new() });
            if s.at != (n, t) { s.at = (n, t); s.seen = Instant::now() }
        }
        let Some(s) = all.get_mut(&(hero as usize)) else { continue };
        let open = s.seen.elapsed().as_secs_f32() < 0.2;
        if open || !s.dials.is_empty() {
            let who: Vec<_> = crowd().into_iter().filter(|c| foe(*c)).chain(heroes.iter().copied().filter(|h| *h != hero)).map(|c| (c, if open { sees(hero, c) } else { None })).collect();
            let seen = who.iter().filter(|w| w.1.is_some()).count(); let mut now = HashMap::new();
            for (c, far) in who {
                let had = *s.dials.get(&(c as usize)).unwrap_or(&0.0);
                let new = match far { Some(far) => (had + dt * pace(far, seen)).min(1.0), None => had - dt * FADING }; if new > 0.0 { now.insert(c as usize, new); }
            }
            s.dials = now;
        }
        if hero == me { if let Ok(mut d) = SHOWN.lock() { *d = open.then(|| (Instant::now(), s.dials.clone())) } }
        if crossing(hero, 9, 0.05, 1.0, |n, _| n == 581010).is_some() {
            for c in crowd() { let Some(d) = s.dials.get(&(c as usize)) else { continue }; if !foe(c) || *d < 0.05 { continue }
                affect(c, if *d < 0.5 { LOW } else { HIGH }); if *d >= FULL { cure(c, WEAK); affect(c, WEAK) } }
            s.dials.clear();
        }
        if crossing(hero, 11, 0.05, 1.0, |n, _| n == 581020).is_some() {
            let best = s.dials.values().fold(0.0f32, |a, b| a.max(*b)); let near = place(hero).zip(place(me)).is_some_and(|(a, b)| apart(a, b) < 15.0); s.dials.clear();
            if near { affect(me, AID[0]); if best >= 0.5 { affect(me, AID[1]) } if best >= FULL { affect(me, AID[2]) } }
        }
    }
}
/// Dials to draw: position on screen and filling, of this computer's hero.
pub unsafe fn dials() -> Vec<([f32; 3], f32, usize)> {
    let Some((at, dials)) = SHOWN.lock().ok().and_then(|d| d.clone()) else { return vec![] }; if at.elapsed().as_secs_f32() > 0.25 { return vec![] }
    crowd().into_iter().filter_map(|c| Some((chest(c)?, *dials.get(&(c as usize))?, c as usize))).collect()
}

// ---- Duchess: Restage -----------------------------------------------------------------------------------------
/// What an enemy took in an instant: health, poise, and the seven status gauges (poison, rot, bleed, death, frost, sleep, madness).
#[derive(Clone, Copy)]
pub struct Hurt { pub at: Instant, pub life: i32, pub poise: f32, pub build: [i32; 7] }
/// Poise and status gauges of a character: they go down from their maximum to zero.
pub unsafe fn state(c: *mut u8) -> (f32, [i32; 7]) {
    let all = *(c.add(0x190) as *const *const *const u8); let (poise, resist) = (*all.add(8), *all.add(4));
    (if poise.is_null() { 0.0 } else { (poise.add(0x10) as *const f32).read_unaligned() }, if resist.is_null() { [0; 7] } else { (resist.add(0x10) as *const [i32; 7]).read_unaligned() })
}
struct Echo { due: Instant, who: usize, hurt: Hurt, share: f32, floor: i32 }
static ECHOES: Mutex<Vec<Echo>> = Mutex::new(vec![]);
const FLASH: i32 = 9700681;                                   // flash of a replayed hit
/// Plans to replay `past`, in the order and at the pace the hits were landed.
pub fn echo(who: usize, past: &[Hurt], share: f32, floor: i32) {
    let (Ok(mut all), Some(first)) = (ECHOES.lock(), past.iter().map(|h| h.at).min()) else { return }; let now = Instant::now();
    for h in past { all.push(Echo { due: now + Duration::from_secs_f32(phantom::FADE) + h.at.duration_since(first), who, hurt: *h, share, floor }) }
}
/// Lands the hits that are due. `known` receives what was dealt: a Restage does not repeat itself.
pub unsafe fn echoes(mut known: impl FnMut(usize, i32)) {
    let due: Vec<Echo> = { let Ok(mut all) = ECHOES.lock() else { return }; if all.is_empty() { return } let now = Instant::now(); let (go, stay) = all.drain(..).partition(|e| e.due <= now); *all = stay; go };
    if due.is_empty() { return } let present = crowd();
    for e in due {
        let c = e.who as *mut u8; if !present.contains(&c) || !foe(c) { continue } let Some(h) = vitality(c) else { continue };
        let blow = (e.hurt.life as f32 * e.share) as i32; if blow > 0 && *h > e.floor { let new = (*h - blow).max(e.floor); known(e.who, *h - new); *h = new }
        let all = *(c.add(0x190) as *const *const *mut u8); let (poise, resist) = (*all.add(8), *all.add(4));
        if !poise.is_null() && e.hurt.poise > 0.0 { let p = poise.add(0x10) as *mut f32; if *p > 0.0 { *p = (*p - e.hurt.poise * e.share).max(0.1) } }
        if !resist.is_null() { for k in 0..7 { let b = (resist.add(0x10) as *mut i32).add(k); if e.hurt.build[k] > 0 && *b > 1 { *b = (*b - (e.hurt.build[k] as f32 * e.share) as i32).max(1) } } }
        cure(c, FLASH); affect(c, FLASH);
    }
}

/// At every frame of this computer's player.
pub unsafe fn tick(dt: f32) { let Some(me) = player() else { return }; song(me); study(me, dt) }
