//! Repos rapide : pres d'un site de grace decouvert, sans ennemi a cote, le heros est soigne et ses fioles sont remplies, sans s'asseoir.
//!
//! Quand on s'assoit, Elden Ring fait quatre choses l'une apres l'autre : faire revenir les ennemis, soigner, recharger, remplir les fioles.
//! Seules les trois dernieres sont demandees ici, par la fonction du jeu qui les reunit ; s'asseoir reste le repos long, inchange.
use super::*;

pub static REFILL: AtomicUsize = AtomicUsize::new(0);         // (joueur, fioles au plus)
pub static FLAGS: AtomicUsize = AtomicUsize::new(0);          // ce que le jeu retient de la partie
pub static RAISED: AtomicUsize = AtomicUsize::new(0);         // (FLAGS, numero) -> vrai ou faux
const GRACES: usize = 43;                                     // rang de la table des sites de grace
const SITE: i32 = 1000;                                       // modele du personnage invisible que le jeu pose sur chaque site
const NEAR: f32 = 3.5;
const LEAVE: f32 = 10.0;
const DANGER: f32 = 15.0;
const WILD: u8 = 6;                                           // betes sauvages, qui n'attaquent pas

unsafe fn found(site: i32) -> bool {
    let (man, ask) = (FLAGS.load(Relaxed), RAISED.load(Relaxed)); if man == 0 || ask == 0 { return false } let man = *(man as *const *mut u8); if man.is_null() { return false }
    let Some(t) = rows(GRACES) else { return false }; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let read = |r: *const u8, o: usize| (r.add(o) as *const i32).read_unaligned();
    (0..count).map(|k| t.add((t.add(0x48 + 24 * k) as *const usize).read_unaligned())).find(|r| read(*r, 8) == site + 1000)
        .is_some_and(|r| { let flag = read(r, 4); flag > 0 && std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *const i32) -> bool>(ask)(man, &flag) })
}

/// Site ou le heros s'est repose en dernier sans s'en eloigner depuis, et quand.
static LAST: Mutex<Option<(i32, Instant)>> = Mutex::new(None);
/// Rend 1 a l'instant ou le heros vient d'etre remis sur pied. Reste sur place et blesse de nouveau, il l'est encore, une fois le danger passe.
pub unsafe fn quick() -> i32 {
    let (go, Some(me), Ok(mut last)) = (REFILL.load(Relaxed), player(), LAST.lock()) else { return 0 }; if go == 0 { return 0 }
    let (Some(at), Some(life)) = (allies::place(me), vitality(me)) else { return 0 }; if *life <= 0 { return 0 }
    let crowd = crowd(); let far = |c: *mut u8| allies::place(c).map_or(f32::MAX, |p| allies::apart(p, at)); let read = |c: *mut u8, o: usize| (c.add(o) as *const i32).read_unaligned();
    let site = crowd.iter().filter(|c| read(**c, 0x64) == SITE && read(**c, 0x1E8) > 0).map(|c| (far(*c), read(*c, 0x1E8))).min_by(|a, b| a.0.total_cmp(&b.0));
    let Some((away, site)) = site else { *last = None; return 0 }; if away > LEAVE { *last = None }
    if away > NEAR { return 0 }
    if let Some((s, when)) = *last { if s == site && (*life >= *life.add(1) || when.elapsed().as_secs_f32() < 5.0) { return 0 } }
    if crowd.iter().any(|c| *c != me && allies::team(*c) != WILD && allies::foe(*c) && far(*c) < DANGER) || !found(site) { return 0 }
    *last = Some((site, Instant::now()));
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> bool>(go)(me, 99); 1
}
