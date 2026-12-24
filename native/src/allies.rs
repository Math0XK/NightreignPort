//! Ce que cet ordinateur voit des autres joueurs, et ce qu'il en deduit.
//!
//! En cooperation, un effet que le script d'un joueur donne aux autres n'arrive jamais chez eux : seuls leurs gestes, leur place et leur vie
//! traversent le reseau. Chaque ordinateur regarde donc lui-meme les autres heros : qui est debout, qui le releve en frappant, qui lance une
//! technique ultime. Rien n'est envoye, et chacun arrive aux memes conclusions avec la meme version du mod.
use super::*;
use std::sync::atomic::AtomicUsize;

/// Liste des joueurs de la session, avant le joueur local dans le meme tableau ; six places, la premiere est la notre.
const SESSION: usize = 0xD628;
#[cfg(feature = "essai")]
static FAKE: AtomicUsize = AtomicUsize::new(0);           // un personnage du jeu qui tient lieu d'allie

pub unsafe fn session() -> Vec<*mut u8> {
    let Some(me) = player() else { return vec![] }; let world = *(WORLD.load(Relaxed) as *const *mut u8);
    let set = world.add(PLAYER.load(Relaxed) - SESSION); let room = (set.add(0x10) as *const u32).read_unaligned() as usize;
    let list = *(set.add(0x18) as *const *const *mut u8); if list.is_null() || room > 16 { return vec![] }
    #[allow(unused_mut)]
    let mut all: Vec<*mut u8> = (0..room).map(|k| *list.add(2 * k)).filter(|c| !c.is_null() && *c != me && !phantom::is(*c) && physics(*c).is_some()).collect();
    #[cfg(feature = "essai")]
    { let f = FAKE.load(Relaxed) as *mut u8; if !f.is_null() && crowd().contains(&f) { all.push(f) } }
    all
}

/// Morceaux d'animation joues dernierement : (numero sans la categorie, categorie, debut, fin), du plus recent au plus ancien.
pub unsafe fn moves(c: *mut u8) -> Vec<(i32, i32, f32, f32)> {
    let m = *((*(c.add(0x190) as *const *mut u8)).add(0x18) as *const *mut u8); if m.is_null() { return vec![] }
    let last = (m.add(0xC0) as *const u32).read_unaligned() as usize;
    (1..=6).map(|k| { let e = m.add(0x20 + 16 * ((last + 20 - k) % 10)); let n = (e as *const i32).read_unaligned(); let t = |o| (e.add(o) as *const f32).read_unaligned(); (n % 1_000_000, n / 1_000_000, t(4), t(8)) }).collect()
}
pub unsafe fn place(c: *mut u8) -> Option<[f32; 3]> { Some((physics(c)?.add(0x70) as *const [f32; 3]).read_unaligned()) }
pub fn apart(a: [f32; 3], b: [f32; 3]) -> f32 { ((a[0] - b[0]).powi(2) + (a[1] - b[1]).powi(2) + (a[2] - b[2]).powi(2)).sqrt() }

/// Un geste de `c` passe-t-il en ce moment son instant `at` ? Une seule fois par passage : `key` distingue les questions.
static SEEN: Mutex<Option<HashMap<(usize, i32), Instant>>> = Mutex::new(None);
pub unsafe fn crossing(c: *mut u8, key: i32, at: f32, rest: f32, wanted: impl Fn(i32, i32) -> bool) -> Option<i32> {
    let (n, ..) = moves(c).into_iter().find(|(n, cat, from, to)| *from <= at && *to > at && to - from < 0.5 && wanted(*n, *cat))?;
    let Ok(mut seen) = SEEN.lock() else { return None }; let seen = seen.get_or_insert_with(HashMap::new); let now = Instant::now();
    if seen.get(&(c as usize, key)).is_some_and(|t| t.elapsed().as_secs_f32() < rest) { return None }
    seen.insert((c as usize, key), now); Some(n)
}

