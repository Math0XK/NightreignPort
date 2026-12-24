//! Fantome de la Repetition : un double de la Duchesse, spectral, rejoue ses attaques des trois dernieres secondes la ou elle les a portees.
//! Il ne fait qu'etre vu : les degats rejoues sont ceux de powers::echo.
//!
//! Elden Ring garde de sa mise au point de quoi faire naitre un personnage. Le double nait avec la tenue et les armes du moment (ecrites dans une
//! ligne de CharaInitParam qui n'appartient qu'au mod), puis attend, cache. En solo seulement : a plusieurs, rien ne garantit qu'un personnage de
//! plus sur un seul ordinateur ne derange pas la partie commune ; les coups sont alors rejoues sans lui.
use super::*;
use allies::{crossing, drift, mark, moved, place, session};
use std::sync::atomic::AtomicI32;
use std::time::Duration;

const MAKER: usize = 0x150;                                   // apres le joueur, dans la liste des personnages
const NURSERY: usize = 0x1E508 - 0x10FE8;                     // groupe des personnages nes ainsi
const CHARA: (usize, i32) = (23, 97_000);                     // rang de CharaInitParam, ligne du mod (voir tools/classes.py)
const MEMORY: f32 = 3.0;
const MOST: i32 = 3;                                          // essais de creation, au plus, par chargement
const READY: f32 = 0.15;                                      // le temps qu'il reprenne pied avant d'attaquer
struct Stroke { at: Instant, code: i32, place: [f32; 3], turn: [f32; 4], base: [f32; 3] }
struct Part { due: Instant, stroke: Stroke, step: u8 }
struct Double { chr: usize, name: u64, gear: [i32; 7] }
struct Stage { double: Option<Double>, asked: Option<(Instant, usize, [i32; 7])>, still: Option<Instant>, born: i32, settled: Option<Instant>, past: Vec<Stroke>, play: Vec<Part>, end: Option<Instant> }
static STAGE: Mutex<Stage> = Mutex::new(Stage { double: None, asked: None, still: None, born: 0, settled: None, past: vec![], play: vec![], end: None });
static ORDER: AtomicI32 = AtomicI32::new(0);
static WHO: AtomicUsize = AtomicUsize::new(0);

pub fn is(c: *mut u8) -> bool { !c.is_null() && WHO.load(Relaxed) == c as usize }
/// Le script du double demande ce qu'il doit jouer : numero du geste d'attaque, 0 s'il n'y a rien, -1 pour tout autre personnage.
pub fn order(c: Option<*mut u8>) -> i32 { if c.is_some_and(is) { ORDER.swap(0, Relaxed) } else { -1 } }

