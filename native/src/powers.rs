//! Pouvoirs que le moteur de Nightreign calcule lui-meme et qu'Elden Ring ignore : l'Analyse de l'Erudit, les marques de sang de l'Anachorete,
//! la Communion et la Repetition de la Duchesse.
//!
//! En cooperation, chaque ordinateur refait ces calculs pour tous les heros, d'apres leurs gestes : rien n'est envoye, et chacun ne soigne que
//! son propre heros.
use super::*;
use allies::{apart, crossing, foe, girth, moves, place, session};
use std::time::Duration;

/// Donne un effet a un personnage : (personnage, numero, sans prevenir les autres ordinateurs). Chacun le fait deja de son cote.
pub static GIVE: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn affect(c: *mut u8, id: i32) {
    let f = GIVE.load(Relaxed); if f == 0 || worn(c, |e| e == id).is_some() { return }
    std::mem::transmute::<usize, unsafe extern "C" fn(*mut u8, i32, bool) -> usize>(f)(c, id, true);
}
unsafe fn cure(c: *mut u8, id: i32) { relics::remove(c, id); }
unsafe fn heal(c: *mut u8, percent: i32) { if let Some(h) = vitality(c) { let full = *h.add(1); if *h > 0 { *h = (*h + (full * percent / 100).max(1)).min(full) } } }

// ---- Anachorete et Erudit : frapper un ennemi marque soigne -----------------------------------------------------------
const BLOOD: i32 = 706100;                                    // marque de sang
const GAIN: [i32; 2] = [706110, 706120];                      // eclat rouge ; vingt points de concentration
const BOND: i32 = 708110;                                     // heros lies par la Communion
const REST: f32 = 0.2;                                        // deux soins ne peuvent se suivre de plus pres
static CURED: Mutex<Option<Instant>> = Mutex::new(None);
/// `foe` vient de perdre de la vie sous un coup du heros de cet ordinateur, ou de son esprit.
pub unsafe fn struck(me: *mut u8, foe: *mut u8) {
    if worn(foe, |e| e == WEAK).is_some() { cure(foe, WEAK); affect(foe, SHATTER) }
    let blood = worn(foe, |e| e == BLOOD).is_some(); let bond = worn(foe, |e| e == LINKED).is_some() && worn(me, |e| e == BOND).is_some(); if !blood && !bond { return }
    let Ok(mut last) = CURED.lock() else { return }; if last.is_some_and(|t| t.elapsed().as_secs_f32() < REST) { return } *last = Some(Instant::now());
    if blood { heal(me, 3); for e in GAIN { affect(me, e) } }
    if bond { heal(me, 3) }
}
/// Chant du sang : l'Anachorete paie de sa vie, sans jamais en mourir, et marque les ennemis proches.
const PRICE: i32 = 15;                                        // pour cent de sa vie
unsafe fn song(me: *mut u8) {
    let ult = |n: i32, _: i32| (660000..661000).contains(&n);
    for hero in session().into_iter().chain([me]) {
        if crossing(hero, 10, 2.65, 3.0, ult).is_none() { continue } let Some(at) = place(hero) else { continue };
        if hero == me { if let Some(h) = vitality(me) { if *h > 2 { *h = (*h - *h.add(1) * PRICE / 100).max(2) } } }
        for c in crowd() { if foe(c) && place(c).is_some_and(|p| apart(p, at) < 30.0) { affect(c, BLOOD) } }
    }
}

