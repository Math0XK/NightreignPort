//! Compagnon de Nightreign Port : repond aux questions que le script du joueur (nightfarer.lua) ne peut pas poser a Elden Ring.
//!
//! Rien n'est ecrit sur le disque du jeu, et aucune fonction reseau n'est touchee. La DLL :
//!   - lit nightfarer.ini, a cote d'elle : les options, a partager entre joueurs ;
//!   - ajoute des numeros a la fonction `env` du script (9500 et suivants) ;
//!   - lance des rayons contre le decor, pour l'escalade ;
//!   - appelle les esprits de la Revenante sans stele ni limite, et leur garde leur aspect de fantome ;
//!   - anime l'affichage de Nightreign (hud.rs) ;
//!   - lit les touches de la competence et de la technique ultime (pad.rs) ;
//!   - garde les reliques du reliquaire et compte ce que demandent les reliques (relics.rs) ;
//!   - regarde ce que font les autres joueurs : releve, technique ultime offerte (allies.rs).
//! Les adresses sont cherchees par motif : si une mise a jour du jeu en deplace une, seule l'option concernee s'eteint.
mod allies;
mod creation;
#[cfg(feature = "essai")]
mod essai;
mod hud;
mod pad;
mod phantom;
mod powers;
mod relics;
mod rest;
mod risen;
mod spells;
use std::ffi::c_void;
use std::fs;
use std::path::PathBuf;
use std::sync::atomic::{AtomicI32, AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;
use std::collections::HashMap;
use std::time::Instant;

#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> *mut u8;
    fn GetModuleFileNameW(module: *mut c_void, out: *mut u16, size: u32) -> u32;
    fn VirtualAlloc(at: *mut c_void, size: usize, kind: u32, protect: u32) -> *mut u8;
    fn FlushInstructionCache(process: isize, at: *const c_void, size: usize) -> i32;
    fn VirtualProtect(at: *mut c_void, size: usize, new: u32, old: *mut u32) -> i32;
    fn DisableThreadLibraryCalls(module: *mut c_void) -> i32;
    fn AddVectoredExceptionHandler(first: u32, handler: unsafe extern "system" fn(*const *const u8) -> i32) -> *mut c_void;
}

const VERSION: i32 = 1;
/// Options de nightfarer.ini, dans l'ordre des numeros vus par le script : (nom, valeur par defaut).
const OPTIONS: [(&str, i32); 14] = [
    ("fall_damage", 0), ("climbing", 1), ("revive", 1), ("unlimited_spirits", 1),
    ("infinite_arrows", 1), ("gauges", 1), ("sprint", 1), ("log", 0),
    ("ultimate_invincibility", 1), ("grail_relic_slots", 3), ("relics", 1), ("armor_scaling", 1), ("quick_rest", 0),
    ("carried_spells", 1)];
static VALUES: [AtomicI32; 14] = [const { AtomicI32::new(0) }; 14];

type Callback = unsafe extern "system" fn(*mut c_void) -> i32;
type Argument = unsafe extern "system" fn(*mut c_void, i32) -> i32;
type Ray = unsafe extern "system" fn(*mut c_void, u32, *const V4, *const V4) -> bool;

#[repr(C, align(16))]
#[derive(Clone, Copy)]
struct V4([f32; 4]);

static ENV: AtomicUsize = AtomicUsize::new(0);
static ARGUMENT: AtomicUsize = AtomicUsize::new(0);
static RAY: AtomicUsize = AtomicUsize::new(0);
static PHYSICS: AtomicUsize = AtomicUsize::new(0);
static WORLD: AtomicUsize = AtomicUsize::new(0);
static PLAYER: AtomicUsize = AtomicUsize::new(0);
static ALLOW: AtomicUsize = AtomicUsize::new(0);
static ACTIVE: AtomicUsize = AtomicUsize::new(0);
static CALL: AtomicUsize = AtomicUsize::new(0);
static LOOK: AtomicUsize = AtomicUsize::new(0);
static CONTEXT: AtomicUsize = AtomicUsize::new(0);

fn folder(module: *mut c_void) -> PathBuf {
    let mut name = [0u16; 1024];
    let n = unsafe { GetModuleFileNameW(module, name.as_mut_ptr(), 1024) } as usize;
    PathBuf::from(String::from_utf16_lossy(&name[..n])).parent().map(PathBuf::from).unwrap_or_default()
}

fn options(dir: &PathBuf) {
    for (k, (_, v)) in OPTIONS.iter().enumerate() { VALUES[k].store(*v, Relaxed) }
    let Ok(text) = fs::read_to_string(dir.join("nightfarer.ini")) else { return };
    for line in text.trim_start_matches('\u{feff}').lines() {
        let line = line.split(';').next().unwrap_or("");
        let Some((name, value)) = line.split_once('=') else { continue };
        if let Some(k) = ["skill_key", "ultimate_key"].iter().position(|o| *o == name.trim()) {
            if let Some(v) = pad::key(value.trim()) { pad::KEYS[k].store(v, Relaxed) }
            continue
        }
        let Some(k) = OPTIONS.iter().position(|o| o.0 == name.trim()) else { continue };
        let v = match value.trim() { "yes" => Some(1), "no" => Some(0), x => x.parse().ok() };
        if let Some(v) = v { VALUES[k].store(v, Relaxed) }
    }
}

/// Code du jeu en memoire : (debut, taille) des sections executables.
unsafe fn code(base: *mut u8) -> Vec<(*mut u8, usize)> { sections(base, |flags| flags & 0x2000_0000 != 0) }
unsafe fn sections(base: *mut u8, wanted: fn(u32) -> bool) -> Vec<(*mut u8, usize)> {
    let pe = base.add((base.add(0x3c) as *const u32).read_unaligned() as usize);
    let count = (pe.add(6) as *const u16).read_unaligned() as usize;
    let table = pe.add(24 + (pe.add(20) as *const u16).read_unaligned() as usize);
    (0..count).filter_map(|k| {
        let s = table.add(40 * k); let word = |o| (s.add(o) as *const u32).read_unaligned();
        wanted(word(36)).then(|| (base.add(word(12) as usize), word(8) as usize))
    }).collect()
}

/// Seul endroit du code qui suit ce motif (« ?? » : octet quelconque), ou rien s'il y en a zero ou plusieurs.
unsafe fn find(code: &[(*mut u8, usize)], pattern: &str) -> Option<*mut u8> {
    let p: Vec<Option<u8>> = pattern.split_whitespace().map(|t| u8::from_str_radix(t, 16).ok()).collect();
    let first = p[0]?; let mut out = None;
    for &(at, size) in code {
        let bytes = std::slice::from_raw_parts(at, size);
        for i in 0..size.saturating_sub(p.len()) {
            if bytes[i] == first && p.iter().enumerate().all(|(k, b)| b.map_or(true, |b| bytes[i + k] == b)) {
                if out.is_some() { return None }
                out = Some(at.add(i));
            }
        }
    }
    out
}

/// Adresse visee par une instruction dont le deplacement, sur 4 octets, est a `at` et finit l'instruction.
unsafe fn target(at: *mut u8) -> usize { at.add(4).offset((at as *const i32).read_unaligned() as isize) as usize }

/// 1 si un esprit est la, ou en train d'arriver ou de partir.
unsafe fn spirit() -> i32 {
    if ACTIVE.load(Relaxed) == 0 || player().is_none() { return 0 }
    let m = *((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30) as *const *mut u8); if m.is_null() { return 0 }
    let ask: unsafe extern "system" fn(*mut u8) -> bool = std::mem::transmute(ACTIVE.load(Relaxed));
    (ask(m) || (m.add(0x20) as *const i32).read_unaligned() >= 0) as i32
}

