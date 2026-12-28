//! The grail: up to three relics whose effects add to the worn talismans'. Also what the script asks for relics.
//!
//! Its slots are filled on the equipment screen (grail.rs) and only take relics, never the game's talismans; the script then gives
//! their effects to the hero. Its content is kept per character in vessels.txt, next to the DLL, and written in its in-game description.
use super::*;

pub static REMOVE: AtomicUsize = AtomicUsize::new(0);         // removes an effect: (effect list, number)
pub static WORDS: AtomicUsize = AtomicUsize::new(0);          // game texts: address of the table
pub static SAY: AtomicUsize = AtomicUsize::new(0);            // (table, 0, category, number) -> text
type Say = unsafe extern "system" fn(*mut u8, u32, u32, u32) -> *mut u16;

const VESSEL: u32 = 7_700_000;                                // see tools/relics.py
const ROOM: usize = 260;
const WORN: usize = 0x3DC;                                    // the four worn talismans, in the player's record
const NAME: usize = 0x9C;
struct Vessel { who: String, kept: Vec<i32>, told: Option<(usize, Vec<i32>)> }
static HELD: Mutex<Option<Vessel>> = Mutex::new(None);

unsafe fn sheet() -> Option<*mut u8> { let d = *(player()?.add(0x580) as *const *mut u8); (!d.is_null()).then_some(d) }
/// Hero whose outfit this player wears (see classes.py): the chest is four slots before the talismans.
pub unsafe fn outfit(sheet: *mut u8) -> Option<i32> {
    let i = (sheet.add(WORN - 16) as *const i32).read_unaligned() - 9_500_100;
    if (190_000..200_000).contains(&i) { Some(8) } else { ((0..100_000).contains(&i) && i % 10_000 == 0).then_some(i / 10_000 + 1) }
}
/// Talismans worn, slot by slot; 0 or less: none.
pub unsafe fn worn_charms() -> Vec<i32> { sheet().map_or(vec![], |d| (0..4).map(|k| (d.add(WORN + 4 * k) as *const i32).read_unaligned()).collect()) }
/// Numbers given to the forty relics by tools/relics.py; any other talisman comes from Elden Ring.
pub fn relic(id: i32) -> bool { (7_700_000..7_700_400).contains(&id) }
unsafe fn owned(id: i32) -> bool { carried(id | 0x2000_0000) }
/// The inventory holds the item; its number carries its kind: 0x2 for a talisman, 0x4 for an item.
unsafe fn carried(id: i32) -> bool { bag().is_some_and(|b| b.contains(&id)) }
/// Numbers of all the items of the inventory; nothing if it cannot be read.
pub unsafe fn bag() -> Option<Vec<i32>> {
    let d = sheet()?; let (list, room) = (*(d.add(0x418) as *const *mut u8), (d.add(0x414) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return None }
    Some((0..room as usize).map(|k| list.add(0x18 * k)).filter(|e| (*e as *const u32).read_unaligned() != 0).map(|e| (e.add(4) as *const i32).read_unaligned()).collect())
}
/// The storage chest: same layout as the inventory, behind a pointer of its own.
unsafe fn chest() -> Vec<i32> {
    let Some(c) = sheet().map(|d| *(d.add(0x8D0) as *const *mut u8)).filter(|c| !c.is_null()) else { return vec![] };
    let (list, room) = (*(c.add(0x10) as *const *mut u8), (c.add(0xC) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return vec![] }
    (0..room as usize).map(|k| list.add(0x18 * k)).filter(|e| (*e as *const u32).read_unaligned() != 0).map(|e| (e.add(4) as *const i32).read_unaligned()).collect()
}
/// One grail and one of each relic per player: what the hero owns, on them or in the chest, leaves the merchants' stalls. The game's own limited stocks
/// are flags of the world, which co-op shares: a player's purchase would empty the stall of the others. So the row asks for a flag that is never raised,
/// in this player's memory only (ShopLineupParam: item, price, _, _, flag; kind at +23).
const NEVER: i32 = 6000;
static LOOKED: Mutex<Option<Instant>> = Mutex::new(None);
pub unsafe fn stalls() {
    let Ok(mut last) = LOOKED.lock() else { return }; if last.is_some_and(|t| t.elapsed().as_secs_f32() < 0.2) { return } *last = Some(Instant::now());
    let (Some(t), Some(mut own)) = (bosses::table(6), bag()) else { return }; own.extend(chest());
    for (_, r) in (0..bosses::size(t)).map(|k| bosses::entry(t, k)) {
        let (item, kind) = ((r as *const i32).read_unaligned(), *r.add(23));
        let id = match kind { 2 if relic(item) => item | 0x2000_0000, 3 if item == VESSEL as i32 => item | 0x4000_0000, _ => continue };
        (r.add(16) as *mut i32).write_unaligned(if own.contains(&id) { NEVER } else { 0 });
    }
}
/// Effects of a talisman, read from the game table.
unsafe fn charm(id: i32) -> Option<[i32; 5]> {
    let t = rows(2)?; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let row = (0..count).map(|k| t.add(0x40 + 24 * k)).find(|e| (*e as *const i32).read_unaligned() == id).map(|e| t.add((e.add(8) as *const usize).read_unaligned()))?;
    let read = |o: usize| (row.add(o) as *const i32).read_unaligned();
    Some([read(4), read(76), read(80), read(84), read(88)])
}
pub unsafe fn who() -> Option<String> {
    let at = sheet()?.add(NAME) as *const u16; let name: Vec<u16> = (0..16).map(|k| at.add(k).read_unaligned()).take_while(|c| *c != 0).collect();
    (!name.is_empty()).then(|| String::from_utf16_lossy(&name).replace(['=', '\n', '\r'], " "))
}
fn file() -> Option<PathBuf> { HOME.lock().ok()?.as_ref().map(|d| d.join("vessels.txt")) }
fn read(who: &str) -> Vec<i32> {
    let text = file().and_then(|f| fs::read_to_string(f).ok()).unwrap_or_default();
    text.lines().filter_map(|l| l.rsplit_once('=')).find(|(n, _)| *n == who).map_or(vec![0; 3], |(_, v)| { let mut kept: Vec<i32> = v.split(',').map(|x| x.trim().parse().ok().filter(|id| relic(*id)).unwrap_or(0)).collect(); kept.resize(3, 0); kept })
}
fn write(who: &str, kept: &[i32]) {
    let Some(f) = file() else { return }; let text = fs::read_to_string(&f).unwrap_or_default();
    let mut lines: Vec<String> = text.lines().filter(|l| l.rsplit_once('=').is_some_and(|(n, _)| n != who)).map(String::from).collect();
    if kept.iter().any(|k| *k > 0) { lines.push(format!("{who}={}", kept.iter().map(|k| k.to_string()).collect::<Vec<_>>().join(","))) }
    let _ = fs::write(f, lines.join("\n") + "\n");
}

pub unsafe fn say(kinds: &[u32], id: u32) -> Option<*mut u16> {
    let (at, words) = (SAY.load(Relaxed), WORDS.load(Relaxed)); if at == 0 || words == 0 { return None }
    let table = *(words as *const *mut u8); if table.is_null() { return None }
    kinds.iter().map(|k| std::mem::transmute::<usize, Say>(at)(table, 0, *k, id)).find(|p| !p.is_null() && **p != 0)
}
/// Writes the content at the end of the description, in the room kept by tools/relics.py.
unsafe fn tell(kept: &[i32]) -> Option<usize> {
    let text = say(&[24], VESSEL)?; let mut end = 0; while end < 2000 && *text.add(end) != 0 { end += 1 }
    // the room follows the first empty line; a text shortened by an earlier pass keeps its own
    let start = (0..end).find(|k| *text.add(*k) == 10 && *text.add(*k + 1) == 10)? + 2;
    let mut line: Vec<u16> = vec![];
    for id in kept.iter().filter(|id| **id > 0) { if let Some(n) = say(&[13, 316, 416], *id as u32) { line.extend("- ".encode_utf16()); let mut k = 0; while k < 60 && *n.add(k) != 0 { line.push(*n.add(k)); k += 1 } line.push(10) } }
    line.truncate(ROOM - 2); line.push(0); let mut old = 0;
    if VirtualProtect(text.add(start) as *mut c_void, 2 * line.len(), 4, &mut old) == 0 { return None }
    std::ptr::copy_nonoverlapping(line.as_ptr(), text.add(start), line.len()); VirtualProtect(text.add(start) as *mut c_void, 2 * line.len(), old, &mut old);
    Some(text as usize)
}

/// Number of slots of the grail, 0 if the hero does not own it.
pub unsafe fn slots() -> i32 { let room = VALUES[9].load(Relaxed).clamp(0, 3); if carried(VESSEL as i32 | 0x4000_0000) { room } else { 0 } }
/// The content of the hero's grail, lent to `use_it`.
unsafe fn vessel<R>(use_it: impl FnOnce(&mut Vessel) -> R) -> Option<R> {
    let (Ok(mut held), Some(me)) = (HELD.lock(), who()) else { return None };
    if held.as_ref().map_or(true, |v| v.who != me) { let kept = read(&me); *held = Some(Vessel { who: me, kept, told: None }) }
    held.as_mut().map(use_it)
}
/// Relic in slot `k`, if the hero still has it.
pub unsafe fn held(k: usize) -> Option<i32> { vessel(|v| v.kept.get(k).copied()).flatten().filter(|id| *id > 0 && (k as i32) < slots() && owned(*id)) }
/// Puts relic `id` in slot `k`, or empties it (0). A relic only takes one slot.
pub unsafe fn hold(k: usize, id: i32) {
    vessel(|v| { for x in v.kept.iter_mut() { if *x == id { *x = 0 } } if let Some(x) = v.kept.get_mut(k) { *x = id } write(&v.who, &v.kept) });
}
/// Rank of a talisman in the inventory, as the menus count: key items come first, and free places count too.
pub unsafe fn rank(id: i32) -> Option<i32> { let (first, list) = ranks()?; Some(first + list.iter().position(|x| *x == id | 0x2000_0000)? as i32) }
/// Number of the talisman of that rank.
pub unsafe fn at(rank: i32) -> Option<i32> {
    let d = sheet()?; let k = u32::try_from(rank - (d.add(0x424) as *const i32).read_unaligned()).ok()?; let list = *(d.add(0x418) as *const *mut u8);
    if list.is_null() || k >= (d.add(0x414) as *const u32).read_unaligned() { return None }
    let e = list.add(0x18 * k as usize); if (e as *const u32).read_unaligned() == 0 { return None }
    let id = (e.add(4) as *const i32).read_unaligned(); (id >> 28 == 2).then_some(id & 0xFFF_FFFF)
}
unsafe fn ranks() -> Option<(i32, Vec<i32>)> {
    let d = sheet()?; let (list, room) = (*(d.add(0x418) as *const *mut u8), (d.add(0x414) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return None }
    let all = (0..room as usize).map(|k| list.add(0x18 * k)).map(|e| if (e as *const u32).read_unaligned() == 0 { 0 } else { (e.add(4) as *const i32).read_unaligned() }).collect();
    Some(((d.add(0x424) as *const i32).read_unaligned(), all))
}
unsafe fn works(id: i32) -> bool { owned(id) && !worn_charms().contains(&id) }
pub struct Row { pub room: i32, pub kept: [Option<(i32, bool)>; 3], pub worn: [Option<i32>; 4] }
/// For the equipment screen, if the hero owns the grail: its slots (rank of the relic's image, its effect works) and the talismans worn.
pub unsafe fn shown() -> Option<Row> {
    let room = slots(); if room == 0 { return None } let kept = vessel(|v| v.kept.clone())?;
    let t = rows(2)?; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let all: Vec<(i32, u16)> = (0..count).map(|k| t.add(0x40 + 24 * k)).map(|e| ((e as *const i32).read_unaligned(), (t.add((e.add(8) as *const usize).read_unaligned() + 38) as *const u16).read_unaligned())).collect();
    let mut icons: Vec<u16> = all.iter().map(|a| a.1).filter(|i| *i != 0).collect(); icons.sort(); icons.dedup();
    let image = |id: i32| all.iter().find(|a| a.0 == id && id > 0).and_then(|a| icons.binary_search(&a.1).ok()).map(|i| i as i32);
    let d = sheet()?; let worn = [0, 1, 2, 3].map(|k| image((d.add(WORN + 4 * k) as *const i32).read_unaligned()));
    Some(Row { room, kept: [0, 1, 2].map(|k| kept.get(k).filter(|id| (k as i32) < room && owned(**id)).and_then(|id| Some((image(*id)?, works(*id))))), worn })
}
/// Effect `j` of the relic stored in slot `slot`, or 0: empty slot, relic lost or worn.
pub unsafe fn stored(slot: i32, j: i32) -> i32 {
    if slot == 0 && j == 0 { vessel(|v| { let at = say(&[24], VESSEL).map_or(0, |p| p as usize); if at != 0 && v.told.as_ref().map_or(true, |t| t.0 != at || t.1 != v.kept) { v.told = tell(&v.kept).map(|p| (p, v.kept.clone())) } }); }
    if slot >= slots() { return 0 } let Some(id) = held(slot as usize) else { return 0 };
    if !works(id) { return 0 }
    charm(id).and_then(|e| e.get(j as usize).copied()).unwrap_or(0).max(0)
}
/// Removes effect `id` from `c`, unless a worn talisman gives it. Returns 1 if it was there.
pub unsafe fn remove(c: *mut u8, id: i32) -> i32 {
    let at = REMOVE.load(Relaxed); if at == 0 || worn(c, |e| e == id).is_none() { return 0 }
    if player() == Some(c) && worn_charms().iter().any(|w| charm(*w).is_some_and(|c| c.contains(&id))) { return 0 }
    let list = *(c.add(0x178) as *const *mut u8); std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> bool>(at)(list, id) as i32
}
/// The hero loses `part` hundredths of their health, without dying from it.
pub unsafe fn wound(part: i32) -> i32 { player().and_then(|p| vitality(p)).map_or(0, |h| { let most = *h.add(1); if *h > 0 { *h = (*h - most * part / 100).max(1) } *h }) }

/// Scholar: enemies analyzed for the first time since the last question.
const STUDIED: i32 = 708000;
static KNOWN: Mutex<Vec<(usize, i32)>> = Mutex::new(vec![]);
pub unsafe fn specimens() -> i32 {
    let Ok(mut known) = KNOWN.lock() else { return 0 }; let all = crowd(); let mut n = 0;
    known.retain(|k| all.iter().any(|c| *c as usize == k.0));                               // an enemy back after a rest counts again
    for c in all { let key = (c as usize, (c.add(0x60) as *const i32).read_unaligned()); if !known.contains(&key) && worn(c, |e| e == STUDIED).is_some() { known.push(key); n += 1 } }
    n
}