const BOWS: [i32; 6] = [44, 45, 46, 50, 51, 272];         // categories des arcs et des arbaletes : ils touchent de loin
/// Un coup fort (attaque lourde, chargee, ou lourde en sautant) releve deux fois plus vite, comme dans Nightreign.
fn weight(n: i32) -> i32 { if (30000..45000).contains(&n) && (n % 1000 / 100 == 5 || n / 1000 % 2 == 1 && n % 1000 / 100 == 2) { 2 } else { 1 } }
/// Coups que mes allies viennent de porter a mon corps : une attaque dirigee vers lui, a portee. Une technique ultime releve d'un coup : celle du
/// Gardien la ou il retombe, celle d'OEil percant tout le long de sa fleche.
unsafe fn blows() -> i32 {
    let Some(at) = player().and_then(|p| place(p)) else { return 0 }; let mut n = 0;
    for c in session() {
        let (Some(p), Some(b)) = (place(c), physics(c)) else { continue }; let (dx, dz) = facing(b);
        let (x, y, z) = (at[0] - p[0], at[1] - p[1], at[2] - p[2]); let flat = x.hypot(z); let front = if flat < 0.05 { 1.0 } else { (x * dx + z * dz) / flat };
        let near = y.abs() < 2.5 && (flat < 1.2 || flat < 3.5 && front > 0.5); let aimed = y.abs() < 6.0 && flat < 25.0 && front > 0.97;
        let swing = |n: i32, _: i32| (30000..45000).contains(&n) || (510000..526000).contains(&n) || (540000..550000).contains(&n) || (570000..580000).contains(&n);
        if let Some(k) = near.then(|| crossing(c, 1, 0.3, 0.25, swing)).flatten() { n += weight(k) }
        else if aimed && crossing(c, 1, 0.6, 0.25, |n, cat| (45000..46000).contains(&n) || (30000..45000).contains(&n) && BOWS.contains(&cat)).is_some() { n += 1 }
        if y.abs() < 6.0 && flat < 25.0 && front > 0.95 && crossing(c, 12, 0.3, 1.0, |n, _| n == 500005 || n == 505005).is_some() { n += 1 }        // grappin du Rodeur
        if flat < 12.0 && crossing(c, 2, 0.06, 2.0, |n, _| n == 610012).is_some() { n += 9 }                                   // le Gardien touche terre
        if flat < 80.0 && front > 0.97 && crossing(c, 2, 0.06, 2.0, |n, _| n == 620005).is_some() { n += 9 }
        if flat < 9.0 && crossing(c, 2, 0.6, 2.0, |n, _| (600000..700000).contains(&n) && !(610000..640000).contains(&n)).is_some() { n += 9 }        // celle de la Duchesse ne frappe pas
    }
    // les esprits de la Revenante relevent aussi : elle, et ses allies
    for c in crowd() {
        if !kin(c) { continue } let Some(p) = place(c) else { continue };
        if apart(p, at) < girth(c).1 + 4.0 && crossing(c, 1, 0.5, 0.25, |n, _| (3000..4000).contains(&n)).is_some() { n += 1 }
    }
    n
}

pub unsafe fn ask(what: i32, _x: i32) -> i32 {
    let Some(at) = player().and_then(|p| place(p)) else { return 0 };
    let near = |far: f32| session().into_iter().filter(move |c| place(*c).is_some_and(|p| apart(p, at) < far));
    match what {
        0 => near(100.0).filter(|c| vitality(*c).is_some_and(|h| *h > 1)).count() as i32,           // allies debout
        1 => blows(),
        2 => near(45.0).filter(|c| crossing(*c, 3, 0.1, 3.0, |n, _| (600000..690000).contains(&n)).is_some()).count() as i32,       // technique ultime d'un allie
        3 => near(30.0).filter(|c| crossing(*c, 4, 1.4, 3.0, |n, _| (650000..660000).contains(&n)).is_some()).count() as i32,       // Marche immortelle
        5 => player().map_or(0, |p| moves(p)[0].0),                                                     // mon geste
        6 => player().map_or(0, |p| (moves(p)[0].3 * 1000.0) as i32),                                   // depuis combien de temps (ms)
        7 => session().len() as i32,
        8 => player().map_or(0, |p| moves(p)[0].1),                                                     // sa categorie : l'arme
        9 => near(30.0).filter(|c| worn(*c, |e| e == _x).is_some() && crossing(*c, _x, if _x == PACT { 1.4 } else { 0.3 }, 3.0, |n, _| if _x == PACT { (650000..660000).contains(&n) } else { n == 581020 }).is_some()).count() as i32,
        #[cfg(feature = "essai")]
        98 => { FAKE.store(player().map_or(0, |p| p as usize), Relaxed); 1 }                             // mes propres coups, comme ceux d'un allie
        #[cfg(feature = "essai")]
        99 => { let far = |c: *mut u8| place(c).map_or(1e9, |p| apart(p, at)); let mut all: Vec<_> = crowd().into_iter().filter(|c| Some(*c) != player() && ((c.add(0x60) as *const i32).read_unaligned() - _x).abs() < 64).collect();       // les nombres du script sont arrondis
                all.sort_by(|a, b| far(*a).total_cmp(&far(*b))); FAKE.store(all.first().map_or(0, |c| *c as usize), Relaxed); all.len() as i32 }
        _ => 0,
    }
}