/// Esprits de la Revenante (NpcParam) et leur aspect (PhantomParam), voir skilldata.py.
const FAMILY: [i32; 3] = [137090000, 143490000, 149610000];
const GHOST: i32 = 1000;
/// Aspect d'un personnage. Seamless Co-op donne aux esprits celui de leur maitre : on repond avant lui, pour la famille seulement.
unsafe extern "system" fn look(chr: *mut u8, b: usize, c: usize, d: usize) -> i32 {
    if FAMILY.contains(&(chr.add(0x60) as *const i32).read_unaligned()) || risen::is(chr) || phantom::is(chr) { return GHOST }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, usize, usize, usize) -> i32>(LOOK.load(Relaxed))(chr, b, c, d)
}
/// Remplace l'adresse `own` par `new` dans les tables d'adresses du jeu ; la fonction elle-meme n'est pas modifiee.
unsafe fn swap(base: *mut u8, own: usize, new: usize) -> usize {
    let mut n = 0;
    for (at, size) in sections(base, |flags| flags & 0xA000_0000 == 0 && flags & 0x40 != 0) {
        for k in 0..size / 8 {
            let slot = (at as *mut usize).add(k); let mut old = 0;
            if slot.read_volatile() != own || VirtualProtect(slot as *mut c_void, 8, 4, &mut old) == 0 { continue }
            slot.write_volatile(new); VirtualProtect(slot as *mut c_void, 8, old, &mut old); n += 1;
        }
    }
    n
}
/// Voix d'un heros : celle de Nightreign (71 a 80, voir skilldata.py), d'apres sa tenue. La voix choisie a la creation reste dans la sauvegarde.
/// Chaque ordinateur repond pour tous les joueurs qu'il voit.
static VOICE: AtomicUsize = AtomicUsize::new(0);
static ASKED: AtomicUsize = AtomicUsize::new(0);
unsafe extern "system" fn voice(chr: *mut u8) -> u8 {
    let own = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> u8>(VOICE.load(Relaxed))(chr); ASKED.fetch_add(1, Relaxed);
    let sheet = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> *mut u8>(*(*(chr as *const *const usize)).add(0x168 / 8))(chr);
    if sheet.is_null() { own } else { relics::outfit(sheet).map_or(own, |hero| 70 + hero as u8) }
}
unsafe fn dress(base: *mut u8, own: usize) -> usize { LOOK.store(own, Relaxed); swap(base, own, look as *const () as usize) }

/// L'esprit que le heros a appele, une fois son corps la.
unsafe fn ghost() -> Option<*mut u8> {
    if ACTIVE.load(Relaxed) == 0 || player().is_none() { return None }
    let ptr = |a: *mut u8| { let p = *(a as *const *mut u8); (!p.is_null()).then_some(p) };
    let m = ptr((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30))?; let head = ptr(m.add(0x78))?; let group = ptr(head.add(8))?; if group == head { return None }
    let list = ptr(group.add(0x30))?; let mut x = ptr(list)?;
    for _ in 0..16 {
        if x == list { break }
        if let Some(c) = ptr(x.add(0x10)) { if FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) { ptr(ptr(c.add(0x190))?)?; return Some(c) } }
        x = ptr(x)?;
    }
    None
}
/// Vie de l'esprit present, en milliemes ; `new` >= 0 la change (il revient avec celle qu'il avait). -1 : pas d'esprit.
unsafe fn life(new: i32) -> i32 {
    let Some(h) = ghost().and_then(|c| vitality(c)) else { return -1 }; let most = *h.add(1) as i64;
    if new >= 0 { *h = (most * new.clamp(1, 1000) as i64 / 1000).max(1) as i32 }
    ((*h as i64 * 1000 + most - 1) / most) as i32
}

/// Appelle l'esprit `id`, ou renvoie celui qui est la : ce que fait l'effet d'une cendre, mais sans stele et autant de fois qu'on veut.
/// Rend 2 si un esprit s'en va, 1 s'il arrive, 0 si le jeu refuse (pas de place, ou esprits interdits par Seamless Co-op).
/// Seamless n'autorise qu'un appel par repos et le note chez lui : on ne touche ni a son compte ni a ses fonctions.
unsafe fn summon(id: i32) -> i32 {
    let at = CALL.load(Relaxed); if at == 0 || VALUES[3].load(Relaxed) == 0 || player().is_none() { return 0 }
    let m = *((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30) as *const *mut u8); if m.is_null() { return 0 }
    if spirit() != 0 { *m.add(0x28) = 1; return 2 }
    let allow = ALLOW.load(Relaxed); type Ask = unsafe extern "system" fn(*mut u8) -> bool;
    if allow != 0 && *(allow as *const u8) == 0xE9 && !std::mem::transmute::<usize, Ask>(allow)(m) { return 0 } // remplacee par Seamless : son reglage
    let place: Ask = std::mem::transmute(target((at as *mut u8).add(0x72)));
    if !place(m) { return 0 }
    (m.add(0xE4) as *mut i32).write_unaligned((m.add(0xE0) as *const i32).read_unaligned());
    (m.add(0x20) as *mut i32).write_unaligned(id); 1
}

unsafe fn player() -> Option<*mut u8> {
    let world = *(WORLD.load(Relaxed) as *const *mut u8).as_ref()?;
    if world.is_null() { return None }
    let p = *(world.add(PLAYER.load(Relaxed)) as *const *mut u8);
    (!p.is_null()).then_some(p)
}

// Personnages charges : tableau du monde, 0xCC0 apres le joueur (debut, fin).
const CROWD: usize = 0xCC0;
unsafe fn crowd() -> Vec<*mut u8> {
    if player().is_none() { return vec![] }
    let world = *(WORLD.load(Relaxed) as *const *mut u8); let at = world.add(PLAYER.load(Relaxed) + CROWD) as *const usize; let (first, last) = (*at, *at.add(1));
    if first < 0x10000 || last < first || last - first > 0x8000 || (last - first) % 8 != 0 { return vec![] }
    (first..last).step_by(8).map(|a| *(a as *const *mut u8)).filter(|c| !c.is_null() && !(*(c.add(0x190) as *const *mut u8)).is_null()).collect()
}
/// Points de vie : adresse des points restants (le maximum suit).
unsafe fn vitality(c: *mut u8) -> Option<*mut i32> {
    let data = **(c.add(0x190) as *const *const *mut u8); if data.is_null() { return None }
    let p = data.add(0x138) as *mut i32; (*p.add(1) > 0).then_some(p)
}
/// Premier effet porte par `c` dont le numero convient : son maillon dans la liste, et ce numero.
unsafe fn worn(c: *mut u8, wanted: impl Fn(i32) -> bool) -> Option<(*mut u8, i32)> {
    let list = *(c.add(0x178) as *const *mut u8); if list.is_null() { return None }
    let mut e = *(list.add(8) as *const *mut u8);
    for _ in 0..200 {
        if e.is_null() { break }
        let id = (e.add(8) as *const i32).read_unaligned(); if wanted(id) { return Some((e, id)) }
        e = *(e.add(0x30) as *const *mut u8);
    }
    None
}

/// Anachorete : element (1 magie, 2 feu, 3 foudre, 4 sacre) dont l'ennemi devant le heros porte la trace ; `take` l'efface.
const TRACES: i32 = 9700480;
unsafe fn residue(take: bool) -> i32 {
    let (Some(me), Some((at, dx, dz))) = (player(), stance()) else { return 0 };
    let mut best: Option<(f32, *mut u8, i32)> = None;
    for c in crowd() {
        if c == me || !vitality(c).is_some_and(|h| *h > 0) { continue }
        let Some((node, id)) = worn(c, |id| (TRACES + 1..=TRACES + 4).contains(&id)) else { continue };
        let body = *((*(c.add(0x190) as *const *mut u8)).add(0x68) as *const *mut u8); if body.is_null() { continue }
        let p = (body.add(0x70) as *const [f32; 3]).read_unaligned(); let (x, y, z) = (p[0] - at.0[0], p[1] - at.0[1], p[2] - at.0[2]);
        let far = (x * x + y * y + z * z).sqrt(); let flat = (x * x + z * z).sqrt().max(0.01); let facing = (x * dx + z * dz) / flat;
        if far > 25.0 || (facing < 0.5 && far > 2.0) { continue }
        let rank = far * (2.0 - facing); if best.map_or(true, |b| rank < b.0) { best = Some((rank, node, id - TRACES)) }
    }
    let Some((_, node, element)) = best else { return 0 };
    if take { for o in [0x40, 0x44] { (node.add(o) as *mut f32).write_unaligned(0.001) } }           // temps restant : +0x44 fait foi, +0x40 le recopie
    element
}

