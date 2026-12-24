//! Le reliquaire : jusqu'a trois reliques dont les effets demeurent sans qu'elles soient portees. Aussi ce que le script demande pour les reliques.
//!
//! Elden Ring n'a que quatre emplacements a l'ecran d'equipement. Utiliser le reliquaire y range les reliques portees, jamais les
//! talismans du jeu ; le script donne ensuite
//! leurs effets au heros. Son contenu est note par personnage dans vessels.txt, a cote de la DLL, et inscrit dans sa description en jeu.
use super::*;

pub static REMOVE: AtomicUsize = AtomicUsize::new(0);         // retire un effet : (liste d'effets, numero)
pub static WORDS: AtomicUsize = AtomicUsize::new(0);          // textes du jeu : adresse de la table
pub static SAY: AtomicUsize = AtomicUsize::new(0);            // (table, 0, categorie, numero) -> texte
type Say = unsafe extern "system" fn(*mut u8, u32, u32, u32) -> *mut u16;

const VESSEL: u32 = 7_700_000;                                // voir tools/relics.py
const ROOM: usize = 260;
const WORN: usize = 0x3DC;                                    // les quatre talismans portes, dans la fiche du joueur
const NAME: usize = 0x9C;
struct Vessel { who: String, kept: Vec<i32>, told: Option<(usize, Vec<i32>)> }
static HELD: Mutex<Option<Vessel>> = Mutex::new(None);

unsafe fn sheet() -> Option<*mut u8> { let d = *(player()?.add(0x580) as *const *mut u8); (!d.is_null()).then_some(d) }
/// Heros dont ce joueur porte la tenue (voir classes.py) : le torse est quatre cases avant les talismans.
pub unsafe fn outfit(sheet: *mut u8) -> Option<i32> {
    let i = (sheet.add(WORN - 16) as *const i32).read_unaligned() - 9_500_100;
    if (190_000..200_000).contains(&i) { Some(8) } else { ((0..100_000).contains(&i) && i % 10_000 == 0).then_some(i / 10_000 + 1) }
}
unsafe fn worn_charms() -> Vec<i32> { sheet().map_or(vec![], |d| (0..4).map(|k| (d.add(WORN + 4 * k) as *const i32).read_unaligned()).filter(|i| *i > 0).collect()) }
/// Numeros donnes aux quarante reliques par tools/relics.py ; tout autre talisman vient d'Elden Ring.
fn relic(id: &i32) -> bool { (7_700_000..7_700_400).contains(id) }
unsafe fn owned(id: i32) -> bool { carried(id | 0x2000_0000) }
/// L'inventaire contient l'objet ; son numero porte son genre : 0x2 pour un talisman, 0x4 pour un objet.
unsafe fn carried(id: i32) -> bool { bag().is_some_and(|b| b.contains(&id)) }
/// Numeros de tous les objets de l'inventaire ; rien s'il ne peut pas etre lu.
pub unsafe fn bag() -> Option<Vec<i32>> {
    let d = sheet()?; let (list, room) = (*(d.add(0x418) as *const *mut u8), (d.add(0x414) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return None }
    Some((0..room as usize).map(|k| list.add(0x18 * k)).filter(|e| (*e as *const u32).read_unaligned() != 0).map(|e| (e.add(4) as *const i32).read_unaligned()).collect())
}
/// Effets d'un talisman, lus dans la table du jeu.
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
    text.lines().filter_map(|l| l.rsplit_once('=')).find(|(n, _)| *n == who).map_or(vec![], |(_, v)| v.split(',').filter_map(|x| x.trim().parse().ok()).filter(relic).collect())
}
fn write(who: &str, kept: &[i32]) {
    let Some(f) = file() else { return }; let text = fs::read_to_string(&f).unwrap_or_default();
    let mut lines: Vec<String> = text.lines().filter(|l| l.rsplit_once('=').is_some_and(|(n, _)| n != who)).map(String::from).collect();
    if !kept.is_empty() { lines.push(format!("{who}={}", kept.iter().map(|k| k.to_string()).collect::<Vec<_>>().join(","))) }
    let _ = fs::write(f, lines.join("\n") + "\n");
}

unsafe fn say(kinds: &[u32], id: u32) -> Option<*mut u16> {
    let (at, words) = (SAY.load(Relaxed), WORDS.load(Relaxed)); if at == 0 || words == 0 { return None }
    let table = *(words as *const *mut u8); if table.is_null() { return None }
    kinds.iter().map(|k| std::mem::transmute::<usize, Say>(at)(table, 0, *k, id)).find(|p| !p.is_null() && **p != 0)
}
/// Inscrit le contenu a la fin de la description, dans la place gardee par tools/relics.py.
unsafe fn tell(kept: &[i32]) -> Option<usize> {
    let text = say(&[24], VESSEL)?; let mut end = 0; while end < 2000 && *text.add(end) != 0 { end += 1 }
    // la place gardee suit la premiere ligne vide ; le texte raccourci par un passage precedent garde la sienne
    let start = (0..end).find(|k| *text.add(*k) == 10 && *text.add(*k + 1) == 10)? + 2;
    let mut line: Vec<u16> = vec![];
    for id in kept { if let Some(n) = say(&[13, 316, 416], *id as u32) { line.extend("- ".encode_utf16()); let mut k = 0; while k < 60 && *n.add(k) != 0 { line.push(*n.add(k)); k += 1 } line.push(10) } }
    line.truncate(ROOM - 2); line.push(0); let mut old = 0;
    if VirtualProtect(text.add(start) as *mut c_void, 2 * line.len(), 4, &mut old) == 0 { return None }
    std::ptr::copy_nonoverlapping(line.as_ptr(), text.add(start), line.len()); VirtualProtect(text.add(start) as *mut c_void, 2 * line.len(), old, &mut old);
    Some(text as usize)
}