// ---- Erudit : l'Analyse ---------------------------------------------------------------------------------------------
/// Tant qu'il observe, un cadran se remplit pour chaque personnage qu'il voit, plus vite de pres. Le resultat depend du cadran : l'ennemi attaque
/// moins fort, puis, cadran plein, devient vulnerable au prochain coup ; pour les siens, endurance, puis un instant sans degats.
const LOW: i32 = 708000; const HIGH: i32 = 708010;            // attaque affaiblie : cadran a moins, a plus de la moitie
const WEAK: i32 = 708020; const SHATTER: i32 = 708021;        // cadran plein : le prochain coup fait bien plus mal
const AID: [i32; 3] = [708031, 708041, 708050];
struct Study { seen: Instant, at: (i32, f32), dials: HashMap<usize, f32> }
static STUDY: Mutex<Option<HashMap<usize, Study>>> = Mutex::new(None);
fn pace(far: f32) -> f32 { if far < 6.0 { 1.0 / 2.0 } else if far < 14.0 { 1.0 / 3.5 } else { 1.0 / 6.0 } }
/// `c` est-il devant `hero`, a portee de vue, sans mur entre eux ? Rend sa distance.
unsafe fn sees(hero: *mut u8, c: *mut u8) -> Option<f32> {
    let (p, q, b) = (place(hero)?, chest(c)?, physics(hero)?); let (dx, dz) = facing(b); let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z);
    if flat > 25.0 + girth(c).1 || (x * dx + z * dz) < 0.64 * flat { return None }
    if RAY.load(Relaxed) != 0 && PHYSICS.load(Relaxed) != 0 && hit([p[0], p[1] + 1.5, p[2]], [x * 0.95, q[1] - p[1] - 1.5, z * 0.95]) { return None }
    Some((flat - girth(c).1).max(0.0))
}
unsafe fn study(me: *mut u8, dt: f32) {
    let Ok(mut all) = STUDY.lock() else { return }; let all = all.get_or_insert_with(HashMap::new); let heroes: Vec<_> = session().into_iter().chain([me]).collect();
    all.retain(|h, _| heroes.contains(&(*h as *mut u8)));
    for &hero in &heroes {
        // la vue est ouverte : l'un de ces gestes avance
        if let Some((n, _, _, t)) = moves(hero).into_iter().find(|m| (581000..581004).contains(&m.0)) {
            let s = all.entry(hero as usize).or_insert_with(|| Study { seen: Instant::now() - Duration::from_secs(9), at: (n, t), dials: HashMap::new() });
            if s.at != (n, t) { if s.seen.elapsed().as_secs_f32() > 1.0 { s.dials.clear() } s.at = (n, t); s.seen = Instant::now() }
            if s.seen.elapsed().as_secs_f32() < 0.2 {
                let mut now = HashMap::new();
                for c in crowd().into_iter().filter(|c| foe(*c)).chain(heroes.iter().copied().filter(|h| *h != hero)) {
                    let had = *s.dials.get(&(c as usize)).unwrap_or(&0.0);
                    let new = match sees(hero, c) { Some(far) => (had + dt * pace(far)).min(1.0), None => had - dt / 4.0 }; if new > 0.0 { now.insert(c as usize, new); }
                }
                s.dials = now;
            }
        }
        let Some(s) = all.get_mut(&(hero as usize)) else { continue };
        if crossing(hero, 9, 0.3, 1.0, |n, _| n == 581010).is_some() {
            for c in crowd() { let Some(d) = s.dials.get(&(c as usize)) else { continue }; if !foe(c) || *d < 0.05 { continue }
                affect(c, if *d < 0.5 { LOW } else { HIGH }); if *d >= 1.0 { cure(c, WEAK); affect(c, WEAK) } }
            s.dials.clear();
        }
        if crossing(hero, 11, 0.3, 1.0, |n, _| n == 581020).is_some() {
            let best = s.dials.values().fold(0.0f32, |a, b| a.max(*b)); let near = place(hero).zip(place(me)).is_some_and(|(a, b)| apart(a, b) < 15.0); s.dials.clear();
            if near { affect(me, AID[0]); if best >= 0.5 { affect(me, AID[1]) } if best >= 1.0 { affect(me, AID[2]) } }
        }
    }
}
/// Cadrans a dessiner : place a l'ecran et remplissage, du heros de cet ordinateur.
pub unsafe fn dials() -> Vec<([f32; 3], f32, usize)> {
    let (Ok(all), Some(me)) = (STUDY.try_lock(), player()) else { return vec![] }; let Some(s) = all.as_ref().and_then(|a| a.get(&(me as usize))) else { return vec![] };
    if s.seen.elapsed().as_secs_f32() > 0.25 { return vec![] }
    crowd().into_iter().filter_map(|c| Some((chest(c)?, *s.dials.get(&(c as usize))?, c as usize))).collect()
}

// ---- Duchesse : la Repetition -----------------------------------------------------------------------------------------
/// Ce qu'un ennemi a subi en un instant : vie, posture, et les sept jauges d'etat (poison, putrefaction, saignement, mort, gel, sommeil, folie).
#[derive(Clone, Copy)]
pub struct Hurt { pub at: Instant, pub life: i32, pub poise: f32, pub build: [i32; 7] }
/// Posture et jauges d'etat d'un personnage : elles descendent de leur maximum vers zero.
pub unsafe fn state(c: *mut u8) -> (f32, [i32; 7]) {
    let all = *(c.add(0x190) as *const *const *const u8); let (poise, resist) = (*all.add(8), *all.add(4));
    (if poise.is_null() { 0.0 } else { (poise.add(0x10) as *const f32).read_unaligned() }, if resist.is_null() { [0; 7] } else { (resist.add(0x10) as *const [i32; 7]).read_unaligned() })
}
struct Echo { due: Instant, who: usize, hurt: Hurt, share: f32, floor: i32 }
static ECHOES: Mutex<Vec<Echo>> = Mutex::new(vec![]);
pub const SPAN: (f32, f32) = (0.35, 1.2);                         // les trois secondes passees se rejouent en 1,2 s, comme le geste
const FLASH: i32 = 9700681;                                   // eclat d'un coup rejoue
/// Prevoit de rejouer `past`, dans l'ordre et au rythme ou les coups ont ete portes.
pub fn echo(who: usize, past: &[Hurt], share: f32, floor: i32) {
    let (Ok(mut all), Some(first)) = (ECHOES.lock(), past.iter().map(|h| h.at).min()) else { return }; let now = Instant::now();
    let long = now.duration_since(first).as_secs_f32().max(0.1);
    for h in past { let when = SPAN.0 + SPAN.1 * h.at.duration_since(first).as_secs_f32() / long; all.push(Echo { due: now + Duration::from_secs_f32(when), who, hurt: *h, share, floor }) }
}
/// Porte les coups arrives a leur heure. `known` recoit ce qui a ete inflige : une Repetition ne se repete pas elle-meme.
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

/// A chaque image du joueur de cet ordinateur.
pub unsafe fn tick(dt: f32) { let Some(me) = player() else { return }; song(me); study(me, dt) }
