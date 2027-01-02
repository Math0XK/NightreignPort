//! Powers that Nightreign's engine computes itself and Elden Ring ignores: the Scholar's Analyse, the Recluse's blood marks,
//! Communion and the Duchess's Restage.
//!
//! In co-op, each computer redoes these computations for every hero, from their moves: nothing is sent, and each one only heals
//! its own hero.
use super::*;
use allies::{apart, crossing, foe, girth, moves, place, session};
use std::{sync::atomic::AtomicBool, time::Duration};

/// Gives an effect to a character: (character, number, without telling the other computers). Each one already does it on its side.
pub static GIVE: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn affect(c: *mut u8, id: i32) {
    let f = GIVE.load(Relaxed); if f == 0 || worn(c, |e| e == id).is_some() { return }
    std::mem::transmute::<usize, unsafe extern "C" fn(*mut u8, i32, bool) -> usize>(f)(c, id, true);
}
/// The same, for this computer's hero, and the other computers are told.
pub unsafe fn tell(me: *mut u8, id: i32) {
    let f = GIVE.load(Relaxed); if f == 0 || worn(me, |e| e == id).is_some() { return }
    std::mem::transmute::<usize, unsafe extern "C" fn(*mut u8, i32, bool) -> usize>(f)(me, id, false);
}
pub unsafe fn cure(c: *mut u8, id: i32) { relics::remove(c, id); }
unsafe fn heal(c: *mut u8, percent: i32) { if let Some(h) = vitality(c) { let full = *h.add(1); if *h > 0 { *h = (*h + (full * percent / 100).max(1)).min(full) } } }

// ---- Recluse: her cocktails and Soulblood Song grow like a staff's spells -----------------------------------------
/// In Nightreign the level strengthens them, there are no weapon upgrades. Here they follow the hero's level or the upgrade of the staff in hand, whichever
/// is further along. Their damage is changed in the game's own table: an effect on the hero would strengthen her ordinary spells too.
pub const SONG: i32 = 900_000_300;                            // the burst of Soulblood Song (skilldata.atk_id)
const COCKTAILS: std::ops::Range<i32> = 80_000..83_000;
const GROWTH: f32 = 2.4;                                      // the Song, at level 121 or +25: x 3.4, what a staff's sorcery scaling gains
const MIXED: f32 = 3.2;                                       // the cocktails: x 4.2
/// Nightreign's levels make a hero hit much harder than Elden Ring's, for enemies with the same defence. Left as they are, the small repeated hits of a cocktail
/// (25 to 55 points) hardly get through it: 5 points out of 60. The smaller the hit, the more it is raised; the largest, 1205, stays as it is.
fn lift(hit: f32) -> f32 { (700.0 / hit).powf(0.3).max(1.0) }
const VIGOR: f32 = 1.5;                                       // the Song: on top of Nightreign's strength
const BASES: [usize; 5] = [200, 202, 204, 206, 396];            // EquipParamWeapon: base attack of each element
const STAFF: f32 = 25.0;                                      // that of the Recluse's staff
static BREWED: Mutex<Vec<(usize, u16, bool)>> = Mutex::new(vec![]);          // fields, original value, is it the Song?
/// How far a weapon is upgraded, from 0 to 1.
unsafe fn honed(weapon: i32) -> f32 {
    let base = weapon - weapon % 100; let far = bosses::table(4).and_then(|t| bosses::row(t, base)).is_some_and(|r| (r.add(628) as *const i32).read_unaligned() > 0);
    ((weapon % 100) as f32 / if far { 25.0 } else { 10.0 }).clamp(0.0, 1.0)
}
/// Strength of a weapon, upgrades included, compared with the Recluse's staff when she starts: in Nightreign the Song strikes with a hidden weapon, whatever she
/// holds. A staff ends at x 1.75, the other weapons around x 2.45.
unsafe fn might(weapon: i32) -> f32 {
    let base: u32 = bosses::table(4).and_then(|t| bosses::row(t, weapon - weapon % 100)).map_or(0, |r| BASES.iter().map(|&o| (r.add(o) as *const u16).read_unaligned() as u32).sum());
    if base == 0 { return 1.0 }
    base as f32 / STAFF * (1.0 + if weapon / 1_000_000 == 33 { 0.75 } else { 1.45 } * honed(weapon))
}
/// What the game multiplies an attack's own strength by: the upgrades of the left weapon, whatever fires the attack (x 1 to x 4; measured with every grip).
unsafe fn gain(weapon: i32) -> f32 {
    let Some(r) = bosses::table(4).and_then(|t| bosses::row(t, weapon - weapon % 100)) else { return 1.0 };
    let rank = (r.add(218) as *const i16).read_unaligned() as i32 + weapon % 100;
    bosses::table(6).and_then(|t| bosses::row(t, rank)).map_or(1.0, |r| (r.add(124) as *const f32).read_unaligned()).clamp(0.1, 10.0)
}
/// Returns the growth reached, in hundredths.
pub unsafe fn brew(level: i32) -> i32 {
    let (Ok(mut all), Some(t)) = (BREWED.lock(), bosses::table(3)) else { return 0 };
    if all.is_empty() {
        for id in COCKTAILS { if let Some(r) = bosses::row(t, id) { for o in (80..88).step_by(2) { let p = r.add(o) as *const u16; if p.read_unaligned() > 0 { all.push((p as usize, p.read_unaligned(), false)) } } } }
        if let Some(r) = bosses::row(t, SONG) { for o in [62, 64, 66, 68, 390] { let p = r.add(o) as *const u16; all.push((p as usize, p.read_unaligned(), true)) } }
    }
    let staff = (0..2).filter_map(|h| spells::arm(h)).filter(|w| w / 1_000_000 == 33).map(|w| honed(w)).fold(0.0, f32::max);
    let far = staff.max(((level - 1) as f32 / 120.0).clamp(0.0, 1.0)); let (g, mixed) = (1.0 + GROWTH * far, 1.0 + MIXED * far);
    let borrowed = spells::arm(1).map_or(1.0, |w| might(w));         // the Song already has the strength of the weapon in hand
    let gained = spells::arm(0).map_or(1.0, |w| gain(w));           // and the cocktails would follow the left hand: a greatshield alone made them x 3.9
    for (p, was, song) in all.iter() {
        let v = (*was as f32 * if *song { VIGOR * g / borrowed } else { lift(*was as f32) * mixed / gained }).round().min(65535.0) as u16; let p = *p as *mut u16; if p.read_unaligned() != v { p.write_unaligned(v) }
    }
    (mixed * 100.0) as i32
}