/// Reliques qu'un allie peut porter, vues a leur effet (tools/relics.py) : la famille et ses allies renforces ; Repetitions plus fortes ou de plus.
const PACT: i32 = 9700623;
const CROWN: i32 = 9700613;
const DEW: i32 = 9700614;
/// Un joueur de la partie porte-t-il cet effet ?
pub unsafe fn wears(id: i32) -> bool { session().into_iter().chain(player()).any(|c| worn(c, |e| e == id).is_some()) }
/// Retient l'endroit ou se tient le heros (la stele), ou dit a combien de centimetres il en est.
static SPOT: Mutex<Option<([f32; 3], [f32; 3])>> = Mutex::new(None);
pub unsafe fn spot(set: bool) -> i32 {
    let (Ok(mut s), Some(at)) = (SPOT.lock(), player().and_then(|p| place(p))) else { return 99999 }; let now = drift();
    if set { *s = Some((at, now)); return 0 }
    s.map_or(99999, |(p, base)| (apart(moved(p, base, now), at) * 100.0).min(99999.0) as i32)
}

/// Jauge de la technique ultime de chaque heros, en dixiemes : le script repart de zero a chaque repos ou voyage, pas la DLL.
static GAUGES: [AtomicI32; 11] = [const { AtomicI32::new(-1) }; 11];
pub fn gauge(hero: i32, new: i32) -> i32 { let Some(g) = GAUGES.get(hero as usize) else { return -1 }; if new >= 0 { g.store(new, Relaxed) } g.load(Relaxed) }

/// Vitesse horizontale, en cm/s, du personnage `c` (celui d'un autre joueur aussi), moyennee sur un quart de seconde.
static PACES: Mutex<Option<HashMap<usize, (Instant, [f32; 3], f32)>>> = Mutex::new(None);
pub unsafe fn pace(c: *mut u8) -> i32 {
    let (Ok(mut all), Some(at)) = (PACES.lock(), place(c)) else { return 0 }; let all = all.get_or_insert_with(HashMap::new);
    if all.len() > 64 { all.clear() }
    let e = all.entry(c as usize).or_insert((Instant::now(), at, 0.0)); let dt = e.0.elapsed().as_secs_f32();
    if dt > 1.0 { *e = (Instant::now(), at, 0.0) } else if dt > 0.12 { let v = (at[0] - e.1[0]).hypot(at[2] - e.1[2]) / dt; *e = (Instant::now(), at, if v > 25.0 { e.2 } else { (e.2 + 2.0 * v) / 3.0 }) }
    (e.2 * 100.0) as i32
}

// ---- grappin du Rodeur ----------------------------------------------------------------------------------------------
/// Taille d'un corps : (hauteur, rayon) ; un personnage de grande taille ne se laisse pas tirer, c'est le Rodeur qui va a lui.
pub unsafe fn girth(c: *mut u8) -> (f32, f32) { physics(c).map_or((1.5, 0.4), |b| ((b.add(0x2E0) as *const f32).read_unaligned(), (b.add(0x2E4) as *const f32).read_unaligned())) }
pub unsafe fn team(c: *mut u8) -> u8 { *c.add(0x6C) }
pub unsafe fn foe(c: *mut u8) -> bool { !matches!(team(c), 0 | 1 | 2 | 26 | 47) && !FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) && vitality(c).is_some_and(|h| *h > 0) }
unsafe fn large(c: *mut u8) -> bool { let (tall, wide) = girth(c); tall > 2.65 || wide > 0.75 || team(c) == 7 }
/// L'ennemi que `hero` a devant lui, a portee de chaine.
unsafe fn hooked(hero: *mut u8) -> Option<*mut u8> {
    let (p, b) = (place(hero)?, physics(hero)?); let (dx, dz) = facing(b); let mut best = None;
    for c in crowd() {
        if c == hero || !foe(c) { continue } let Some(q) = place(c) else { continue }; let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z).max(0.01);
        let front = (x * dx + z * dz) / flat; let wide = girth(c).1; if flat - wide > 15.0 || (q[1] - p[1]).abs() > 6.0 || (x * dz - z * dx).abs() > wide + 1.2 || front < 0.5 { continue }
        if RAY.load(Relaxed) != 0 && PHYSICS.load(Relaxed) != 0 && hit([p[0], p[1] + 1.2, p[2]], [x * 0.95, q[1] - p[1] + girth(c).0 * 0.6 - 1.2, z * 0.95]) { continue }        // un mur entre les deux
        let rank = flat * (3.0 - 2.0 * front); if best.map_or(true, |(r, _)| rank < r) { best = Some((rank, c)) }
    }
    best.map(|b| b.1)
}
/// Sorte de prise, comme dans Nightreign : 21 l'ennemi est tire, 20 il est trop lourd et le heros va a lui, 0 personne.
static PREY: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn hook() -> i32 {
    let Some(c) = player().and_then(|p| hooked(p)) else { PREY.store(0, Relaxed); return 0 }; PREY.store(c as usize, Relaxed); if large(c) { 20 } else { 21 }
}