/// Range les reliques portees dans le reliquaire de `room` places, les plus anciennes cedant la leur ; n'en porter aucune le vide. Rend leur nombre.
pub unsafe fn store(room: i32) -> i32 {
    let (Ok(mut held), Some(me)) = (HELD.lock(), who()) else { return 0 }; let room = room.clamp(0, 3) as usize;
    let mut kept = held.take().filter(|v| v.who == me).map_or_else(|| read(&me), |v| v.kept); let new: Vec<i32> = worn_charms().into_iter().filter(relic).collect();
    if new.is_empty() { kept.clear() }
    for id in new { kept.retain(|k| *k != id); kept.push(id) }
    while kept.len() > room { kept.remove(0); }
    write(&me, &kept); let n = kept.len() as i32; *held = Some(Vessel { who: me, kept, told: None }); n
}
unsafe fn works(id: i32) -> bool { owned(id) && !worn_charms().contains(&id) }
/// Pour l'ecran d'equipement, si le heros possede le reliquaire : (places, [(rang de l'image de la relique, son effet agit)]).
pub unsafe fn shown() -> Option<(usize, Vec<(i32, bool)>)> {
    let room = VALUES[9].load(Relaxed).clamp(0, 3) as usize; if room == 0 || !carried(VESSEL as i32 | 0x4000_0000) { return None }
    let me = who()?; let kept = { let held = HELD.try_lock().ok()?; held.as_ref().filter(|v| v.who == me).map(|v| v.kept.clone()) }.unwrap_or_else(|| read(&me));
    let t = rows(2)?; let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let all: Vec<(i32, u16)> = (0..count).map(|k| t.add(0x40 + 24 * k)).map(|e| ((e as *const i32).read_unaligned(), (t.add((e.add(8) as *const usize).read_unaligned() + 38) as *const u16).read_unaligned())).collect();
    let mut icons: Vec<u16> = all.iter().map(|a| a.1).filter(|i| *i != 0).collect(); icons.sort(); icons.dedup();
    let rank = |id: i32| all.iter().find(|a| a.0 == id).and_then(|a| icons.binary_search(&a.1).ok());
    Some((room, kept.iter().take(room).filter_map(|id| Some((rank(*id)? as i32, works(*id)))).collect()))
}
/// Effet `j` de la relique rangee a la place `slot`, ou 0 : place vide, relique perdue ou portee.
pub unsafe fn stored(slot: i32, j: i32) -> i32 {
    let (Ok(mut held), Some(me)) = (HELD.lock(), who()) else { return 0 };
    if held.as_ref().map_or(true, |v| v.who != me) { let kept = read(&me); *held = Some(Vessel { who: me, kept, told: None }) }
    let v = held.as_mut().unwrap();
    if slot == 0 && j == 0 { let at = say(&[24], VESSEL).map_or(0, |p| p as usize); if at != 0 && v.told.as_ref().map_or(true, |t| t.0 != at || t.1 != v.kept) { v.told = tell(&v.kept).map(|p| (p, v.kept.clone())) } }
    let Some(id) = v.kept.get(slot as usize).copied() else { return 0 }; let Some(effects) = charm(id) else { return 0 };
    if !works(id) { return 0 }
    effects.get(j as usize).copied().unwrap_or(0).max(0)
}
/// Retire l'effet `id` de `c`, sauf si un talisman porte le donne. Rend 1 s'il etait la.
pub unsafe fn remove(c: *mut u8, id: i32) -> i32 {
    let at = REMOVE.load(Relaxed); if at == 0 || worn(c, |e| e == id).is_none() { return 0 }
    if player() == Some(c) && worn_charms().iter().any(|w| charm(*w).is_some_and(|c| c.contains(&id))) { return 0 }
    let list = *(c.add(0x178) as *const *mut u8); std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> bool>(at)(list, id) as i32
}
/// Le heros perd `part` centiemes de sa vie, sans en mourir.
pub unsafe fn wound(part: i32) -> i32 { player().and_then(|p| vitality(p)).map_or(0, |h| { let most = *h.add(1); if *h > 0 { *h = (*h - most * part / 100).max(1) } *h }) }

/// Erudit : ennemis analyses pour la premiere fois depuis la derniere question.
const STUDIED: i32 = 708000;
static KNOWN: Mutex<Vec<(usize, i32)>> = Mutex::new(vec![]);
pub unsafe fn specimens() -> i32 {
    let Ok(mut known) = KNOWN.lock() else { return 0 }; let all = crowd(); let mut n = 0;
    known.retain(|k| all.iter().any(|c| *c as usize == k.0));                               // un ennemi revenu apres un repos compte de nouveau
    for c in all { let key = (c as usize, (c.add(0x60) as *const i32).read_unaligned()); if !known.contains(&key) && worn(c, |e| e == STUDIED).is_some() { known.push(key); n += 1 } }
    n
}