// ---- Recluse: hitting a marked enemy heals ----------------------------------------------------------------------
const BLOOD: i32 = 706100;                                    // blood mark
const GAIN: [i32; 2] = [706110, 706120];                      // red flash; twenty focus points
pub const BOND: i32 = 708110;                                 // heroes linked by Communion (see share)
const REST: f32 = 0.2;                                        // two heals cannot follow each other any closer
static CURED: Mutex<Option<Instant>> = Mutex::new(None);
/// `foe` just lost health to a hit from this computer's hero, or their spirit.
pub unsafe fn struck(me: *mut u8, foe: *mut u8) {
    if worn(foe, |e| e == WEAK).is_some() { cure(foe, WEAK); affect(foe, SHATTER) }
    if worn(foe, |e| e == BLOOD).is_none() { return }
    let Ok(mut last) = CURED.lock() else { return }; if last.is_some_and(|t| t.elapsed().as_secs_f32() < REST) { return } *last = Some(Instant::now());
    heal(me, 3); for e in GAIN { affect(me, e) }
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
/// While they observe, a dial fills up for each character in the lens. All the values are Nightreign's (PlayerCommonParam, its curves 80
/// and 81, MenuCommonParam) and so are the rules, read in its code. On firing, every tier reached applies, not only the last one: the enemy hits less
/// hard, twice so past half a dial, and becomes vulnerable to the next hit once full; for their own side, stamina, then an instant without damage.
const LOW: i32 = 708000; const HIGH: i32 = 708010;            // weakened attack: any dial, over half
const WEAK: i32 = 708020; const SHATTER: i32 = 708021;        // full dial: the next hit hurts much more
const AID: [i32; 3] = [708031, 708041, 708050];
const FULL: f32 = 0.999;
/// Tier of a dial: 1, 2 from half, 3 once full.
pub fn tier(full: f32) -> i32 { 1 + (full >= 0.5) as i32 + (full >= FULL) as i32 }
/// A dial: filling; last time its bearer was in the lens, and at what distance.
#[derive(Clone, Copy)]
struct Dial { full: f32, lit: Instant, far: f32 }
/// `kinds`: the kinds of enemies already analyzed. Each makes every dial start one hundredth higher, up to half.
struct Study { seen: Instant, at: (i32, f32), dials: HashMap<usize, Dial>, kinds: Vec<i32>, fired: Option<Instant> }
static STUDY: Mutex<Option<HashMap<usize, Study>>> = Mutex::new(None);
/// Part of a dial filled per second at this distance: twice as fast with one or two enemies in the lens (allies do not count), and twice again while
/// its bearer is open to a counter-hit, in the middle of an attack.
fn pace(far: f32, enemies: usize, open: bool) -> f32 {
    let near = if far < 12.0 { 4.0 - far / 4.0 } else if far < 20.0 { 1.0 } else { (1.0 - (far - 20.0) * 0.04).max(0.2) };
    near * if (1..3).contains(&enemies) { 0.2 } else { 0.1 } * if open { 2.0 } else { 1.0 }
}
const COUNTER: [i32; 2] = [31, 45];                           // effects of state 110, given by the attacks themselves
const FADING: f32 = 0.08;                                     // part of a dial lost per second out of the lens, view open or not
const BLINK: f32 = 0.25;                                      // a target hidden for less than this has not left the lens
const HOLD: f32 = 0.6;                                        // a dial stays on screen, and counts, this long after its bearer left the lens
const LENS: f32 = 0.73;                                       // the lens is still there this long after firing
const RIM: f64 = 620.0;                                       // radius of the lens, on a 1920 x 1080 screen
/// What the screen draws for one character: who, where, dial (none for an ally), distance, in the lens, just captured.
#[derive(Clone, Copy)]
pub struct Seen { pub who: usize, pub at: [f32; 3], pub full: Option<f32>, pub far: f32, pub lit: bool, pub caught: bool }
/// The lens of this computer's hero, for the screen: drawn on another thread, which must never wait nor miss a frame.
static SHOWN: Mutex<Option<(Instant, Vec<Seen>)>> = Mutex::new(None);
/// Does `hero` see `c`, with no wall between them? Returns its distance. For this computer's hero, the camera decides: `c` must be in the lens.
/// For the others, whose camera is unknown, it is in front of them.
unsafe fn sees(hero: *mut u8, c: *mut u8, own: bool) -> Option<f32> {
    let (p, q, b) = (place(hero)?, chest(c)?, physics(hero)?); let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z); let wide = girth(c).1;
    if flat > (if wide > 0.75 { 40.0 } else { 30.0 }) + wide { return None }
    if own { let (x, y) = hud::aim(q)?; if (x - 960.0).hypot(y - 540.0) > RIM { return None } }
    else { let (dx, dz) = facing(b); if (x * dx + z * dz) < 0.64 * flat { return None } }
    if RAY.load(Relaxed) != 0 && PHYSICS.load(Relaxed) != 0 && hit([p[0], p[1] + 1.5, p[2]], [x * 0.95, q[1] - p[1] - 1.5, z * 0.95]) { return None }
    Some((flat - wide).max(0.0))
}
unsafe fn study(me: *mut u8, dt: f32) {
    let Ok(mut all) = STUDY.lock() else { return }; let all = all.get_or_insert_with(HashMap::new); let heroes: Vec<_> = session().into_iter().chain([me]).collect();
    all.retain(|h, _| heroes.contains(&(*h as *mut u8)));
    for &hero in &heroes {
        // the view is open: one of these moves is progressing
        if let Some((n, _, _, t)) = moves(hero).into_iter().find(|m| (581000..581003).contains(&m.0)) {
            let s = all.entry(hero as usize).or_insert_with(|| Study { seen: Instant::now() - Duration::from_secs(9), at: (n, t), dials: HashMap::new(), kinds: vec![], fired: None });
            if s.at != (n, t) { s.at = (n, t); s.seen = Instant::now() }
        }
        let Some(s) = all.get_mut(&(hero as usize)) else { continue }; let since = |t: Instant| t.elapsed().as_secs_f32();
        let fire = crossing(hero, 9, 0.02, 1.0, |n, _| n == 581010); let aid = crossing(hero, 11, 0.02, 1.0, |n, _| n == 581020);
        let mut crowd = crowd(); for &h in &heroes { if !crowd.contains(&h) { crowd.push(h) } }
        let open = since(s.seen) < 0.2 && s.fired.map_or(true, |t| since(t) > LENS + 0.2);
        if open || !s.dials.is_empty() {
            s.dials.retain(|c, _| crowd.contains(&(*c as *mut u8)) && vitality(*c as *mut u8).is_some_and(|h| *h > 0));
            let floor = s.kinds.len().min(50) as f32 / 100.0; let now = Instant::now();
            if open { for &c in crowd.iter().filter(|c| **c != hero && (foe(**c) || heroes.contains(c))) {
                if let Some(far) = sees(hero, c, hero == me) { let d = s.dials.entry(c as usize).or_insert(Dial { full: floor, lit: now, far }); (d.lit, d.far) = (now, far) }
            } }
            let enemies = s.dials.iter().filter(|(c, d)| since(d.lit) < BLINK && foe(**c as *mut u8)).count();
            for (c, d) in s.dials.iter_mut() {
                let lit = open && since(d.lit) < BLINK; d.full = (d.full + dt * if lit { pace(d.far, enemies, worn(*c as *mut u8, |e| COUNTER.contains(&e)).is_some()) } else { -FADING }).clamp(floor, 1.0);
            }
            s.dials.retain(|_, d| d.full > floor || since(d.lit) < HOLD);
        }
        let ripe: Vec<_> = s.dials.iter().filter(|(_, d)| since(d.lit) < HOLD).map(|(c, d)| (*c as *mut u8, *d)).collect();
        if fire.is_some() {
            for &(c, d) in ripe.iter().filter(|r| foe(r.0)) { for (n, id) in (1..).zip([LOW, HIGH, WEAK]) { if tier(d.full) >= n { cure(c, id); affect(c, id) } } }
        }
        if aid.is_some() {
            let best = ripe.iter().map(|r| r.1.full).fold(0.0f32, f32::max); let near = place(hero).zip(place(me)).is_some_and(|(a, b)| apart(a, b) < 15.0);
            if near { for (n, id) in (1..).zip(AID) { if tier(best) >= n { cure(me, id); affect(me, id) } } }
        }
        let fired = fire.is_some() || aid.is_some();
        if hero == me { if let Ok(mut shown) = SHOWN.lock() {
            let best = ripe.iter().filter(|r| foe(r.0)).max_by(|a, b| a.1.full.total_cmp(&b.1.full)).map(|r| r.0);
            if open || fired { *shown = Some((Instant::now(), ripe.iter().filter_map(|&(c, d)| Some(Seen { who: c as usize, at: chest(c)?, full: foe(c).then_some(d.full), far: d.far,
                lit: since(d.lit) < BLINK, caught: fired && foe(c) && (fire.is_some() || best == Some(c)) })).collect())) }
            else if s.fired.is_some_and(|t| since(t) < LENS) { if let Some((at, all)) = shown.as_mut() { *at = Instant::now(); for d in all { if crowd.contains(&(d.who as *mut u8)) { if let Some(p) = chest(d.who as *mut u8) { d.at = p } } } } }
            else { *shown = None }
        } }
        if fired {
            for kind in ripe.iter().filter(|r| foe(r.0)).map(|r| (r.0.add(0x60) as *const i32).read_unaligned() / 10_000) { if !s.kinds.contains(&kind) { s.kinds.push(kind) } }
            s.dials.clear(); s.fired = Some(Instant::now());
        }
    }
}
/// The parry: the shield of a full dial (AID, third tier) takes one hit, whatever its strength, then breaks into a wave that strikes and staggers
/// everything around, and gives 50 of the 1000 points of the ultimate gauge. The damage is already nil: the game only reports the hit here.
const SHIELD: i32 = 708050; const WAVE: i32 = 708052;
static MET: AtomicBool = AtomicBool::new(false);
/// `from` just hit `who`, harmlessly or not. Only takes notes: the game is in the middle of the hit.
pub unsafe fn met(who: *mut u8, from: *mut u8) { if player() == Some(who) && foe(from) { MET.store(true, Relaxed) } }
unsafe fn parry(me: *mut u8) {
    if MET.swap(false, Relaxed) && worn(me, |e| e == SHIELD).is_some() { cure(me, SHIELD); affect(me, WAVE); allies::earn(5) }
}
/// Turns this computer's hero towards where the camera looks, by `most` degrees at most: in Nightreign, the lens is aimed with the camera.
pub unsafe fn gaze(most: f32) -> i32 {
    let (Some(b), Some((dx, dz))) = (body(), hud::heading()) else { return 0 }; let (x, z) = facing(b);
    let gap = (-dx).atan2(-dz) - (-x).atan2(-z); let gap = gap.sin().atan2(gap.cos()); let half = ((-x).atan2(-z) + gap.clamp(-most.to_radians(), most.to_radians())) / 2.0;
    (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]); gap.to_degrees() as i32
}
/// The lens to draw, while it is open: what is in it.
pub fn lens() -> Option<Vec<Seen>> { let (at, seen) = SHOWN.lock().ok()?.clone()?; (at.elapsed().as_secs_f32() < 0.25).then_some(seen) }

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
pub unsafe fn tick(dt: f32) { let Some(me) = player() else { return }; song(me); study(me, dt); parry(me) }