/// Un corps peut-il passer de `a` a `b` ? Rayons a hauteur de cuisse et de tete, au centre et sur les deux flancs ; le jeu fait franchir le reste.
unsafe fn passes(a: [f32; 3], b: [f32; 3], wide: f32) -> bool {
    let (x, y, z) = (b[0] - a[0], b[1] - a[1], b[2] - a[2]); let flat = x.hypot(z); if flat < 0.001 { return true }
    let (ux, uz) = (x / flat, z / flat); let far = flat + wide;
    [0.7, 1.45].iter().all(|h| [-0.7, 0.0, 0.7].iter().all(|s| !hit([a[0] - uz * s * wide, a[1] + h, a[2] + ux * s * wide], [ux * far, y, uz * far])))
}
unsafe fn floor(p: [f32; 3], down: f32) -> bool { hit([p[0], p[1] + 0.6, p[2]], [0.0, -0.6 - down, 0.0]) }

/// Pendant le geste de traction, chaque ordinateur rapproche l'ennemi du Rodeur, ou qu'il joue : celui qui commande l'ennemi fait foi.
unsafe fn haul(dt: f32) {
    let Some(me) = player() else { return };
    for hero in session().into_iter().chain([me]) {
        if !moves(hero).iter().any(|(n, _, _, t)| (*n == 500005 || *n == 505005) && *t < 0.6) { continue }
        let Some(c) = hooked(hero) else { continue }; if large(c) { continue }
        let (Some(p), Some(q), Some(b)) = (place(hero), place(c), physics(c)) else { continue };
        let (x, z) = (p[0] - q[0], p[2] - q[2]); let flat = x.hypot(z); let (_, wide) = girth(c); let left = flat - wide - 1.1; if left < 0.05 { continue }
        let step = (30.0 * dt).min(left); let to = [q[0] + x / flat * step, q[1] + ((p[1] - q[1]) * step / flat).max(0.0), q[2] + z / flat * step];
        if passes(q, to, wide.min(0.4)) && (floor(p, 1.0) || floor(to, 2.5)) { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to) }
    }
}
/// Le heros file vers l'ennemi trop lourd, si la voie est libre et qu'un sol l'attend, puis reste au contact : l'elan du geste le ferait passer au travers.
/// `t` : temps du geste (ms), `dt` : 0 pendant l'arret. Rend 1 une fois arrive.
pub unsafe fn fly(t: i32, dt: f32) -> i32 {
    let c = PREY.load(Relaxed) as *mut u8; if c.is_null() || !crowd().contains(&c) || t < 150 && dt > 0.0 { return 0 }
    let (Some(p), Some(q), Some(b)) = (player().and_then(|p| place(p)), place(c), body()) else { return 0 }; let (_, wide) = girth(c);
    let (x, z) = (q[0] - p[0], q[2] - p[2]); let flat = x.hypot(z); let near = wide + 1.0; let left = flat - near;
    if left < 0.1 && flat > 0.1 { (b.add(0x70) as *mut [f32; 3]).write_unaligned([q[0] - x / flat * near, p[1], q[2] - z / flat * near]); return 1 }
    if t > 1100 || dt <= 0.0 { return 0 }
    let stop = [p[0] + x / flat * left, q[1], p[2] + z / flat * left]; if !floor(stop, 4.0) { PREY.store(0, Relaxed); return 1 }
    let step = (24.0 * dt).min(left); let to = [p[0] + x / flat * step, p[1] + (q[1] - p[1]).clamp(-0.5, 3.0) * step / flat, p[2] + z / flat * step];
    if passes(p, stop, 0.3) { (b.add(0x70) as *mut [f32; 3]).write_unaligned(to); risk(); 0 } else { PREY.store(0, Relaxed); 1 }
}