/// Communion : ce que perd un ennemi lie, les autres le perdent aussi. Rend le total perdu. `floor` : vie qu'il leur reste au moins (en
/// cooperation, seule la partie de l'hote decide d'une mort).
const LINKED: i32 = 708160;
static BOUND: Mutex<Option<HashMap<usize, i32>>> = Mutex::new(None);
unsafe fn share(floor: i32) -> i32 {
    let Ok(mut bound) = BOUND.lock() else { return 0 }; let before = bound.take().unwrap_or_default(); let mut now = HashMap::new();
    let mut linked = vec![];
    for c in crowd() { if worn(c, |id| id == LINKED).is_some() { if let Some(h) = vitality(c) { let was = *before.get(&(c as usize)).unwrap_or(&*h); linked.push((c, h, (was - *h).max(0))) } } }
    let total: i32 = linked.iter().map(|l| l.2).sum();
    for (c, h, own) in linked { let hp = *h; if hp > floor && total > own { *h = (hp - (total - own)).max(floor) } now.insert(c as usize, *h); }
    *bound = Some(now); total
}

/// Marquage : une marque retient ce que perd son porteur, d'ou que viennent les coups. A un dixieme de sa vie elle se brise : degats, et
/// posture entamee (seuil et puissance ne sont ecrits nulle part dans les donnees de Nightreign). Une marque renouvelee garde son compte.
/// Rend le nombre de marques brisees.
const MARK: i32 = 9700385;
/// Relique « Cire a cachet craquelee » : une marque dure 22 s au lieu de 17, comme dans Nightreign.
const WAX: i32 = 9700608;
const LASTING: f32 = 22.0;
static WOUNDS: Mutex<Option<HashMap<usize, (i32, i32)>>> = Mutex::new(None);
/// Milieu du torse, ou Nightreign accroche la marque : aux deux tiers de la taille.
unsafe fn chest(c: *mut u8) -> Option<[f32; 3]> {
    let body = *((*(c.add(0x190) as *const *mut u8)).add(0x68) as *const *mut u8); if body.is_null() { return None }
    let p = (body.add(0x70) as *const [f32; 3]).read_unaligned(); let tall = (body.add(0x2E0) as *const f32).read_unaligned();
    Some([p[0], p[1] + if (0.1..60.0).contains(&tall) { tall * 0.65 } else { 1.2 }, p[2]])
}
/// Marques visibles : porteur, place, part (0 a 1) des degats qui la briseront, secondes restantes.
unsafe fn brands() -> Vec<(usize, [f32; 3], f32, f32)> {
    let sums = WOUNDS.lock().ok().and_then(|w| w.clone()).unwrap_or_default();
    crowd().into_iter().filter_map(|c| {
        let (node, _) = worn(c, |id| id == MARK)?; let h = vitality(c)?; if *h <= 0 { return None }
        let sum = sums.get(&(c as usize)).map_or(0, |w| w.1);
        Some((c as usize, chest(c)?, (sum as f32 * 10.0 / *h.add(1) as f32).min(1.0), (node.add(0x44) as *const f32).read_unaligned()))
    }).collect()
}
unsafe fn brand(floor: i32) -> i32 {
    let Ok(mut all) = WOUNDS.lock() else { return 0 }; let before = all.take().unwrap_or_default(); let mut now = HashMap::new(); let mut broken = 0; let wax = allies::wears(WAX);
    for c in crowd() {
        let (Some((node, _)), Some(h)) = (worn(c, |id| id == MARK), vitality(c)) else { continue }; if *h <= 0 { continue }
        if wax && !before.contains_key(&(c as usize)) { (node.add(0x44) as *mut f32).write_unaligned(LASTING) }
        let (was, sum) = *before.get(&(c as usize)).unwrap_or(&(*h, 0)); let sum = sum + (was - *h).max(0); let full = *h.add(1);
        if sum < (full / 10).max(1) { now.insert(c as usize, (*h, sum)); continue }
        *h = (*h - full * 6 / 100).max(floor); broken += 1;
        let poise = *((*(c.add(0x190) as *const *mut u8)).add(0x40) as *const *mut u8);
        if !poise.is_null() { let p = poise.add(0x10) as *mut f32; let top = *p.add(1); if top > 0.0 && top < 10000.0 && *p > 0.0 { *p = (*p - 40.0).max(0.1) } }
        if let Some(at) = chest(c) { hud::burst(c as usize, at) }
        for o in [0x40, 0x44] { (node.add(o) as *mut f32).write_unaligned(0.001) }
    }
    *all = Some(now); broken
}

/// Une arme de gauche tenue a deux mains range celle de droite, et avec elle les objets de competence qui y sont joints :
/// revenir a une arme par main. Prise : 1 une par main, 2 celle de gauche a deux mains, 3 celle de droite.
unsafe fn grip() -> i32 {
    let Some(p) = player() else { return 0 }; let data = *(p.add(0x580) as *const *mut u8); if data.is_null() { return 0 }
    let style = data.add(0x324) as *mut i32; if *style != 2 { return 0 }
    *style = 1; 1
}

