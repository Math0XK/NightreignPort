//! Spells carried by catalysts. In Nightreign, a staff or a seal holds its two spells: nothing to learn nor to memorize.
//!
//! While a hero holds one, its two spells are added at the end of their spell list, without taking a memory slot: the game can then
//! show them, cycle through them and cast them. LOAN remembers those on loan. The save keeps the list: when loading, a spell
//! the inventory does not hold is a spell lent the time before.
use super::*;

const LIST: usize = 0x530;                                    // equipped spells, in the player's record: (number, uses) x 14, then the chosen rank
const ROOM: usize = 14;
const MAGIC: usize = 14;                                      // rank of the spell table
const NEEDS: [usize; 3] = [34, 35, 14];                       // required intelligence, faith, arcane
const COST: usize = 33;                                       // memory slots taken
const KIND: usize = 40;                                       // 3: sorcery (staff), 4: incantation (seal)

/// Spells of each catalyst, taken from Nightreign (EquipParamWeapon then MagicTableParam). The last five, from Elden Ring's expansion and
/// absent from Nightreign, were given a spell of the same origin.
const ARC: i32 = 4070; const FLAME: i32 = 6000;
const CARRIED: [(i32, i32, i32); 33] = [
    (3300, 4000, ARC), (3304, 4500, ARC), (3305, 4800, ARC), (3306, 4000, ARC), (3309, 4360, ARC), (3312, 4100, ARC), (3313, 4000, ARC),
    (3317, 4390, ARC), (3318, 5000, ARC), (3319, 4000, ARC), (3320, 4000, ARC), (3321, 4440, ARC), (3323, 4200, ARC), (3324, 4220, ARC),
    (3325, 4720, ARC), (3326, 4910, ARC), (3327, 4510, ARC), (3328, 4620, ARC), (3375, 4000, ARC),
    (3400, 6400, FLAME), (3401, 6210, FLAME), (3402, 6100, FLAME), (3403, 6900, FLAME), (3404, 6800, FLAME), (3406, 6700, FLAME),
    (3407, 6410, FLAME), (3408, 7000, FLAME), (3409, 7310, FLAME),
    (3351, 2007410, ARC), (3352, 2004500, ARC), (3450, 2006710, FLAME), (3451, 2007800, FLAME), (3452, 2007700, FLAME)];
const REVENANT: (i32, i32) = (6, 6421);                       // her starting seal carries Heal rather than the common spell, as in Nightreign

static LOAN: Mutex<(String, Vec<i32>)> = Mutex::new((String::new(), vec![]));   // spells lent to this character
static LAST: AtomicI32 = AtomicI32::new(0);                   // last catalyst held
static EASED: Mutex<Vec<(usize, u8)>> = Mutex::new(vec![]);   // requirements lifted: (address, original value)

unsafe fn sheet() -> Option<*mut u8> { let d = *(player()?.add(0x580) as *const *mut u8); (!d.is_null()).then_some(d) }
unsafe fn list() -> Option<*mut u8> { let m = *(sheet()?.add(LIST) as *const *mut u8); (!m.is_null()).then_some(m) }
unsafe fn at(m: *mut u8, k: usize) -> *mut i32 { m.add(0x10 + 8 * k) as *mut i32 }
unsafe fn chosen(m: *mut u8) -> *mut i32 { m.add(0x80) as *mut i32 }
/// Weapon in hand; 0: left, 1: right.
pub unsafe fn arm(hand: usize) -> Option<i32> { held(player()?, hand) }
/// The same for any hero of the session.
pub unsafe fn held(c: *mut u8, hand: usize) -> Option<i32> {
    let d = *(c.add(0x580) as *const *mut u8); if d.is_null() { return None } let slot = (d.add(0x328 + 4 * hand) as *const i32).read_unaligned(); if !(0..3).contains(&slot) { return None }
    Some((d.add(0x398 + 8 * slot as usize + 4 * hand) as *const i32).read_unaligned())
}
fn lent(weapon: i32, hero: i32) -> Option<(i32, i32)> {
    CARRIED.iter().find(|c| c.0 == weapon / 10000).map(|c| (c.1, if (hero, c.0) == (REVENANT.0, 3400) { REVENANT.1 } else { c.2 }))
}
unsafe fn row(spell: i32) -> Option<*const u8> {
    let t = rows(MAGIC)?; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    (0..count).map(|k| t.add(0x40 + 24 * k)).find(|e| (*e as *const i32).read_unaligned() == spell).map(|e| t.add((e.add(8) as *const usize).read_unaligned()))
}