// ---- famille de la Revenante ------------------------------------------------------------------------------------------
unsafe fn kin(c: *mut u8) -> bool { FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) && vitality(c).is_some_and(|h| *h > 0) }
/// Pose l'esprit `s` au contact de `goal`, tourne vers lui, du cote d'ou vient `from`.
unsafe fn beside(s: *mut u8, goal: *mut u8, from: [f32; 3]) -> bool {
    let (Some(q), Some(b)) = (place(goal), physics(s)) else { return false }; if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return false }
    let (x, z) = (from[0] - q[0], from[2] - q[2]); let flat = x.hypot(z); let (x, z) = if flat < 0.1 { (1.0, 0.0) } else { (x / flat, z / flat) }; let far = girth(goal).1 + girth(s).1 + 0.7;
    for turn in [0.0f32, 40.0, -40.0, 80.0, -80.0, 125.0, -125.0, 180.0] {
        let (sin, cos) = turn.to_radians().sin_cos(); let way = [x * cos - z * sin, 0.0, z * cos + x * sin];
        if hit([q[0], q[1] + 0.9, q[2]], way.map(|v| v * (far + 0.4))) { continue }                  // un mur
        let Some(down) = reach([q[0] + way[0] * far, q[1] + 1.2, q[2] + way[2] * far], [0.0, -1.0, 0.0], 0.05, 3.5) else { continue };
        let half = way[0].atan2(way[2]) / 2.0;                                                    // il regarde vers -way
        (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]);
        (b.add(0x70) as *mut [f32; 3]).write_unaligned([q[0] + way[0] * far, q[1] + 1.25 - down, q[2] + way[2] * far]); return true
    }
    false
}
/// Un allie a terre : le mod lui laisse un seul point de vie.
unsafe fn fallen(at: [f32; 3], far: f32) -> Option<*mut u8> { session().into_iter().find(|c| vitality(*c).is_some_and(|h| *h == 1) && place(*c).is_some_and(|p| apart(p, at) < far)) }
/// L'esprit qui arrive surgit pres de la cible verrouillee : un ennemi, sinon un allie a terre. Rend 1 s'il y va.
pub unsafe fn join() -> i32 {
    let (Some(s), Some(at)) = (ghost(), player().and_then(|p| place(p))) else { return 0 };
    let goal = crowd().into_iter().find(|c| *c.add(0xC9) != 0 && foe(*c) && place(*c).is_some_and(|p| apart(p, at) < 40.0)).or_else(|| fallen(at, 30.0));
    goal.is_some_and(|g| beside(s, g, at)) as i32
}
/// L'esprit au secours d'un heros a terre : la Revenante (`down`), sinon un allie proche de lui. Rend 1 s'il le rejoint, 2 s'il est a portee de le relever ;
/// `blow` : il se tourne alors vers lui et frappe (voir family.py).
const STRIKE: i32 = 9_700_680;
pub unsafe fn duty(down: bool, blow: bool) -> i32 {
    let Some(s) = ghost().filter(|c| kin(*c)) else { return 0 }; let Some(at) = place(s) else { return 0 };
    let Some(goal) = (if down { player() } else { fallen(at, 25.0) }) else { return 0 }; let Some(p) = place(goal) else { return 0 };
    if apart(p, at) > girth(s).1 + 3.5 { return beside(s, goal, at) as i32 }
    if blow { if let Some(b) = physics(s) {
        let half = (at[0] - p[0]).atan2(at[2] - p[2]) / 2.0; (b.add(0x50) as *mut [f32; 4]).write_unaligned([0.0, half.sin(), 0.0, half.cos()]); powers::affect(s, STRIKE)
    } }
    2
}