/// Fleches infinies : retient la quantite de chaque sorte de fleche ou de carreau de l'inventaire, et la retablit apres un tir.
/// `state` : 0 rien, 1 retenir, 2 un tir est en cours. Fiche d'un objet : 0x18 octets (marque, numero, quantite...).
static ARROWS: Mutex<Option<HashMap<u32, i32>>> = Mutex::new(None);
unsafe fn quiver(state: i32) -> i32 {
    let Ok(mut known) = ARROWS.lock() else { return 0 };
    if state == 0 { *known = None; return 0 }
    let Some(p) = player() else { return 0 }; let data = *(p.add(0x580) as *const *mut u8); if data.is_null() { return 0 }
    let (list, room) = (*(data.add(0x418) as *const *mut u8), (data.add(0x414) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return 0 }
    let known = known.get_or_insert_with(HashMap::new); let mut n = 0;
    for k in 0..room as usize {
        let e = list.add(0x18 * k); let mark = (e as *const u32).read_unaligned(); let id = (e.add(4) as *const i32).read_unaligned();
        if mark >> 28 != 8 || !(50_000_000..55_000_000).contains(&id) { continue }
        let count = e.add(8) as *mut i32; let before = known.get(&mark).copied().unwrap_or(0); n += 1;
        // la derniere fleche tiree ferait disparaitre l'objet : en garder deux
        if state == 2 { let keep = if (1..=4).contains(&(before - *count)) { before } else { *count }.max(2); if keep != *count { *count = keep } }
        known.insert(mark, *count);
    }
    n
}

/// Artisanat de l'Erudit : un objet utilise assez souvent passe au niveau 2, puis 3. Les lignes LEVELS + 10 x objet + niveau de la table des
/// objets (tools/skilldata.py, bagcraft) disent quoi lancer (+4) et apres combien d'usages (+8) ; on l'ecrit dans la ligne de l'objet, dans la
/// memoire de ce joueur seulement. `state` : 0 autre heros (tout redevient normal), 1 rien, 2 un objet vient d'etre utilise.
const LEVELS: i32 = 90_000_000;
static TABLES: AtomicUsize = AtomicUsize::new(0);
struct Craft { row: usize, steps: [(i32, i32); 3], uses: i32, held: Option<i32> }
static CRAFT: Mutex<Option<(usize, HashMap<i32, Craft>)>> = Mutex::new(None);
/// Table des objets (la quatrieme). Seamless Co-op y ajoute les siens en cours de partie : elle peut changer de place.
unsafe fn stock() -> Option<*const u8> { rows(3) }
unsafe fn rows(table: usize) -> Option<*const u8> {
    let ptr = |a: *const u8, o: usize| { let p = *(a.add(o) as *const *const u8); (!p.is_null()).then_some(p) };
    let all = *(TABLES.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    ptr(ptr(ptr(all, 0x88 + table * 0x48)?, 0x80)?, 0x80)
}
unsafe fn goods(t: *const u8) -> HashMap<i32, Craft> {
    let count = (t.add(10) as *const u16).read_unaligned() as usize;
    let rows: HashMap<i32, usize> = (0..count).map(|k| { let e = t.add(0x40 + 24 * k); ((e as *const i32).read_unaligned(), t as usize + (e.add(8) as *const usize).read_unaligned()) }).collect();
    let read = |row: usize, o: usize| ((row + o) as *const i32).read_unaligned();
    rows.iter().filter(|(id, _)| (LEVELS..LEVELS + 1_000_000).contains(*id) && **id % 10 == 1).filter_map(|(id, _)| {
        let own = (id - LEVELS) / 10; let step = |k| rows.get(&(id + k)).map(|r| (read(*r, 4), read(*r, 8)));
        Some((own, Craft { row: *rows.get(&own)?, steps: [step(0)?, step(1)?, step(2)?], uses: 0, held: None }))
    }).collect()
}
unsafe fn bagcraft(state: i32) -> i32 {
    let Ok(mut craft) = CRAFT.lock() else { return 0 };
    if state == 0 && craft.is_none() { return 0 }
    let Some(t) = stock() else { return 0 };
    if craft.as_ref().map_or(true, |c| c.0 != t as usize) {                       // premiere fois, ou table deplacee : retrouver les lignes
        let old = craft.take(); let mut new = goods(t);
        if let Some((_, old)) = old { for (id, c) in old { if let Some(n) = new.get_mut(&id) { n.uses = c.uses; n.held = c.held } } }
        *craft = Some((t as usize, new));
    }
    if state == 0 { if let Some((_, all)) = craft.take() { for c in all.values() { ((c.row + 4) as *mut i32).write_unaligned(c.steps[0].0) } } return 0 }
    let (Some((_, all)), Some(p)) = (craft.as_mut(), player()) else { return 0 }; let data = *(p.add(0x580) as *const *mut u8); if data.is_null() { return 0 }
    let (list, room) = (*(data.add(0x418) as *const *mut u8), (data.add(0x414) as *const u32).read_unaligned()); if list.is_null() || room > 0x1000 { return 0 }
    let mut counts = HashMap::new();
    for k in 0..room as usize {
        let e = list.add(0x18 * k); let id = (e.add(4) as *const i32).read_unaligned();
        if (e as *const u32).read_unaligned() != 0 && id >> 28 == 4 { counts.insert(id & 0xFFF_FFFF, (e.add(8) as *const i32).read_unaligned()); }
    }
    let mut best = 0;
    for (id, c) in all.iter_mut() {
        let now = counts.get(id).copied().unwrap_or(0);
        if state == 2 && c.held.is_some_and(|h| h - now == 1) { c.uses += 1 }
        c.held = Some(now); let level = 1 + c.steps[1..].iter().filter(|s| c.uses >= s.1).count(); best = best.max(level as i32);
        let at = (c.row + 4) as *mut i32; let want = c.steps[level - 1].0; if at.read_unaligned() != want { at.write_unaligned(want) }
    }
    best
}

/// Module physique du joueur : rotation a +0x50, position a +0x70.
unsafe fn body() -> Option<*mut u8> { physics(player()?) }
unsafe fn physics(c: *mut u8) -> Option<*mut u8> {
    let modules = *(c.add(0x190) as *const *mut u8); if modules.is_null() { return None }
    let b = *(modules.add(0x68) as *const *mut u8); (!b.is_null()).then_some(b)
}

/// Le script tourne aussi pour les autres joueurs et les fantomes : ne repondre que pour celui de cet ordinateur.
unsafe fn mine(state: *mut c_void) -> bool {
    let Some(p) = player() else { return false };
    let at = CONTEXT.load(Relaxed); if at == 0 { return false }
    let c = std::mem::transmute::<usize, unsafe extern "system" fn(*mut c_void) -> *const *const *mut u8>(at)(state);
    !c.is_null() && !(*c).is_null() && *(*c).add(5) == p
}

/// Personnage de ce script : le joueur de cet ordinateur, un autre joueur, un fantome.
unsafe fn owner(state: *mut c_void) -> Option<*mut u8> {
    let at = CONTEXT.load(Relaxed); if at == 0 { return None }
    let c = std::mem::transmute::<usize, unsafe extern "system" fn(*mut c_void) -> *const *const *mut u8>(at)(state);
    if c.is_null() || (*c).is_null() { return None }
    let me = *(*c).add(5); (!me.is_null() && physics(me).is_some()).then_some(me)
}

/// Position des pieds et direction du regard (vecteur unitaire horizontal).
unsafe fn stance() -> Option<(V4, f32, f32)> {
    let b = body()?; let (x, z) = facing(b); Some((V4((b.add(0x70) as *const [f32; 4]).read_unaligned()), x, z))
}
/// Direction du regard (x, z) : un personnage regarde vers -z de son repere (mesure en marchant).
unsafe fn facing(b: *mut u8) -> (f32, f32) {
    let [x, y, z, w] = (b.add(0x50) as *const [f32; 4]).read_unaligned(); (-2.0 * (x * z + w * y), 2.0 * (x * x + y * y) - 1.0)
}

unsafe fn hit(from: [f32; 3], way: [f32; 3]) -> bool {
    let holder = *(PHYSICS.load(Relaxed) as *const *mut u8); if holder.is_null() { return false }
    let world = *(holder.add(0x98) as *const *mut c_void); if world.is_null() { return false }
    let (a, b) = (V4([from[0], from[1], from[2], 1.0]), V4([way[0], way[1], way[2], 0.0]));
    std::mem::transmute::<usize, Ray>(RAY.load(Relaxed))(world, 0x5D, &a, &b)
}

/// Rayon horizontal vers `angle` degres (0 : devant), a `height` cm au-dessus des pieds, sur `reach` cm. Rend 1 s'il touche.
unsafe fn probe(angle: i32, height: i32, reach: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((at, sx, sz)) = stance() else { return 0 };
    let (s, c) = (angle as f32).to_radians().sin_cos(); let (dx, dz) = (sx * c + sz * s, sz * c - sx * s);
    let far = reach as f32 / 100.0;
    hit([at.0[0], at.0[1] + height as f32 / 100.0, at.0[2]], [dx * far, 0.0, dz * far]) as i32
}

/// Rayon vertical : part `ahead` cm devant et `height` cm au-dessus des pieds, sur `reach` cm (negatif : vers le bas).
unsafe fn plumb(ahead: i32, height: i32, reach: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((at, dx, dz)) = stance() else { return 0 };
    let d = ahead as f32 / 100.0;
    hit([at.0[0] + dx * d, at.0[1] + height as f32 / 100.0, at.0[2] + dz * d], [0.0, reach as f32 / 100.0, 0.0]) as i32
}

// Escalade, dans les proportions des animations de Nightreign : (hauteur minimale du rebord, distance des pieds aux mains, duree)
const CLIMBS: [(f32, f32, f32); 3] = [(0.35, 0.0, 0.60), (0.90, 1.16, 0.20), (1.45, 1.44, 0.22)];
const REACH: f32 = 2.4;
#[derive(Clone, Copy)]
struct Climb { since: Option<Instant>, kind: usize, base: [f32; 3], from: [f32; 3], hang: [f32; 3], top: [f32; 3] }
static CLIMB: Mutex<Climb> = Mutex::new(Climb { since: None, kind: 0, base: [0.0; 3], from: [0.0; 3], hang: [0.0; 3], top: [0.0; 3] });

/// Longueur, entre `low` et `high`, a partir de laquelle un rayon touche ; rien s'il ne touche jamais.
unsafe fn reach(from: [f32; 3], way: [f32; 3], mut low: f32, mut high: f32) -> Option<f32> {
    let ray = |d: f32| hit(from, [way[0] * d, way[1] * d, way[2] * d]);
    if ray(low) || !ray(high) { return None }
    for _ in 0..8 { let m = (low + high) / 2.0; if ray(m) { high = m } else { low = m } }
    Some(high)
}

/// Rebord a portee de mains devant le heros : 3 haut, 2 moyen, 1 bas, 0 aucun. Le retient pour l'escalade.
unsafe fn ledge() -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((V4([x, y, z, _]), dx, dz)) = stance() else { return 0 };
    let front = [dx, 0.0, dz];
    // le mur : premier contact parmi quatre hauteurs
    let Some(near) = [0.3, 0.75, 1.2, 1.65].iter().filter_map(|h| reach([x, y + h, z], front, 0.05, 0.75)).reduce(f32::min) else { return 0 };
    if hit([x, y + 1.0, z], [0.0, REACH + 0.4, 0.0]) { return 0 }                           // un plafond
    let over = near + 0.25; let above = [x + dx * over, y + REACH, z + dz * over];
    if hit([x, y + REACH, z], [dx * over, 0.0, dz * over]) { return 0 }                     // le mur continue
    let Some(down) = reach(above, [0.0, -1.0, 0.0], 0.02, REACH - 0.3) else { return 0 };
    let h = REACH - down;
    if hit([above[0], y + h + 0.1, above[2]], [0.0, 1.5, 0.0]) { return 0 }                // pas la place de s'y tenir
    let edge = reach([x, y + h - 0.12, z], front, 0.02, over + 0.3).unwrap_or(near);
    let Some(kind) = (0..3).rev().find(|k| h >= CLIMBS[*k].0) else { return 0 };
    let back = edge - 0.45;
    // un vrai rebord : aussi large que le heros, a peu pres droit, avec de quoi se tenir debout derriere, et rien entre lui et le heros
    let level = |side: f32, on: f32| reach([x + dx * on - dz * side, y + REACH, z + dz * on + dx * side], [0.0, -1.0, 0.0], 0.02, REACH - 0.1).is_some_and(|d| (REACH - d - h).abs() < 0.22);
    if ![(-0.28, over), (0.28, over), (0.0, edge + 0.5)].iter().all(|(s, o)| level(*s, *o)) { return 0 }
    if !allies::roomy([x + dx * (edge + 0.5), y + h, z + dz * (edge + 0.5)]) { return 0 }
    if hit([x + dx * back.max(0.0), y + 0.5, z + dz * back.max(0.0)], [0.0, h + 1.2, 0.0]) { return 0 }
    if [0.45, 1.3].iter().any(|t| hit([x + dx * back, y + h + t, z + dz * back], [dx * 1.2, 0.0, dz * 1.2])) { return 0 }
    let top = if kind == 0 { edge + 0.35 } else { edge + 0.05 };
    if let Ok(mut c) = CLIMB.lock() {
        *c = Climb { since: None, kind, base: allies::drift(), from: [x, y, z], hang: [x + dx * back, y + h - CLIMBS[kind].1, z + dz * back], top: [x + dx * top, y + h + 0.02, z + dz * top] };
    }
    kind as i32 + 1
}

/// Amene le heros au rebord trouve par ledge(). Rend 1 une fois arrive, 0 en chemin.
unsafe fn climb() -> i32 {
    let (Ok(mut c), Some(b)) = (CLIMB.lock(), body()) else { return 1 };
    if c.since.is_none() { allies::risk() }
    let now = allies::drift(); let here = |p| allies::moved(p, c.base, now); let (from, hang, top) = (here(c.from), here(c.hang), here(c.top)); *c = Climb { base: now, from, hang, top, ..*c };
    let since = *c.since.get_or_insert_with(Instant::now); let t = since.elapsed().as_secs_f32() / CLIMBS[c.kind].2;
    let done = t >= 1.0; let mix = |a: f32, b: f32, t: f32| a + (b - a) * t.clamp(0.0, 1.0);
    let at = if done { c.top }
        else if c.kind == 0 { let (up, on) = (t * 2.0, t * 1.6 - 0.4); [mix(c.from[0], c.top[0], on), mix(c.from[1], c.top[1], up), mix(c.from[2], c.top[2], on)] }
        else { [mix(c.from[0], c.hang[0], t), mix(c.from[1], c.hang[1], t), mix(c.from[2], c.hang[2], t)] };
    if t < 3.0 { (b.add(0x70) as *mut [f32; 3]).write_unaligned(at) }
    done as i32
}

// Stele du Forban. Dans Nightreign elle monte en portant ceux qui s'y trouvent ; Elden Ring n'anime pas l'objet d'un projectile et la
// fait surgir d'un coup : le Forban s'eleve juste avant, elle apparait sous ses pieds. Secondes depuis le debut du geste, metres.
const STELE: (f32, f32, f32) = (2.95, 0.22, 5.0);
#[derive(Clone, Copy)]
struct Rise { start: Instant, seen: Instant, base: [f32; 3], from: [f32; 3], aside: Option<[f32; 2]>, settled: i32 }
static RISE: Mutex<Option<Rise>> = Mutex::new(None);

/// Sommet de la stele, si le point `at` est pris dedans : de la pierre a portee dans quatre directions, et un dessus.
unsafe fn summit([x, y, z]: [f32; 3]) -> Option<f32> {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return None }
    let d = reach([x, y + 6.8, z], [0.0, -1.0, 0.0], 0.05, 4.8)?; let top = y + 6.8 - d;
    [1.0, 3.0].iter().all(|h| [(1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)].iter().all(|(a, b)| hit([x, y + h, z], [a * 3.4, 0.0, b * 3.4]))).then_some(top)
}