unsafe fn sheet(me: *mut u8) -> Option<*mut u8> { let s = *(me.add(0x580) as *const *mut u8); (!s.is_null()).then_some(s) }
/// Arme droite, arme gauche, puis les quatre pieces de la tenue, et la prise en main.
unsafe fn gear(s: *mut u8) -> [i32; 7] {
    let i = |o: usize| (s.add(o) as *const i32).read_unaligned(); let slot = |o: usize| i(o).clamp(0, 2) as usize;
    [i(0x39C + 8 * slot(0x32C)), i(0x398 + 8 * slot(0x328)), i(0x3C8), i(0x3CC), i(0x3D0), i(0x3D4), i(0x324)]
}
/// Change la tenue et les armes du double : il a sa propre fiche, comme un joueur.
unsafe fn dress(c: *mut u8, g: &[i32; 7]) {
    let Some(s) = sheet(c) else { return };
    for (o, v) in [(0x324, g[6]), (0x328, 0), (0x32C, 0), (0x39C, g[0]), (0x398, g[1]), (0x3C8, g[2]), (0x3CC, g[3]), (0x3D0, g[4]), (0x3D4, g[5])] { (s.add(o) as *mut i32).write_unaligned(v) }
}
unsafe fn maker() -> Option<*mut u8> {
    let world = *(WORLD.load(Relaxed) as *const *mut u8); let m = *(world.add(PLAYER.load(Relaxed) + MAKER) as *const *mut u8); if m.is_null() { return None }
    ((m.add(0xE0) as *const [f32; 4]).read_unaligned() == [1.0; 4]).then_some(m)                    // echelle : la structure est bien celle attendue
}
unsafe fn row() -> Option<*mut u8> {
    let t = rows(CHARA.0)?; let n = (t.add(10) as *const u16).read_unaligned() as usize;
    (0..n).map(|k| t.add(0x40 + 24 * k)).find(|e| (*e as *const i32).read_unaligned() == CHARA.1).map(|e| t.add((e.add(8) as *const usize).read_unaligned()) as *mut u8)
}
pub unsafe fn ready() -> bool { maker().is_some() }
/// Places encore libres pour des personnages nes ainsi : une place prise ne se libere qu'au chargement suivant.
pub unsafe fn room() -> usize {
    let set = (*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) - NURSERY); let most = (set.add(0x10) as *const u32).read_unaligned() as usize;
    let list = *(set.add(0x18) as *const *const usize); if list.is_null() || most > 200 { return 0 } (0..most).filter(|k| *list.add(2 * k) == 0).count()
}
/// Fait naitre un personnage : modele, lieu, [NpcParam, NpcThinkParam], ligne de CharaInitParam, sorte (0 creature, 1 comme un joueur, donc equipe).
/// Rend le dernier ne, que `born` compare pour reconnaitre le nouveau.
pub unsafe fn create(model: &str, at: [f32; 3], who: [i32; 2], chara: i32, kind: u8) -> Option<usize> {
    let m = maker()?; let old = *(m.add(0x1B0) as *const usize); *m.add(0x178) = kind;
    (m.add(0xB0) as *mut [f32; 4]).write_unaligned([at[0], at[1] + 0.1, at[2], 0.0]); (m.add(0xF0) as *mut [i32; 4]).write_unaligned([who[0], who[1], 0, 0]);
    let mut name = [0u16; 0x20]; for (k, c) in model.encode_utf16().take(0x1F).enumerate() { name[k] = c } (m.add(0x100) as *mut [u16; 0x20]).write_unaligned(name);
    (m.add(0x17C) as *mut i32).write_unaligned(chara); m.add(0x44).write_volatile(1); Some(old)
}
pub unsafe fn born(old: usize) -> Option<usize> { let c = *(maker()?.add(0x1B0) as *const usize); (c != 0 && c != old).then_some(c) }
/// Le renvoie : le jeu le decharge.
pub unsafe fn dismiss(c: *mut u8) { *(c.add(SWITCHES) as *mut u32) |= 0x400 }
unsafe fn spawn(at: [f32; 3], g: &[i32; 7]) -> Option<usize> {
    let r = row()?; for (o, v) in [(16, g[0]), (20, -1), (24, g[1]), (28, -1), (32, g[2]), (36, g[3]), (40, g[4]), (44, g[5])] { (r.add(o) as *mut i32).write_unaligned(v) }
    create("c0000", at, [0, 1], CHARA.1, 1)
}
const SWITCHES: usize = 0x538;                                // interrupteurs du personnage : 0x8 aucun coup ne l'atteint, 0x100 fige (le desactiver tout a fait, 0x1000, recharge son script a chaque retour)
/// Pose le double ; `seen` : present. Il ne blesse personne et rien ne le blesse ; absent, il attend fige et invisible, loin au-dessus.
unsafe fn hold(c: *mut u8, at: Option<[f32; 3]>, turn: Option<[f32; 4]>, seen: bool) {
    *c.add(0x6C) = 0; let f = c.add(0x1C5); *f = if seen { *f | 0x18 } else { *f & !0x08 | 0x10 };
    let fall = *((*(c.add(0x190) as *const *mut u8)).add(0x70) as *const *mut u8); if !fall.is_null() { *(fall.add(0x18) as *mut f32) = 0.0 }     // il n'est pas tombe de la
    let s = c.add(SWITCHES) as *mut u32; *s = if seen { *s & !0x100 | 0x8 } else { *s | 0x108 };
    if let Some(h) = vitality(c) { *h = *h.add(1) }
    if let Some(b) = physics(c) { if let Some(p) = at { (b.add(0x70) as *mut [f32; 3]).write_unaligned(p); *(b.add(0x154) as *mut f32) = p[1] } if let Some(t) = turn { (b.add(0x50) as *mut [f32; 4]).write_unaligned(t) } }
}