// ---- Duchesse ---------------------------------------------------------------------------------------------------------
/// Repetition : la moitie de ce que les ennemis proches ont subi depuis trois secondes, quelle qu'en soit la source, leur est infligee de nouveau,
/// coup apres coup (powers::echo).
const AGAIN: (f32, f32, f32) = (3.0, 0.5, 15.0);          // secondes, part, distance a la Duchesse (m)
struct Past { mine: bool, life: i32, poise: f32, build: [i32; 7], hurts: Vec<powers::Hurt> }
static LOSSES: Mutex<Option<HashMap<usize, Past>>> = Mutex::new(None);
/// Le numero que le jeu donne a un personnage.
pub unsafe fn mark(c: *mut u8) -> u64 { (c.add(8) as *const u64).read_unaligned() }
/// Les coups du heros de cet ordinateur, ou de son esprit, depuis la derniere image : (victime, degats). Notes au moment ou le jeu les applique
/// (voir witness) : `part` est ce qui gere les degats de la victime, `from` l'attaquant.
static STRUCK: Mutex<Vec<(usize, i32)>> = Mutex::new(vec![]);
pub unsafe extern "system" fn blow(part: *mut u8, from: *mut u8, hit: *mut u8) {
    if part.is_null() || from.is_null() || hit.is_null() || player() != Some(from) && ghost() != Some(from) { return }
    let lost = (hit.add(0x228) as *const i32).read_unaligned(); if lost <= 0 { return }
    if let Ok(mut s) = STRUCK.lock() { if s.len() < 64 { s.push((*(part.add(8) as *const usize), lost)) } }
}
unsafe fn remember() {
    let Ok(mut all) = LOSSES.lock() else { return }; let mut before = all.take().unwrap_or_default(); let mut now = HashMap::new();
    let struck = STRUCK.lock().map(|mut s| std::mem::take(&mut *s)).unwrap_or_default();
    let level = player().map_or(1, |p| { let g = *(p.add(0x580) as *const *mut u8); if g.is_null() { 1 } else { (g.add(0x68) as *const i32).read_unaligned() } });
    for c in crowd() {
        let Some(h) = vitality(c) else { continue }; let known = before.remove(&(c as usize));
        if !foe(c) && !(*h <= 0 && known.is_some()) { continue } let (poise, build) = powers::state(c);
        let mut past = known.unwrap_or(Past { mine: false, life: *h, poise, build, hurts: vec![] }); let was = past.life;
        past.hurts.retain(|l| l.at.elapsed().as_secs_f32() < AGAIN.0);
        let hurt = powers::Hurt { at: Instant::now(), life: (was - *h).max(0), poise: (past.poise - poise).max(0.0), build: std::array::from_fn(|k| (past.build[k] - build[k]).max(0)) };
        if hurt.life > 0 || hurt.poise > 0.0 || hurt.build.iter().any(|b| *b > 0) { past.hurts.push(hurt) }
        let mine: i32 = struck.iter().filter(|(who, _)| *who == c as usize).map(|(_, lost)| *lost).sum();
        if mine > 0 && was > 0 { DEALT.fetch_add((mine.min(was) as f32 * 300.0 / (100 + 4 * level) as f32).min(1500.0) as i32 + if *h <= 0 { 500 } else { 0 }, Relaxed); }
        if mine > 0 && was > 0 { if let Some(me) = player() { powers::struck(me, c) } }
        let mine = mine > 0 || past.mine; if *h <= 0 { if mine && was > 0 { risen::slain(c) } continue }
        now.insert(c as usize, Past { mine, life: *h, poise, build, hurts: past.hurts });
    }
    *all = Some(now)
}
/// Ce que rapportent a la jauge de la technique ultime les degats du heros et de son esprit, en centiemes de point : trois points pour un coup
/// ordinaire (cent degats au niveau 1, quatre de plus a chaque niveau), cinq pour un ennemi tue. Remis a zero a chaque demande.
static DEALT: AtomicI32 = AtomicI32::new(0);
pub fn earned() -> i32 { DEALT.swap(0, Relaxed) }
unsafe fn replay(who: *mut u8, floor: i32, share: f32) -> i32 {
    let (Ok(mut all), Some(at)) = (LOSSES.lock(), place(who)) else { return 0 }; let Some(all) = all.as_mut() else { return 0 }; let mut total = 0;
    for c in crowd() {
        let (Some(p), Some(e)) = (place(c), all.get_mut(&(c as usize))) else { continue }; if apart(p, at) > AGAIN.2 + girth(c).1 { continue }
        let past: Vec<_> = e.hurts.drain(..).filter(|l| l.at.elapsed().as_secs_f32() < AGAIN.0).collect(); total += past.iter().map(|l| (l.life as f32 * share) as i32).sum::<i32>();
        powers::echo(c as usize, &past, share, floor);
    }
    total
}
/// `share` : part en centiemes, 0 pour la part ordinaire.
pub unsafe fn restage(floor: i32, share: i32) -> i32 { phantom::replay(); player().map_or(0, |p| replay(p, floor, if share > 0 { share as f32 / 100.0 } else { AGAIN.1 })) }
pub const LAST: [i32; 3] = [30050, 32050, 35050];                // dernier coup d'un enchainement a la dague
pub const DAGGERS: [i32; 2] = [20, 273];