/// A chaque image du geste : souleve le Forban au moment voulu. Sous un plafond, il s'ecarte. Rend 1 pendant le mouvement.
unsafe fn rise() -> i32 {
    let (Ok(mut r), Some(b), Some((V4([x, y, z, _]), dx, dz))) = (RISE.lock(), body(), stance()) else { return 0 };
    let now = Instant::now(); if r.map_or(true, |r| r.seen.elapsed().as_secs_f32() > 0.3) { *r = Some(Rise { start: now, seen: now, base: allies::drift(), from: [x, y, z], aside: None, settled: 0 }) }
    let r = r.as_mut().unwrap(); r.seen = now; let shift = allies::drift(); r.from = allies::moved(r.from, r.base, shift); r.base = shift; let (birth, run, tall) = STELE; let t = r.start.elapsed().as_secs_f32();
    let place = |at: [f32; 3]| (b.add(0x70) as *mut [f32; 3]).write_unaligned(at);
    if t < birth - run {
        r.from = [x, y, z]; if t < birth - run - 0.1 || r.aside.is_some() || !hit([x, y + 0.5, z], [0.0, tall + 1.8, 0.0]) { return 0 }
        r.aside = (0..8).map(|k| (k as f32 * 45.0).to_radians().sin_cos()).map(|(s, c)| [dx * c + dz * s, dz * c - dx * s])
            .find(|w| [0.5, 1.4].iter().all(|h| !hit([x, y + h, z], [w[0] * 4.2, 0.0, w[1] * 4.2])) && hit([x + w[0] * 3.6, y + 1.0, z + w[1] * 3.6], [0.0, -2.5, 0.0]));
        return 0;
    }
    if t > birth + 0.5 || r.settled > 2 { return 0 }
    allies::risk();
    let [fx, fy, fz] = r.from; let s = ((t - birth + run) / run).clamp(0.0, 1.0);
    if let Some(w) = r.aside { if s < 1.0 { place([fx + w[0] * 3.6 * s, y, fz + w[1] * 3.6 * s]) } return 1 }
    match if t > birth - 0.1 { summit(r.from) } else { None } {
        Some(top) => { place([fx, top + 0.02, fz]); r.settled += 1 }
        None => place([fx, fy + tall * s * (2.0 - s), fz]),
    }
    1
}