/// La Repetition commence : prevoir ce que le double rejouera, au meme rythme que les coups (powers::echo).
pub unsafe fn replay() {
    let Ok(mut s) = STAGE.lock() else { return }; if s.double.is_none() { return } let now = Instant::now();
    let past: Vec<Stroke> = s.past.drain(..).filter(|p| p.at.elapsed().as_secs_f32() < MEMORY).collect(); let Some(first) = past.first().map(|p| p.at) else { return };
    let long = now.duration_since(first).as_secs_f32().max(0.1);
    s.play = past.into_iter().map(|p| Part { due: now + Duration::from_secs_f32(0.1 + powers::SPAN.1 * p.at.duration_since(first).as_secs_f32() / long), stroke: p, step: 0 }).collect();
    s.end = s.play.last().map(|p| p.due + Duration::from_secs_f32(0.9));
}

pub unsafe fn tick() {
    let Ok(mut s) = STAGE.lock() else { return }; let s = &mut *s;
    let Some(me) = player() else { s.still = None; return }; let (Some(at), Some(card), Some(b)) = (place(me), sheet(me), physics(me)) else { return };
    let all = crowd(); let now = Instant::now();
    if s.double.as_ref().is_some_and(|d| !all.contains(&(d.chr as *mut u8)) || mark(d.chr as *mut u8) != d.name) { s.double = None; s.still = None; s.born = 0; WHO.store(0, Relaxed) }
    let wanted = relics::outfit(card) == Some(4) && session().is_empty();
    if wanted {
        if let Some(code) = crossing(me, 12, 0.1, 0.25, |n, _| (30_000..36_000).contains(&n)) {
            s.past.retain(|p| p.at.elapsed().as_secs_f32() < MEMORY); if s.past.len() < 12 { s.past.push(Stroke { at: now, code, place: at, turn: (b.add(0x50) as *const [f32; 4]).read_unaligned(), base: drift() }) }
        }
    }
    let g = gear(card); let idle = s.play.is_empty(); let calm = s.still.get_or_insert(now).elapsed().as_secs_f32() > 4.0;
    if let Some((when, old, gear)) = s.asked {                                                       // il vient de naitre
        let c = born(old).unwrap_or(0);
        if c != 0 && all.contains(&(c as *mut u8)) { s.double = Some(Double { chr: c, name: mark(c as *mut u8), gear }); WHO.store(c, Relaxed); s.asked = None; s.settled = Some(now) }
        else if when.elapsed().as_secs_f32() > 5.0 { s.asked = None; s.born = MOST }
    } else if wanted && calm && idle && s.born < MOST && s.double.is_none() {
        if let Some(old) = spawn(at, &g) { s.asked = Some((now, old, g)); s.born += 1; s.still = Some(now) } else { s.born = MOST }
    }
    let Some(c) = s.double.as_ref().map(|d| d.chr as *mut u8) else { return };
    if let Some(d) = s.double.as_mut().filter(|d| idle && d.gear != g) { d.gear = g; dress(c, &g); s.settled = Some(now); hold(c, Some([at[0], at[1] + 0.1, at[2]]), None, true); *c.add(0x1C5) &= !0x08; return }
    if s.end.is_none_or(|e| now > e) { s.play.clear(); s.end = None }
    let base = drift(); let current = s.play.iter_mut().filter(|p| p.due <= now).last();
    match current {
        Some(p) if p.step == 0 => { p.step = 1; hold(c, Some(moved(p.stroke.place, p.stroke.base, base)), Some(p.stroke.turn), true) }
        Some(p) => { if p.step == 1 && (now - p.due).as_secs_f32() > READY { p.step = 2; ORDER.store(p.stroke.code, Relaxed) } hold(c, None, None, true) }
        None => { let landing = s.settled.is_some_and(|t| t.elapsed().as_secs_f32() < 1.0); hold(c, if landing { None } else { Some([at[0], at[1] + 60.0, at[2]]) }, None, landing); if landing { *c.add(0x1C5) &= !0x08 } }      // il prend pied, invisible, puis s'absente
    }
}