/// Final : les ennemis perdent de vue la Duchesse et ses allies. Elden Ring sait cacher les joueurs a ses ennemis (un reglage de mise au point) ;
/// ils oublient aussi plus vite, car ils chercheraient dix secondes durant. Tout est remis en l'etat ensuite.
pub static HIDE: AtomicUsize = AtomicUsize::new(0);
const FINALE: f32 = 15.0;
const FORGET: [usize; 6] = [0x14, 0x18, 0x1C, 0x20, 0x48, 0x74];      // temps d'oubli de NpcThinkParam, en secondes
static VANISHED: Mutex<Option<(Instant, usize, Vec<(usize, f32)>)>> = Mutex::new(None);
unsafe fn minds() -> Option<*mut u8> {
    let ptr = |a: *const u8, o: usize| { let p = *(a.add(o) as *const *const u8); (!p.is_null()).then_some(p) };
    let all = *(TABLES.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    ptr(ptr(ptr(all, 0x88 + 9 * 0x48)?, 0x80)?, 0x80).map(|p| p as *mut u8)
}
unsafe fn vanish() {
    let (Ok(mut gone), Some(me)) = (VANISHED.lock(), player()) else { return }; let flag = HIDE.load(Relaxed); if flag == 0 { return }
    let Some(at) = place(me) else { return };
    let start = session().into_iter().chain([me]).any(|c| place(c).is_some_and(|p| apart(p, at) < 40.0) && crossing(c, 6, 1.6, 3.0, |n, _| (630000..640000).contains(&n)).is_some());
    if start {
        let kept = gone.take(); let mut list = kept.map_or(vec![], |g| g.2);
        if list.is_empty() && TABLES.load(Relaxed) != 0 { if let Some(t) = minds() {
            for k in 0..(t.add(10) as *const u16).read_unaligned() as usize {
                let row = t as usize + (t.add(0x48 + 24 * k) as *const usize).read_unaligned();
                for o in FORGET { let v = ((row + o) as *const f32).read_unaligned(); if v > 0.1 && v < 1e6 { list.push((row + o, v)); ((row + o) as *mut f32).write_unaligned(0.1) } }
            }
            *gone = Some((Instant::now(), t as usize, list));
        } } else { let t = minds().map_or(0, |t| t as usize); *gone = Some((Instant::now(), t, list)) }
        *(flag as *mut u8) = 1;
    }
    let over = gone.as_ref().is_some_and(|g| g.0.elapsed().as_secs_f32() > FINALE || vitality(me).is_some_and(|h| *h <= 0));
    if over { if let Some((_, t, list)) = gone.take() {
        *(flag as *mut u8) = 0; if minds().is_some_and(|now| now as usize == t) { for (a, v) in list { (a as *mut f32).write_unaligned(v) } }
    } }
}

/// A chaque image du joueur de cet ordinateur.
static FRAME: Mutex<Option<Instant>> = Mutex::new(None);
pub unsafe fn tick(floor: i32) -> i32 {
    let dt = { let Ok(mut f) = FRAME.lock() else { return 0 }; let now = Instant::now(); f.replace(now).map_or(0.0, |t| (now - t).as_secs_f32().min(0.05)) };
    drift(); haul(dt); remember(); vanish(); powers::tick(dt); risen::tick(); phantom::tick();
    powers::echoes(|who, lost| if let Ok(mut all) = LOSSES.lock() { if let Some(p) = all.as_mut().and_then(|a| a.get_mut(&who)) { p.life -= lost } });
    for c in session() { if crossing(c, 7, 0.0, 3.0, |n, _| (539000..539200).contains(&n) && n != 539001).is_some() { replay(c, floor, if worn(c, |e| e == DEW).is_some() { 0.6 } else { AGAIN.1 }); }
        if crossing(c, 8, 0.6, 1.0, |n, cat| LAST.contains(&n) && DAGGERS.contains(&cat)).is_some() && worn(c, |e| e == CROWN).is_some() { replay(c, floor, 0.4); } }
    (dt * 10000.0) as i32
}

// ---- filet de securite -------------------------------------------------------------------------------------------------
/// Le jeu recentre de temps a autre ses coordonnees sur le heros, par multiples de huit metres : tout endroit retenu devient faux. Somme de ces
/// sauts depuis le debut ; a ajouter, moins sa valeur d'alors, a un endroit retenu.
static DRIFT: Mutex<(Option<(Instant, [f32; 3])>, [f32; 3])> = Mutex::new((None, [0.0; 3]));
pub unsafe fn drift() -> [f32; 3] {
    let Ok(mut d) = DRIFT.lock() else { return [0.0; 3] }; let Some(at) = player().and_then(|p| place(p)) else { return d.1 };
    if let Some((seen, was)) = d.0 { if seen.elapsed().as_secs_f32() < 0.5 {
        let jump = [0, 1, 2].map(|k| ((at[k] - was[k]) / 8.0).round() * 8.0); let rest = [0, 1, 2].map(|k| (at[k] - was[k] - jump[k]).abs());
        if jump.iter().any(|j| *j != 0.0) && rest[0] < 1.0 && rest[1] < 2.5 && rest[2] < 1.0 { for k in 0..3 { d.1[k] += jump[k] } }
    } }
    d.0 = Some((Instant::now(), at)); d.1
}
/// L'endroit `p`, retenu quand la somme valait `base`, dans les coordonnees du moment.
pub fn moved(p: [f32; 3], base: [f32; 3], now: [f32; 3]) -> [f32; 3] { [0, 1, 2].map(|k| p[k] + now[k] - base[k]) }

struct Net { base: [f32; 3], good: Option<[f32; 3]>, risk: Option<Instant>, still: Option<(Instant, [f32; 3])>, lost: Option<Instant>, seen: Option<(Instant, [f32; 3])> }
const EMPTY: Net = Net { base: [0.0; 3], good: None, risk: None, still: None, lost: None, seen: None };
static NET: Mutex<Net> = Mutex::new(EMPTY);
/// Le mod vient de deplacer le heros lui-meme : surveiller de pres ou il arrive.
pub fn risk() { if let Ok(mut n) = NET.lock() { n.risk = Some(Instant::now()) } }
const AROUND: [(f32, f32); 8] = [(1.0, 0.0), (0.707, 0.707), (0.0, 1.0), (-0.707, 0.707), (-1.0, 0.0), (-0.707, -0.707), (0.0, -1.0), (0.707, -0.707)];
/// Combien des huit directions butent contre le decor a moins de `far` metres.
unsafe fn pressed([x, y, z]: [f32; 3], h: f32, far: f32) -> usize { AROUND.iter().filter(|(a, b)| hit([x, y + h, z], [a * far, 0.0, b * far])).count() }
/// Place libre pour un heros debout.
pub unsafe fn roomy(p: [f32; 3]) -> bool { pressed(p, 0.55, 0.33) == 0 && pressed(p, 1.25, 0.33) == 0 && !hit([p[0], p[1] + 0.3, p[2]], [0.0, 1.5, 0.0]) }
/// Retient le dernier endroit sur, et y ramene le heros s'il est coince : en chute mais immobile depuis une seconde, ou, juste apres un
/// deplacement du mod, pris dans le decor ou sans plus aucun sol sous lui. `state` : 1 au sol, 2 en chute, 0 autre (escalade, geste). Rend 1 s'il est ramene.
pub unsafe fn anchor(state: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let (Ok(mut n), Some(b), Some(at)) = (NET.lock(), body(), player().and_then(|p| place(p))) else { return 0 };
    let now = drift(); if now != n.base { n.good = n.good.map(|g| moved(g, n.base, now)); n.seen = n.seen.map(|(t, p)| (t, moved(p, n.base, now))); n.still = None; n.base = now }
    let risky = n.risk.is_some_and(|t| t.elapsed().as_secs_f32() < 4.0);
    if state == 9 { *n = EMPTY; return 0 }            // le script repart : autre lieu, peut-etre
    // le jeu a deplace le heros (scene, chargement) : l'endroit retenu n'a plus de sens, et l'y ramener serait le jeter dans le vide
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

// ---- coups critiques -----------------------------------------------------------------------------------------------------
/// Ennemi pris dans un coup critique : son geste est l'un des 11xxx.
unsafe fn pinned(c: *mut u8) -> bool { !c.is_null() && (c.add(0x60) as *const i32).read_unaligned() > 0 && foe(c) && moves(c).iter().take(4).any(|(n, ..)| (11000..12000).contains(n)) }
/// Pendant un coup critique, Elden Ring jette tous les autres coups que recoit la victime : une technique ultime lancee au meme moment est
/// perdue. Vrai : le coup `hit` s'applique comme d'habitude, sans faire sursauter la victime, ce qui romprait le coup critique. `part` : les
/// degats de la victime. Un joueur saisi par un ennemi reste protege.
pub unsafe extern "system" fn lands(part: *mut u8, hit: *mut u8) -> bool {
    let yes = pinned(*(part.add(8) as *const *mut u8));
    if yes { *hit.add(0xD9) = 0; *hit.add(0x24) = 0 }       // un coup ordinaire : il ne doit pas tenter une deuxieme saisie
    yes
}
/// Le jeu met aussi la victime hors d'atteinte des armes. Vrai : son corps garde sa place parmi ce qu'on peut toucher. `body` : ses collisions.
pub unsafe extern "system" fn exposed(body: *mut u8) -> bool {
    *body.add(0xF0) & 1 == 0 && pinned(*(body.add(0x10) as *const *mut u8))
}