/// Allie pris dans la stele au moment ou elle surgit : pose a son sommet.
unsafe fn hoist() -> i32 {
    let (Some(b), Some((V4([x, y, z, _]), ..))) = (body(), stance()) else { return 0 };
    let Some(top) = summit([x, y, z]) else { return 0 }; (b.add(0x70) as *mut [f32; 3]).write_unaligned([x, top + 0.02, z]); 1
}

/// Chute sans danger. Elden Ring tue en plein vol celui qui tombe depuis environ une seconde sans sol proche (minuterie du module de chute).
/// Elle repart de zero tant qu'un sol existe plus bas. Un sol lointain peut ne pas etre encore charge : sans sol visible, la minuterie n'est
/// rendue au jeu qu'apres six secondes. Les gouffres du jeu ont leurs propres zones mortelles, qui restent.
/// A l'arrivee, il tue aussi au-dela de vingt metres, quel que soit l'effet porte. Il mesure depuis la hauteur ou le pied a quitte le sol
/// (module physique, +0x154) : ce point suit la chute, a DROP metres au plus.
const DROP: f32 = 17.0;
static ABYSS: Mutex<Option<(Instant, Instant)>> = Mutex::new(None);              // debut et derniere image sans sol visible
unsafe fn float() -> i32 {
    let (Ok(mut abyss), Some(p), Some((V4([x, y, z, _]), ..))) = (ABYSS.lock(), player(), stance()) else { return 0 };
    if let Some(b) = body() { let from = b.add(0x154) as *mut f32; if *from - y > DROP && *from - y < 2000.0 { *from = y + DROP } }
    let fall = *((*(p.add(0x190) as *const *mut u8)).add(0x70) as *const *mut u8); if fall.is_null() { return 0 }
    let timer = fall.add(0x18) as *mut f32; if *timer <= 0.0 { return 0 }
    if hit([x, y + 0.5, z], [0.0, -300.0, 0.0]) { *abyss = None; *timer = 0.0; return 1 }
    let now = Instant::now(); let start = abyss.filter(|a| a.1.elapsed().as_secs_f32() < 0.5).map_or(now, |a| a.0); *abyss = Some((start, now));
    if start.elapsed().as_secs_f32() < 6.0 { *timer = 0.0; 1 } else { 0 }
}

/// Direction du mur touche, en degres par rapport au regard (0 devant, 90 a droite), ou 999.
unsafe fn wall() -> i32 {
    let near: Vec<i32> = (-7..=8).map(|k| k * 45 / 2).filter(|a| probe(*a, 60, 75) == 1 && probe(*a, 130, 75) == 1).collect();
    if near.is_empty() { return 999 }
    let (s, c) = near.iter().map(|a| (*a as f32).to_radians().sin_cos()).fold((0.0, 0.0), |(a, b), (s, c)| (a + s, b + c));
    s.atan2(c).to_degrees() as i32
}

unsafe extern "system" fn env(state: *mut c_void) -> i32 {
    let arg = |k| std::mem::transmute::<usize, Argument>(ARGUMENT.load(Relaxed))(state, k);
    let id = arg(1);
    match id {
        9500 => VERSION,
        9501 => VALUES.get(arg(2) as usize).map_or(0, |v| v.load(Relaxed)),
        9533 => owner(state).map_or(0, |c| allies::pace(c)),
        9516 => owner(state).map_or(0, |c| relics::remove(c, arg(2))),
        9551 => phantom::order(owner(state)),
        9503..=9599 if !mine(state) => if matches!(id, 9514 | 9517..=9521 | 9525 | 9531 | 9534 | 9540 | 9541 | 9546..=9548 | 9550) { 0 } else { 999 },
        9531 => { let what = arg(2); allies::ask(what, if what == 99 || what == 9 { arg(3) } else { 0 }) }
        9532 => allies::gauge(arg(2), arg(3)),
        9534 => allies::hook(),
        9535 => allies::tick(arg(2)),
        9536 => allies::anchor(arg(2)),
        9537 => allies::restage(arg(2), arg(3)),
        9514 => relics::store(arg(2)),
        9517 => relics::stored(arg(2), arg(3)),
        9518 => relics::specimens(),
        9519 => relics::wound(arg(2)),
        9525 => allies::spot(arg(2) != 0),
        9543 => rest::quick(),
        9544 => spells::carry(arg(2)),
        9545 => spells::ready(arg(2), arg(3) != 0, arg(4)),
        9546 => allies::earned(),
        9547 => allies::duty(arg(2) & 1 != 0, arg(2) & 2 != 0),
        9548 => allies::join(),
        9550 => risen::necromancy(arg(2)),
        9538 => allies::fly(arg(2), arg(3) as f32 / 10000.0),
        9540 => pad::held(arg(2)),
        9541 => pad::asked(arg(2), arg(3) != 0),
        #[cfg(feature = "essai")]
        9597 => { let t: String = (arg(2)..arg(3)).map(|k| format!("{k} {}\n", hud::icon(k))).collect(); if let Some(d) = DIR.lock().ok().and_then(|d| d.clone()) { let _ = fs::write(d.join("touches.txt"), t); } 1 }
        #[cfg(feature = "essai")]
        9598 => pad::simulate(arg(2)),
        #[cfg(feature = "essai")]
        9595 => essai::gift(arg(2) | arg(3) << 28, 1),         // 2 : talisman, 4 : objet ; les nombres de Lua n'ont que 24 bits
        #[cfg(feature = "essai")]
        9594 => essai::trip(arg(2) * 1000 + arg(3)),
        9510 => probe(arg(2), arg(3), arg(4)),
        9511 => plumb(arg(2), arg(3), arg(4)),
        9512 => stance().map_or(0, |(p, ..)| (p.0[1] * 100.0) as i32),
        9503 => spirit(),
        9504 => summon(arg(2)),
        9505 => life(-1),
        9506 => life(arg(2)),
        9507 => quiver(arg(2)),
        9542 => grip(),
        9508 => residue(arg(2) != 0),
        9509 => share(arg(2)),
        #[cfg(feature = "essai")]
        9599 => { if let Some(b) = body() { (b.add(0x70) as *mut [f32; 3]).write_unaligned([arg(2) as f32 / 100.0, arg(3) as f32 / 100.0, arg(4) as f32 / 100.0]); 1 } else { 0 } }
        9530 => hud::set(arg(2), arg(3)),
        9549 => ASKED.load(Relaxed) as i32,
        9515 => player().map_or(1, |p| { let g = *(p.add(0x580) as *const *mut u8); if g.is_null() { 1 } else { (g.add(0x68) as *const i32).read_unaligned() } }),
        9520 => ledge(),
        9521 => climb(),
        9522 => wall(),
        9523 => float(),
        9526 => brand(arg(2)),
        9527 => player().and_then(|p| vitality(p)).map_or(0, |h| { *h = arg(2).clamp(1, *h.add(1)); 1 }),
        9528 => bagcraft(arg(2)),
        9529 => 1,                                               // « c'est le joueur de cet ordinateur » (sinon 999, plus haut)
        9524 => if arg(2) == 0 { rise() } else { hoist() },
        9513 => stance().map_or(0, |(_, x, z)| x.atan2(z).to_degrees() as i32),
        _ => std::mem::transmute::<usize, Callback>(ENV.load(Relaxed))(state),
    }
}