/// Adds the spells of the held catalysts (`hero` > 0), or removes those that had been added (0: option off, or resting to memorize).
pub unsafe fn carry(hero: i32) -> i32 {
    let (Some(m), Some(bag)) = (list(), relics::bag()) else { return 0 }; let was: Vec<i32> = (0..ROOM).map(|k| *at(m, k)).collect();
    let arms: Vec<i32> = if hero > 0 { [1, 0].into_iter().filter_map(|h| arm(h)).filter(|a| lent(*a, hero).is_some()).collect() } else { vec![] };
    let wanted: Vec<i32> = arms.iter().filter_map(|a| lent(*a, hero)).flat_map(|(a, b)| [a, b]).collect();
    let known = |s: i32| s == REVENANT.1 || CARRIED.iter().any(|c| c.1 == s || c.2 == s);
    let (Some(who), Ok(mut loan)) = (relics::who(), LOAN.lock()) else { return 0 }; if loan.0 != who { *loan = (who, vec![]) }
    let mut now: Vec<i32> = was.iter().copied().filter(|s| *s > 0 && !loan.1.contains(s) && (!known(*s) || bag.contains(&(*s | 0x4000_0000)))).collect();
    loan.1.clear(); for s in &wanted { if !now.contains(s) && now.len() < ROOM && row(*s).is_some() { now.push(*s); loan.1.push(*s) } }
    let pick = was.get(*chosen(m) as usize).copied().unwrap_or(-1); let mut pick = if now.contains(&pick) { pick } else { *wanted.first().or(now.first()).unwrap_or(&-1) };
    if let Some(a) = arms.first() { let a = a / 10000; let old = LAST.swap(a, Relaxed); if old != 0 && old != a { pick = wanted[0] } }
    let mut full = now.clone(); full.resize(ROOM, -1);
    if full != was { for (k, s) in full.iter().enumerate() { *at(m, k) = *s; *at(m, k).add(1) = if *s > 0 { -1 } else { 0 } } }
    let place = now.iter().position(|s| *s == pick).map_or(-1, |k| k as i32); if *chosen(m) != place { *chosen(m) = place }
    ease(&wanted, &loan.1); (now.len() * 100 + wanted.len()) as i32
}

/// A spell carried by the catalyst requires no attribute, as in Nightreign; a lent spell does not take any slot either, otherwise the
/// game would warn at every weapon change that spells are about to be removed. Nothing stays changed once the catalyst is put away.
unsafe fn ease(held: &[i32], loan: &[i32]) {
    let of = |spells: &[i32], at: &[usize]| -> Vec<usize> { spells.iter().filter_map(|s| row(*s)).flat_map(|r| at.iter().map(move |o| r as usize + o).collect::<Vec<_>>()).collect() };
    let mut free = of(held, &NEEDS); free.extend(of(loan, &[COST])); free.sort(); free.dedup();
    let Ok(mut e) = EASED.lock() else { return }; if e.iter().map(|x| x.0).eq(free.iter().copied()) { return }
    for (p, v) in e.drain(..) { *(p as *mut u8) = v }
    for p in free { let p = p as *mut u8; e.push((p as usize, *p)); *p = 0 }
}

/// Points at the spell this hand is about to cast: the one chosen in the list, or `second`, the catalyst's other spell.
/// The game notes it when the light attack is requested; the heavy one notes nothing, and the list may be on a spell this hand does not cast.
pub unsafe fn ready(hand: i32, second: bool, hero: i32) -> i32 {
    carry(hero); let (Some(m), Some(w), Some(p)) = (list(), arm(hand as usize & 1), player()) else { return 0 }; let Some((a, b)) = lent(w, hero) else { return 0 };
    let kind = |s: i32| row(s).map_or(0, |r| *r.add(KIND)); let now = (0..ROOM).find(|k| *k as i32 == *chosen(m)).map_or(-1, |k| *at(m, k));
    let spell = if second { if now == b { a } else { b } } else if now > 0 && kind(now) == kind(a) { now } else { a };
    let parts = *(p.add(0x190) as *const *mut u8); if parts.is_null() { return 0 }
    let cast = *(parts.add(0x60) as *const *mut u8); if cast.is_null() || *(cast.add(8) as *const usize) != p as usize { return 0 }
    *(cast.add(0x10) as *mut i32) = spell; *(cast.add(0x18) as *mut i32) = spell;
    1
}