/// Journal des pannes : adresse de la faute, registres et adresses de retour probables, relatives au jeu (+) ou a la DLL (dll+).
static DIR: Mutex<Option<PathBuf>> = Mutex::new(None);           // seulement si le journal est demande
static HOME: Mutex<Option<PathBuf>> = Mutex::new(None);
static FAULTS: AtomicI32 = AtomicI32::new(0);
static MODULE: AtomicUsize = AtomicUsize::new(0);
unsafe extern "system" fn fault(info: *const *const u8) -> i32 {
    let (record, context) = (*info, *info.add(1)); let kind = (record as *const u32).read_unaligned();
    if kind != 0xC000_0005 && kind != 0xC000_001D && kind != 0xC000_0094 || FAULTS.fetch_add(1, Relaxed) >= 6 { return 0 }
    let base = GetModuleHandleW(std::ptr::null()) as usize; let own = MODULE.load(Relaxed);
    let name = |a: usize| if a >= base && a < base + 0x600_0000 { Some(format!("+{:x}", a - base)) } else if a >= own && a < own + 0x40000 { Some(format!("dll+{:x}", a - own)) } else { None };
    let word = |p: *const u8, o: usize| (p.add(o) as *const usize).read_unaligned();
    let at = word(record, 16); let mut text = format!("panne {kind:x} a {} ; adresse {:x}\n  registres", name(at).unwrap_or(format!("{at:x}")), word(record, 40));
    for k in 0..16 { text += &format!(" {:x}", word(context, 0x78 + 8 * k)) }
    let stack = word(context, 0x98) as *const u8; text += "\n  pile";
    for k in 0..160 { if let Some(n) = name(word(stack, 8 * k)) { text += &format!(" {n}") } }
    text += "\n";
    if let Ok(d) = DIR.try_lock() { if let Some(d) = d.as_ref() {
        use std::io::Write;
        if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(d.join("nightfarer.log")) { let _ = f.write_all(text.as_bytes()); }
    } }
    0
}

/// Quand un coup arrive sur la victime d'un critique, le jeu n'accepte que les degats du critique lui-meme (coup de type 2) et jette le reste.
/// `p` : « victime d'un critique ? coup de type 2 ? ». On y demande a allies::lands s'il faut appliquer les autres coups comme d'habitude.
unsafe fn soften(p: *mut u8) -> bool {
    let mut room = std::ptr::null_mut();
    for k in 1..2000usize { room = VirtualAlloc((p as usize & !0xFFFF).wrapping_sub(k << 20) as *mut c_void, 0x1000, 0x3000, 0x04); if !room.is_null() { break } }
    if room.is_null() || (p as isize - room as isize).abs() > 0x7FF0_0000 { return false }
    let jump = |from: *mut u8, to: *mut u8| ((to as isize - from as isize - 5) as i32).to_le_bytes();
    let (own, usual, none) = (p.add(17), p.add(0x56), p.add(17 + *p.add(16) as usize)); let mut c: Vec<u8> = vec![];
    c.extend([0x80, 0xBB, 0xD9, 0, 0, 0, 2, 0x75, 0x05]);                                           // cmp byte [rbx+0xD9],2 ; jne +5
    c.push(0xE9); let at = room.add(c.len() - 1); c.extend(jump(at, own));
    c.extend([0x48, 0x8B, 0xCF, 0x48, 0x8B, 0xD3, 0x48, 0xB8]); c.extend((allies::lands as *const () as usize).to_le_bytes());          // mov rcx,rdi ; mov rdx,rbx ; mov rax,lands
    c.extend([0xFF, 0xD0, 0x84, 0xC0, 0x75, 0x05]);                                                 // call rax ; test al,al ; jne +5
    c.push(0xE9); let at = room.add(c.len() - 1); c.extend(jump(at, none));
    c.push(0xE9); let at = room.add(c.len() - 1); c.extend(jump(at, usual));
    std::ptr::copy_nonoverlapping(c.as_ptr(), room, c.len());
    let (p, mut old) = (p.add(8), 0); if VirtualProtect(room as *mut c_void, 0x1000, 0x20, &mut old) == 0 || VirtualProtect(p as *mut c_void, 8, 0x40, &mut old) == 0 { return false }
    let mut new = [0x90u8; 8]; new[0] = 0xE9; new[1..5].copy_from_slice(&jump(p, room));
    (p as *mut [u8; 8]).write_unaligned(new); VirtualProtect(p as *mut c_void, 8, old, &mut old); FlushInstructionCache(-1, p as *const c_void, 8); true
}

/// Le corps d'une victime de coup critique reste parmi ce que les armes touchent (allies::exposed). `p` : le choix de son groupe de collisions.
// Le jeu reecrit lui-meme des morceaux de cette page : elle doit retrouver sa protection d'origine, sinon il s'arrete.
unsafe fn expose(p: *mut u8) -> bool {
    let mut c: Vec<u8> = vec![0x48, 0x8B, 0xCE, 0x48, 0xB8]; c.extend((allies::exposed as *const () as usize).to_le_bytes());                 // mov rcx,rsi ; mov rax,exposed
    c.extend([0xFF, 0xD0, 0x84, 0xC0, 0x48, 0xB8]); c.extend((p as usize + 15).to_le_bytes()); c.extend([0x74, 0x02, 0xFF, 0xE0]);           // call rax ; test al,al ; mov rax,groupe habituel ; je +2 ; jmp rax
    c.extend([0x48, 0xB9]); c.extend((p as usize + 8).to_le_bytes()); c.extend([0xB8, 0x2E, 0, 0, 0, 0x40, 0x84, 0xFB, 0xFF, 0xE1]);          // mov rcx,suite ; mov eax,2Eh ; test bl,dil ; jmp rcx
    let mut old = 0; let done = divert(p.add(3), &c); if done { VirtualProtect(p.add(3) as *mut c_void, 5, 0x40, &mut old); *p.add(3) = 0xE9; FlushInstructionCache(-1, p.add(3) as *const c_void, 5); let was = old; VirtualProtect(p.add(3) as *mut c_void, 5, was, &mut old); } done
}

/// Le jeu n'applique un coup qu'a un seul endroit : `call` est cet appel (degats de la victime, attaquant, coup). On y passe d'abord par
/// allies::blow, qui ne fait que noter, puis la fonction du jeu continue avec tout ce qu'elle attendait.
unsafe fn witness(call: *mut u8) -> bool { through(call, allies::blow as *const () as usize) }
/// L'appel `call` passe d'abord par `first`, avec les memes arguments, puis continue comme prevu.
unsafe fn through(call: *mut u8, first: usize) -> bool {
    let own = target(call.add(1));
    let mut c: Vec<u8> = vec![0x51, 0x52, 0x41, 0x50, 0x41, 0x51, 0x48, 0x83, 0xEC, 0x28, 0x48, 0xB8];      // garde rcx, rdx, r8, r9 ; sub rsp,40 ; mov rax,blow
    c.extend(first.to_le_bytes());
    c.extend([0xFF, 0xD0, 0x48, 0x83, 0xC4, 0x28, 0x41, 0x59, 0x41, 0x58, 0x5A, 0x59, 0x48, 0xB8]);        // call rax ; add rsp,40 ; rend les quatre ; mov rax,own
    c.extend(own.to_le_bytes()); c.extend([0xFF, 0xE0]);                                                   // jmp rax
    divert(call, &c)
}
/// L'instruction `call` appelle desormais le code `c`, pose a portee.
unsafe fn divert(call: *mut u8, c: &[u8]) -> bool {
    let mut room = std::ptr::null_mut();
    for k in 1..2000usize { room = VirtualAlloc((call as usize & !0xFFFF).wrapping_sub(k << 20) as *mut c_void, 0x1000, 0x3000, 0x04); if !room.is_null() { break } }
    if room.is_null() || (call as isize - room as isize).abs() > 0x7FF0_0000 { return false }
    std::ptr::copy_nonoverlapping(c.as_ptr(), room as *mut u8, c.len());
    let mut old = 0; if VirtualProtect(room as *mut c_void, 0x1000, 0x20, &mut old) == 0 || VirtualProtect(call as *mut c_void, 5, 0x40, &mut old) == 0 { return false }
    (call.add(1) as *mut i32).write_unaligned((room as isize - call as isize - 5) as i32);
    VirtualProtect(call as *mut c_void, 5, old, &mut old); FlushInstructionCache(-1, call as *const c_void, 5); true
}

unsafe fn install(dir: PathBuf) {
    let base = GetModuleHandleW(std::ptr::null()); let code = code(base); let mut report = String::new();
    let mut seek = |name: &str, pattern: &str| {
        let r = find(&code, pattern);
        report += &format!("{name} : {}\n", r.map_or("introuvable".into(), |p| format!("{:x}", p as usize - base as usize))); r
    };
    // ou le jeu range les fonctions act et env du script
    let setup = seek("script", "48 8D 05 ?? ?? ?? ?? 48 89 05 ?? ?? ?? ?? 48 8D 05 ?? ?? ?? ?? 48 89 05 ?? ?? ?? ?? 48 8B C1 C3");
    let argument = seek("arguments", "48 83 78 10 00 74 6D BA 01 00 00 00 48 89 74 24 30 48 8B CB E8");
    if let Some(p) = seek("invocations", "49 83 BF E8 00 00 00 00 74 4C E8 ?? ?? ?? ?? 84 C0 75") { ALLOW.store(target(p.add(11)), Relaxed) }
    if let Some(p) = seek("rayons", "48 8B 0D ?? ?? ?? ?? 48 8B 89 98 00 00 00 4C 8D 4D ?? 4C 8D 45 ?? BA 5D 00 00 00 E8") {
        PHYSICS.store(target(p.add(3)), Relaxed); RAY.store(target(p.add(0x1C)), Relaxed);
    }
    if let Some(p) = seek("appel", "48 89 74 24 10 57 48 83 EC 20 8B FA 83 CE FF 8B D6 48 8B D9 E8") { CALL.store(p as usize - 5, Relaxed) } // Seamless Co-op remplace les 5 premiers octets
    if let Some(p) = seek("tables", "48 8B 0D ?? ?? ?? ?? 48 85 C9 0F 84 ?? ?? ?? ?? 45 33 C0 BA 8D 00 00 00 E8") { TABLES.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("vue des ennemis", "0F B6 05 ?? ?? ?? ?? 88 87 A1 00 00 00") { allies::HIDE.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("retrait d'effet", "48 83 EC 28 8B C2 48 8B 51 08 48 85 D2 74 ?? 90 39 42 08") { relics::REMOVE.store(p as usize, Relaxed) }
    if let Some(p) = seek("don d'effet", "48 8B C4 48 89 58 08 48 89 70 10 57 48 81 EC C0 00 00 00 0F 28 05 ?? ?? ?? ?? 48 8B F1 0F 28 0D ?? ?? ?? ?? 48 8D 48 88 0F 29 40 A8 41 0F B6 D8") { powers::GIVE.store(p as usize, Relaxed) }
    if let Some(p) = seek("textes", "48 8B 3D ?? ?? ?? ?? 44 0F B6 30 48 85 FF 75") { relics::WORDS.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("lecture des textes", "8B DA 44 8B CA 33 D2 48 8B F9 44 8D 42 6F E8 ?? ?? ?? ?? 48 85 C0 75 41 44 8B CB 44 8D 40 0A") { relics::SAY.store(target(p.add(15)), Relaxed) }
    if let Some(p) = seek("repos", "48 89 5C 24 08 57 48 83 EC 20 48 8B D9 E8 ?? ?? ?? ?? 48 8B 13 48 8B CB 0F B6 F8 FF 92 68 01 00 00 48 85 C0 74 11") { rest::REFILL.store(p as usize, Relaxed) }
    if let Some(p) = seek("etats de la partie", "48 8B 3D ?? ?? ?? ?? 48 85 FF ?? ?? 32 C0 E9") { rest::FLAGS.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("lecture d'un etat", "48 83 EC 28 8B 12 85 D2") { rest::RAISED.store(p as usize, Relaxed) }
    let critical = seek("critiques", "C0 E9 03 F6 C1 01 74 10 80 BB D9 00 00 00 02 75 5C C6 44 24 20 01 EB 43");
    let group = seek("collisions des victimes", "40 84 FB B8 2E 00 00 00 0F 44 D8 85 DB 79");
    let blows = seek("coups", "44 0F B6 8C 24 A8 00 00 00 4D 8B C6 49 8B D4 44 88 6C 24 20 48 8B CD E8 ?? ?? ?? ?? 44 0F B6 A4 24");
    let tongue = seek("voix", "48 83 EC 28 48 8B 01 FF 90 68 01 00 00 48 85 C0 74 0C 0F B6 80 C2 00 00 00 48 83 C4 28 C3");
    if let Some(p) = seek("donnees de la partie", "48 8B 05 ?? ?? ?? ?? 48 85 C0 74 05 48 8B 40 58 C3 C3") { creation::SHEET.store(target(p.add(3)), Relaxed) }
    let body = seek("type de corps", "4D 8B C5 48 8D 54 24 60 48 8D 4C 24 40 E8 ?? ?? ?? ?? 90 4D 8B C4 49 8B D6 48 8B C8 E8");
    let own = seek("aspect", "48 83 EC 40 8B 81 40 05 00 00 45 33 F6 41 8B DE 48 8B F9");
    // la fonction qui dit si un esprit peut etre appele : elle demande s'il y en a deja un, puis regarde l'etat du joueur
    if let Some(p) = seek("joueur", "E8 ?? ?? ?? ?? 84 C0 75 0B 83 7B 20 00 7D 05 40 32 FF EB 03 40 B7 01 48 8B 05 ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? 48 8B 80") {
        ACTIVE.store(target(p.add(1)), Relaxed); WORLD.store(target(p.add(26)), Relaxed); PLAYER.store((p.add(84) as *const u32).read_unaligned() as usize, Relaxed);
    }
    #[cfg(feature = "essai")]
    { report += &essai::install(&code); let ok = pad::intercept(base, |p| { let mut old = 0; VirtualProtect(p, 8, 4, &mut old); }); report += &format!("manette simulee : {ok}\n"); }
    if VALUES[5].load(Relaxed) != 0 { report += &hud::install(base, &code) }
    if let Some(p) = critical { report += &format!("critiques partages : {}\n", soften(p)) }
    if let Some(p) = group { report += &format!("victimes a portee : {}\n", expose(p)) }
    if let Some(p) = blows { report += &format!("coups suivis : {}\n", witness(p.add(23))) }
    if let Some(p) = tongue { VOICE.store(p as usize, Relaxed); report += &format!("tables de voix : {}\n", swap(base, p as usize, voice as *const () as usize)) }
    report += &creation::install(base, body.map(|p| p.add(13)));
    if let Some(p) = own { report += &format!("tables d'aspect : {}\n", dress(base, p as usize - 5)) }
    if let (Some(setup), Some(argument)) = (setup, argument) {
        ARGUMENT.store(target(argument.add(21)), Relaxed); let first = target(setup.add(3)); let second = target(setup.add(17));
        // les deux fonctions commencent pareil ; env est celle dont vient le motif « arguments »
        let near = |f: usize| (argument as usize).wrapping_sub(f) < 0x100;
        let (own, slot) = if near(first) { (first, target(setup.add(10))) } else { (second, target(setup.add(24))) };
        ENV.store(own, Relaxed); let slot = slot as *mut usize; CONTEXT.store(target((own as *mut u8).add(14)), Relaxed);
        // le jeu remplit cette case en demarrant : attendre, puis s'intercaler
        for _ in 0..6000 {
            if slot.read_volatile() == ENV.load(Relaxed) { slot.write_volatile(env as *const () as usize); report += "pret\n"; break }
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
    }
    if VALUES[7].load(Relaxed) != 0 { let _ = fs::write(dir.join("nightfarer.log"), report); }
}

#[no_mangle]
extern "system" fn DllMain(module: *mut c_void, reason: u32, _: *mut c_void) -> i32 {
    if reason == 1 {
        unsafe { DisableThreadLibraryCalls(module); }
        let dir = folder(module); options(&dir);
        #[cfg(feature = "essai")] VALUES[7].store(1, Relaxed);
        if let Ok(mut h) = HOME.lock() { *h = Some(dir.clone()) }
        if VALUES[7].load(Relaxed) != 0 {
            MODULE.store(module as usize, Relaxed); if let Ok(mut d) = DIR.lock() { *d = Some(dir.clone()) }
            unsafe { AddVectoredExceptionHandler(1, fault); }
        }
        std::thread::spawn(move || unsafe { install(dir) });
    }
    1
}
