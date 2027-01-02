//! Companion of Nightreign Port: answers the questions that the player's script (nightfarer.lua) cannot ask Elden Ring.
//!
//! Nothing is written to the game's folder, and no network function is touched. The DLL:
//!   - reads nightfarer.ini, next to it: the options, to be shared between players;
//!   - adds numbers to the script's `env` function (9500 and following);
//!   - casts rays against the scenery, for climbing;
//!   - summons the Revenant's spirits without a stake nor a limit, and keeps their ghostly look;
//!   - animates Nightreign's display (hud.rs);
//!   - reads the keys of the skill and the ultimate art (pad.rs);
//!   - keeps the relics of the grail, put on in the equipment screen (relics.rs, grail.rs), and counts what relics ask for;
//!   - watches what other players do: revive, ultimate art offered (allies.rs).
//! Addresses are found by pattern: if a game update moves one, only the option concerned turns off.
mod allies;
mod bosses;
mod creation;
mod figure;
mod grabs;
mod grail;
#[cfg(feature = "trial")]
mod trial;
mod hud;
mod pad;
mod phantom;
mod powers;
mod relics;
mod rescue;
mod rest;
mod risen;
mod spells;
mod welcome;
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
/// Options of nightfarer.ini, in the order of the numbers seen by the script: (name, default value).
const OPTIONS: [(&str, i32); 16] = [
    ("fall_damage", 0), ("climbing", 1), ("revive", 1), ("unlimited_spirits", 1),
    ("infinite_arrows", 1), ("gauges", 1), ("sprint", 1), ("log", 0),
    ("ultimate_invincibility", 1), ("grail_relic_slots", 3), ("relics", 1), ("armor_scaling", 1), ("quick_rest", 0),
    ("carried_spells", 1), ("nightreign_boss_scaling", 1), ("welcome_message", 1)];
static VALUES: [AtomicI32; 16] = [const { AtomicI32::new(0) }; 16];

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

/// Game code in memory: (start, size) of the executable sections.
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

/// Only place in the code that matches this pattern ("??": any byte), or nothing if there are none or several.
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

/// Address targeted by an instruction whose 4-byte offset is at `at` and ends the instruction.
unsafe fn target(at: *mut u8) -> usize { at.add(4).offset((at as *const i32).read_unaligned() as isize) as usize }

/// 1 if a spirit is there, or on its way in or out.
unsafe fn spirit() -> i32 {
    if ACTIVE.load(Relaxed) == 0 || player().is_none() { return 0 }
    let m = *((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30) as *const *mut u8); if m.is_null() { return 0 }
    let ask: unsafe extern "system" fn(*mut u8) -> bool = std::mem::transmute(ACTIVE.load(Relaxed));
    (ask(m) || (m.add(0x20) as *const i32).read_unaligned() >= 0) as i32
}

/// The Revenant's spirits (NpcParam) and their look (PhantomParam), see skilldata.py.
const FAMILY: [i32; 3] = [137090000, 143490000, 149610000];
const GHOST: i32 = 1000;
const AGAIN: i32 = 1001;                                      // the Restage phantoms
/// Look of a character. Seamless Co-op gives spirits their master's: we answer before it, for the family only.
unsafe extern "system" fn look(chr: *mut u8, b: usize, c: usize, d: usize) -> i32 {
    if FAMILY.contains(&(chr.add(0x60) as *const i32).read_unaligned()) || risen::is(chr) { return GHOST }
    if phantom::is(chr) { return AGAIN }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, usize, usize, usize) -> i32>(LOOK.load(Relaxed))(chr, b, c, d)
}
/// Replaces address `own` with `new` in the game's address tables; the function itself is not modified.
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
/// Voice of a hero: Nightreign's (71 to 80, see skilldata.py), from their outfit. The voice chosen at creation stays in the save.
/// Each computer answers for every player it sees.
static VOICE: AtomicUsize = AtomicUsize::new(0);
static ASKED: AtomicUsize = AtomicUsize::new(0);
unsafe extern "system" fn voice(chr: *mut u8) -> u8 {
    let own = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> u8>(VOICE.load(Relaxed))(chr); ASKED.fetch_add(1, Relaxed);
    let sheet = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> *mut u8>(*(*(chr as *const *const usize)).add(0x168 / 8))(chr);
    if sheet.is_null() { own } else { relics::outfit(sheet).map_or(own, |hero| 70 + hero as u8) }
}
unsafe fn dress(base: *mut u8, own: usize) -> usize { LOOK.store(own, Relaxed); swap(base, own, look as *const () as usize) }

/// The spirit the hero called, once its body is there.
unsafe fn ghost() -> Option<*mut u8> { family(true) }
/// Without a stake nearby, the game sends every spirit away: ten seconds later, it is gone. `m`: the game's spirit manager.
/// The Revenant's family follows her everywhere; ordinary ashes keep the game's rule.
static AWAY: AtomicUsize = AtomicUsize::new(0);
unsafe extern "system" fn stray(m: *mut u8) {
    if family(false).is_none() { std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8)>(AWAY.load(Relaxed))(m) }
}
/// The family member present; `whole`: only once its body is there.
unsafe fn family(whole: bool) -> Option<*mut u8> {
    if ACTIVE.load(Relaxed) == 0 || player().is_none() { return None }
    let ptr = |a: *mut u8| { let p = *(a as *const *mut u8); (!p.is_null()).then_some(p) };
    let m = ptr((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30))?; let head = ptr(m.add(0x78))?; let group = ptr(head.add(8))?; if group == head { return None }
    let list = ptr(group.add(0x30))?; let mut x = ptr(list)?;
    for _ in 0..16 {
        if x == list { break }
        if let Some(c) = ptr(x.add(0x10)) { if FAMILY.contains(&(c.add(0x60) as *const i32).read_unaligned()) { if whole { ptr(ptr(c.add(0x190))?)?; } return Some(c) } }
        x = ptr(x)?;
    }
    None
}
/// Health of the present spirit, in thousandths; `new` >= 0 changes it (it comes back with what it had). -1: no spirit.
unsafe fn life(new: i32) -> i32 {
    let Some(h) = ghost().and_then(|c| vitality(c)) else { return -1 }; let most = *h.add(1) as i64;
    if new >= 0 { *h = (most * new.clamp(1, 1000) as i64 / 1000).max(1) as i32 }
    ((*h as i64 * 1000 + most - 1) / most) as i32
}

/// Calls spirit `id`, or dismisses the one that is there: what an ash's effect does, but without a stake and as often as wanted.
/// Returns 2 if a spirit leaves, 1 if it arrives, 0 if the game refuses (no room, or spirits forbidden by Seamless Co-op).
/// Seamless allows a single call per rest and keeps count on its side: neither its count nor its functions are touched.
unsafe fn summon(id: i32) -> i32 {
    let at = CALL.load(Relaxed); if at == 0 || VALUES[3].load(Relaxed) == 0 || player().is_none() { return 0 }
    let m = *((*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) + 0x30) as *const *mut u8); if m.is_null() { return 0 }
    if spirit() != 0 { *m.add(0x28) = 1; return 2 }
    let allow = ALLOW.load(Relaxed); type Ask = unsafe extern "system" fn(*mut u8) -> bool;
    if allow != 0 && *(allow as *const u8) == 0xE9 && !std::mem::transmute::<usize, Ask>(allow)(m) { return 0 } // replaced by Seamless: its setting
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

// Loaded characters: array of the world, 0xCC0 after the player (start, end).
const CROWD: usize = 0xCC0;
unsafe fn crowd() -> Vec<*mut u8> {
    if player().is_none() { return vec![] }
    let world = *(WORLD.load(Relaxed) as *const *mut u8); let at = world.add(PLAYER.load(Relaxed) + CROWD) as *const usize; let (first, last) = (*at, *at.add(1));
    if first < 0x10000 || last < first || last - first > 0x8000 || (last - first) % 8 != 0 { return vec![] }
    (first..last).step_by(8).map(|a| *(a as *const *mut u8)).filter(|c| !c.is_null() && !(*(c.add(0x190) as *const *mut u8)).is_null()).collect()
}
/// Health: address of the remaining points (the maximum follows).
unsafe fn vitality(c: *mut u8) -> Option<*mut i32> {
    let data = **(c.add(0x190) as *const *const *mut u8); if data.is_null() { return None }
    let p = data.add(0x138) as *mut i32; (*p.add(1) > 0).then_some(p)
}
/// Strength of the controller's vibration in the game's settings, 0 to 10.
unsafe fn vibration() -> i32 {
    let (at, own) = (creation::SHEET.load(Relaxed), 10); if at == 0 { return own } let all = *(at as *const *const u8); if all.is_null() { return own }
    let set = *(all.add(0x58) as *const *const u8); if set.is_null() { own } else { *set.add(1) as i32 }
}
/// First effect carried by `c` whose number fits: its link in the list, and that number.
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

/// Recluse: element (1 magic, 2 fire, 3 lightning, 4 holy) whose trace the enemy in front of the hero carries; `take` erases it.
/// In Nightreign the element is that of the damage dealt last. Here an attack leaves one trace (1 to 4), the weapon held another (5 to 8), on every hit,
/// a cocktail's included: the most recent counts, and on the same hit, the attack's own. An enemy that just died can still be absorbed from, while it falls.
const TRACES: i32 = 9700480;
unsafe fn residue(take: bool) -> i32 {
    let (Some(me), Some((at, dx, dz))) = (player(), stance()) else { return 0 };
    let mut best: Option<(f32, *mut u8, i32)> = None;
    for c in crowd() {
        if c == me || !vitality(c).is_some_and(|h| *h > 0) && !allies::falling(c) { continue }
        let mark = |first: i32| worn(c, |id| (TRACES + first..TRACES + first + 4).contains(&id)).map(|(e, id)| (e, id - TRACES - first + 1, (e.add(0x44) as *const f32).read_unaligned()));
        let Some((_, id, _)) = (match (mark(1), mark(5)) { (Some(a), Some(w)) => Some(if w.2 > a.2 + 0.1 { w } else { a }), (a, w) => a.or(w) }) else { continue };
        let body = *((*(c.add(0x190) as *const *mut u8)).add(0x68) as *const *mut u8); if body.is_null() { continue }
        let p = (body.add(0x70) as *const [f32; 3]).read_unaligned(); let (x, y, z) = (p[0] - at.0[0], p[1] - at.0[1], p[2] - at.0[2]);
        let far = (x * x + y * y + z * z).sqrt(); let flat = (x * x + z * z).sqrt().max(0.01); let facing = (x * dx + z * dz) / flat;
        if far > 25.0 || (facing < 0.5 && far > 2.0) { continue }
        let rank = far * (2.0 - facing); if best.map_or(true, |b| rank < b.0) { best = Some((rank, c, id)) }
    }
    let Some((_, c, element)) = best else { return 0 };
    if take { for first in [1, 5] { if let Some((node, _)) = worn(c, |id| (TRACES + first..TRACES + first + 4).contains(&id)) {
        for o in [0x40, 0x44] { (node.add(o) as *mut f32).write_unaligned(0.001) }                   // remaining time: +0x44 decides, +0x40 copies it
    } } }
    element
}

/// Communion, with Nightreign's shares (PlayerCommonParam, 0x1B0, 0x1BC and 0x294): when a linked enemy is hurt, the others lose a fifth of that health and
/// half of that poise, and each linked hero recovers 30 % of it, whoever hit. Returns the total lost. `floor`: health the enemies are left with at
/// least (in co-op, only the host's game decides on a death). Two or three Communions at once share more there; here their links are one.
const LINKED: i32 = 708160;
const SHARE: f32 = 0.2; const HEAL: f32 = 0.3; const SHAKE: f32 = 0.5;
static BOUND: Mutex<Option<HashMap<usize, (i32, f32)>>> = Mutex::new(None);
unsafe fn share(floor: i32) -> i32 {
    let Ok(mut bound) = BOUND.lock() else { return 0 }; let before = bound.take().unwrap_or_default(); let mut now = HashMap::new();
    let mut linked = vec![];
    for c in crowd() { if worn(c, |id| id == LINKED).is_some() { if let Some(h) = vitality(c) {
        let p = stance_left(c); let left = p.map_or(0.0, |p| *p); let was = *before.get(&(c as usize)).unwrap_or(&(*h, left)); linked.push((c, h, (was.0 - *h).max(0), p, (was.1 - left).max(0.0)))
    } } }
    let total: i32 = linked.iter().map(|l| l.2).sum(); let shaken: f32 = linked.iter().map(|l| l.4).sum();
    for (c, h, own, p, shook) in linked {
        let hp = *h; if hp > floor && total > own { *h = (hp - ((total - own) as f32 * SHARE).round().max(1.0) as i32).max(floor) }
        if let Some(p) = p { if shaken > shook && *p > 0.0 { *p = (*p - (shaken - shook) * SHAKE).max(0.1) } }                 // the next hit breaks it
        now.insert(c as usize, (*h, p.map_or(0.0, |p| *p)));
    }
    if total > 0 { if let Some(me) = player() { if worn(me, |id| id == powers::BOND).is_some() { if let Some(h) = vitality(me) { if *h > 1 { *h = (*h + (total as f32 * HEAL).round() as i32).min(*h.add(1)) } } } } }
    *bound = Some(now); total
}

/// Poise an enemy has left; none for those that have no such thing.
unsafe fn stance_left(c: *mut u8) -> Option<*mut f32> {
    let m = *((*(c.add(0x190) as *const *mut u8)).add(0x40) as *const *mut u8); if m.is_null() { return None }
    let p = m.add(0x10) as *mut f32; let top = *p.add(1); (top > 0.0 && top < 10000.0).then_some(p)
}

/// Linked enemies, for the screen: (who, middle of the torso).
unsafe fn bonds() -> Vec<(usize, [f32; 3])> {
    crowd().into_iter().filter(|c| allies::foe(*c) && vitality(*c).is_some_and(|h| *h > 0) && worn(*c, |id| id == LINKED).is_some()).filter_map(|c| Some((c as usize, chest(c)?))).collect()
}

/// Marking: a mark records what its bearer loses, wherever the hits come from. At a tenth of its health it breaks: damage, and
/// poise damage (threshold and power are written nowhere in Nightreign's data). A renewed mark keeps its count.
/// Returns the number of broken marks.
const MARK: i32 = 9700385;
/// Relic "Cracked Sealing Wax": a mark lasts 22 s instead of 17, as in Nightreign.
const WAX: i32 = 9700608;
const LASTING: f32 = 22.0;
static WOUNDS: Mutex<Option<HashMap<usize, (i32, i32)>>> = Mutex::new(None);
/// Middle of the torso, where Nightreign hangs the mark: two thirds of the height.
unsafe fn chest(c: *mut u8) -> Option<[f32; 3]> {
    let body = *((*(c.add(0x190) as *const *mut u8)).add(0x68) as *const *mut u8); if body.is_null() { return None }
    let p = (body.add(0x70) as *const [f32; 3]).read_unaligned(); let tall = (body.add(0x2E0) as *const f32).read_unaligned();
    Some([p[0], p[1] + if (0.1..60.0).contains(&tall) { tall * 0.65 } else { 1.2 }, p[2]])
}
/// Visible marks: bearer, position, share (0 to 1) of the damage that will break it, seconds left.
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

/// A left weapon held with both hands puts the right one away, and with it the skill objects attached to it:
/// go back to one weapon per hand. Grip: 1 one per hand, 2 the left one with both hands, 3 the right one.
unsafe fn grip() -> i32 {
    let Some(p) = player() else { return 0 }; let data = *(p.add(0x580) as *const *mut u8); if data.is_null() { return 0 }
    let style = data.add(0x324) as *mut i32; if *style != 2 { return 0 }
    *style = 1; 1
}

/// Endless arrows: remembers the amount of each kind of arrow or bolt in the inventory, and restores it after a shot.
/// `state`: 0 nothing, 1 remember, 2 a shot is under way. Item record: 0x18 bytes (mark, number, amount...).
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
        // the last arrow shot would make the item disappear: keep two of them
        if state == 2 { let keep = if (1..=4).contains(&(before - *count)) { before } else { *count }.max(2); if keep != *count { *count = keep } }
        known.insert(mark, *count);
    }
    n
}

/// Scholar's Bagcraft: an item used often enough goes to level 2, then 3. Rows LEVELS + 10 x item + level of the item
/// table (tools/skilldata.py, bagcraft) tell what to cast (+4) and after how many uses (+8); it is written in the item's row, in this
/// player's memory only. `state`: 0 another hero (everything goes back to normal), 1 nothing, 2 an item was just used.
const LEVELS: i32 = 90_000_000;
static TABLES: AtomicUsize = AtomicUsize::new(0);
/// `room`: how many can be carried, by the other heroes and by the Scholar (+58).
struct Craft { row: usize, steps: [(i32, i32); 3], room: [i16; 2], uses: i32, held: Option<i32> }
static CRAFT: Mutex<Option<(usize, HashMap<i32, Craft>)>> = Mutex::new(None);
/// Item table (the fourth). Seamless Co-op adds its own during play: it can move.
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
        let most = |i: i32| rows.get(&i).map(|r| ((r + 58) as *const i16).read_unaligned());
        Some((own, Craft { row: *rows.get(&own)?, steps: [step(0)?, step(1)?, step(2)?], room: [most(id + 1)?, most(*id)?], uses: 0, held: None }))
    }).collect()
}
unsafe fn bagcraft(state: i32) -> i32 {
    let Ok(mut craft) = CRAFT.lock() else { return 0 };
    if state == 0 && craft.is_none() { return 0 }
    let Some(t) = stock() else { return 0 };
    if craft.as_ref().map_or(true, |c| c.0 != t as usize) {                       // first time, or table moved: find the rows again
        let old = craft.take(); let mut new = goods(t);
        if let Some((_, old)) = old { for (id, c) in old { if let Some(n) = new.get_mut(&id) { n.uses = c.uses; n.held = c.held } } }
        *craft = Some((t as usize, new));
    }
    if state == 0 { if let Some((_, all)) = craft.take() { for c in all.values() { ((c.row + 4) as *mut i32).write_unaligned(c.steps[0].0); ((c.row + 58) as *mut i16).write_unaligned(c.room[0]) } } return 0 }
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
        let most = (c.row + 58) as *mut i16; if most.read_unaligned() != c.room[1] { most.write_unaligned(c.room[1]) }
    }
    best
}

/// The player's physics module: rotation at +0x50, position at +0x70.
unsafe fn body() -> Option<*mut u8> { physics(player()?) }
unsafe fn physics(c: *mut u8) -> Option<*mut u8> {
    let modules = *(c.add(0x190) as *const *mut u8); if modules.is_null() { return None }
    let b = *(modules.add(0x68) as *const *mut u8); (!b.is_null()).then_some(b)
}

/// The script also runs for other players and phantoms: only answer for this computer's.
unsafe fn mine(state: *mut c_void) -> bool {
    let Some(p) = player() else { return false };
    let at = CONTEXT.load(Relaxed); if at == 0 { return false }
    let c = std::mem::transmute::<usize, unsafe extern "system" fn(*mut c_void) -> *const *const *mut u8>(at)(state);
    !c.is_null() && !(*c).is_null() && *(*c).add(5) == p
}

/// Character of this script: this computer's player, another player, a phantom.
unsafe fn owner(state: *mut c_void) -> Option<*mut u8> {
    let at = CONTEXT.load(Relaxed); if at == 0 { return None }
    let c = std::mem::transmute::<usize, unsafe extern "system" fn(*mut c_void) -> *const *const *mut u8>(at)(state);
    if c.is_null() || (*c).is_null() { return None }
    let me = *(*c).add(5); (!me.is_null() && physics(me).is_some()).then_some(me)
}

/// Position of the feet and direction of the gaze (horizontal unit vector).
unsafe fn stance() -> Option<(V4, f32, f32)> {
    let b = body()?; let (x, z) = facing(b); Some((V4((b.add(0x70) as *const [f32; 4]).read_unaligned()), x, z))
}
/// Direction of the gaze (x, z): a character looks towards -z of its own frame (measured while walking).
unsafe fn facing(b: *mut u8) -> (f32, f32) {
    let [x, y, z, w] = (b.add(0x50) as *const [f32; 4]).read_unaligned(); (-2.0 * (x * z + w * y), 2.0 * (x * x + y * y) - 1.0)
}

unsafe fn hit(from: [f32; 3], way: [f32; 3]) -> bool {
    let holder = *(PHYSICS.load(Relaxed) as *const *mut u8); if holder.is_null() { return false }
    let world = *(holder.add(0x98) as *const *mut c_void); if world.is_null() { return false }
    let (a, b) = (V4([from[0], from[1], from[2], 1.0]), V4([way[0], way[1], way[2], 0.0]));
    std::mem::transmute::<usize, Ray>(RAY.load(Relaxed))(world, 0x5D, &a, &b)
}

/// Horizontal ray towards `angle` degrees (0: ahead), `height` cm above the feet, over `reach` cm. Returns 1 if it hits.
unsafe fn probe(angle: i32, height: i32, reach: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((at, sx, sz)) = stance() else { return 0 };
    let (s, c) = (angle as f32).to_radians().sin_cos(); let (dx, dz) = (sx * c + sz * s, sz * c - sx * s);
    let far = reach as f32 / 100.0;
    hit([at.0[0], at.0[1] + height as f32 / 100.0, at.0[2]], [dx * far, 0.0, dz * far]) as i32
}

/// Vertical ray: starts `ahead` cm in front and `height` cm above the feet, over `reach` cm (negative: downwards).
unsafe fn plumb(ahead: i32, height: i32, reach: i32) -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((at, dx, dz)) = stance() else { return 0 };
    let d = ahead as f32 / 100.0;
    hit([at.0[0] + dx * d, at.0[1] + height as f32 / 100.0, at.0[2] + dz * d], [0.0, reach as f32 / 100.0, 0.0]) as i32
}

// Climbing, in the proportions of Nightreign's animations: (minimum ledge height, distance from feet to hands, longest time to reach it);
// then when, in the animation that pulls them up, the body is at the top (tools/skills.py, pull)
const CLIMBS: [(f32, f32, f32); 3] = [(0.35, 0.0, 0.60), (0.90, 1.16, 0.30), (1.45, 1.44, 0.35)];
const PULL: f32 = 0.27;
// On the way to the ledge: meters per second, and the shortest time, that of the pose being blended in (tools/skills.py). Already level with it, the hero does
// not hang there waiting
const HAUL: (f32, f32) = (2.7, 0.25);
const REACH: f32 = 2.4;
#[derive(Clone, Copy)]
struct Climb { since: Option<Instant>, done: bool, kind: usize, base: [f32; 3], from: [f32; 3], hang: [f32; 3], top: [f32; 3] }
static CLIMB: Mutex<Climb> = Mutex::new(Climb { since: None, done: false, kind: 0, base: [0.0; 3], from: [0.0; 3], hang: [0.0; 3], top: [0.0; 3] });

/// Length, between `low` and `high`, from which a ray hits; nothing if it never does.
unsafe fn reach(from: [f32; 3], way: [f32; 3], mut low: f32, mut high: f32) -> Option<f32> {
    let ray = |d: f32| hit(from, [way[0] * d, way[1] * d, way[2] * d]);
    if ray(low) || !ray(high) { return None }
    for _ in 0..8 { let m = (low + high) / 2.0; if ray(m) { high = m } else { low = m } }
    Some(high)
}

/// Ledge within reach in front of the hero: 3 high, 2 middle, 1 low, 0 none. Remembers it for the climb.
unsafe fn ledge() -> i32 {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return 0 }
    let Some((V4([x, y, z, _]), dx, dz)) = stance() else { return 0 };
    let front = [dx, 0.0, dz];
    // the wall: first contact among four heights. As in Nightreign, the top of the ledge is sought from 0.5 to 1.3 m ahead
    let Some(near) = [0.3, 0.75, 1.2, 1.65].iter().filter_map(|h| reach([x, y + h, z], front, 0.05, 1.05)).reduce(f32::min) else { return 0 };
    let roof = reach([x, y + 1.0, z], [0.0, 1.0, 0.0], 0.02, REACH - 0.9).map_or(REACH, |d| 0.9 + d);
    // seen from above, from several heights: a wall or a ceiling may go on over a ledge one can stand on
    let over = near + 0.25;
    let Some((tall, down)) = [REACH, 2.0, 1.4].into_iter().filter(|t| *t <= roof && !hit([x, y + t, z], [dx * over, 0.0, dz * over]))
        .find_map(|t| Some((t, reach([x + dx * over, y + t, z + dz * over], [0.0, -1.0, 0.0], 0.02, t - 0.3)?))) else { return 0 };
    let above = [x + dx * over, y + tall, z + dz * over]; let h = tall - down;
    if hit([above[0], y + h + 0.1, above[2]], [0.0, 1.5, 0.0]) { return 0 }                // no room to stand there
    let edge = reach([x, y + h - 0.12, z], front, 0.02, over + 0.3).unwrap_or(near);
    let Some(kind) = (0..3).rev().find(|k| h >= CLIMBS[*k].0) else { return 0 };
    let back = edge - 0.45;
    // a real ledge: level behind its edge and on one side at least, with room to stand on it, and nothing between it and the hero
    let level = |side: f32, on: f32| reach([x + dx * on - dz * side, y + tall, z + dz * on + dx * side], [0.0, -1.0, 0.0], 0.02, tall - 0.1).is_some_and(|d| (tall - d - h).abs() < 0.3);
    if !level(0.0, edge + 0.5) || !(level(-0.28, over) || level(0.28, over)) { return 0 }
    if !allies::roomy([x + dx * (edge + 0.5), y + h, z + dz * (edge + 0.5)]) { return 0 }
    if hit([x + dx * back.max(0.0), y + 0.5, z + dz * back.max(0.0)], [0.0, h + 1.2, 0.0]) { return 0 }
    if [0.45, 1.3].iter().any(|t| hit([x + dx * back, y + h + t, z + dz * back], [dx * 1.2, 0.0, dz * 1.2])) { return 0 }
    let top = if kind == 0 { edge + 0.35 } else { edge + 0.05 };
    if let Ok(mut c) = CLIMB.lock() {
        *c = Climb { since: None, done: false, kind, base: allies::drift(), from: [x, y, z], hang: [x + dx * back, y + h - CLIMBS[kind].1, z + dz * back], top: [x + dx * top, y + h + 0.02, z + dz * top] };
    }
    kind as i32 + 1
}

/// Brings the hero to the ledge found by ledge(), called on every frame of the climb. Returns 1 once their hands are on it, 0 on the way.
/// Then the body goes up with the animation that pulls them up, along the curve taken out of that animation (tools/skills.py, pull), and is let go
/// before the animation takes its own step onto the ledge.
unsafe fn climb() -> i32 {
    let (Ok(mut c), Some(b)) = (CLIMB.lock(), body()) else { return 1 };
    if c.since.is_none() { allies::risk() }
    let now = allies::drift(); let here = |p| allies::moved(p, c.base, now); let (from, hang, top) = (here(c.from), here(c.hang), here(c.top)); *c = Climb { base: now, from, hang, top, ..*c };
    let since = c.since.get_or_insert_with(Instant::now).elapsed().as_secs_f32(); let far = (0..3).map(|k| (c.hang[k] - c.from[k]).powi(2)).sum::<f32>().sqrt();
    let reach = if c.kind == 0 { CLIMBS[0].2 } else { (far / HAUL.0).clamp(HAUL.1, CLIMBS[c.kind].2) }; let t = since / reach;
    let mix = |a: [f32; 3], b: [f32; 3], up: f32, on: f32| { let m = |k: usize, t: f32| a[k] + (b[k] - a[k]) * t.clamp(0.0, 1.0); [m(0, on), m(1, up), m(2, on)] };
    let ease = |t: f32| { let t = t.clamp(0.0, 1.0); t * t * (3.0 - 2.0 * t) };
    if c.kind == 0 {
        // the move is a landing: Nightreign bends the legs onto the stone while the body rises, which Elden Ring cannot do. The feet are there at once instead
        let rise = 0.08 + 0.08 * (c.top[1] - c.from[1]).clamp(0.0, 1.0);
        if since < 0.9 { (b.add(0x70) as *mut [f32; 3]).write_unaligned(mix(c.from, c.top, ease(since / rise), ease((since - rise * 0.4) / 0.16))) }
        return (t >= 1.0) as i32;
    }
    let pulled = player().and_then(|p| allies::moves(p).into_iter().take(2).find(|m| m.1 == 0 && matches!(m.0, 202471 | 202481))).map(|m| m.3);
    let at = match pulled {
        _ if t < 1.0 => { let t = ease(t); mix(c.from, c.hang, t, t) }
        None if t < 2.0 => c.hang,                             // about to pull themselves up
        Some(s) if s < PULL => mix(c.hang, c.top, ease(s / 0.23), ease((s - 0.07) / 0.2)),
        _ => { if !c.done { c.done = true; (b.add(0x70) as *mut [f32; 3]).write_unaligned(c.top) } return 1 }
    };
    (b.add(0x70) as *mut [f32; 3]).write_unaligned(at);
    (t >= 1.0) as i32
}

// The Raider's stela. In Nightreign it rises carrying those who stand there; Elden Ring does not animate a projectile's object and
// makes it appear at once: the Raider rises just before, and it appears under their feet. Seconds since the start of the move, meters.
const STELE: (f32, f32, f32) = (2.95, 0.22, 5.0);
#[derive(Clone, Copy)]
struct Rise { start: Instant, seen: Instant, base: [f32; 3], from: [f32; 3], settled: i32 }
static RISE: Mutex<Option<Rise>> = Mutex::new(None);

/// Top of the stela, if point `at` is caught inside: stone within `far` meters in four directions, and a top. The stone is 5.4 m wide: from its
/// middle 3.4 m are enough, from its edge the opposite side is much farther.
unsafe fn summit([x, y, z]: [f32; 3], far: f32) -> Option<f32> {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return None }
    let d = reach([x, y + 6.8, z], [0.0, -1.0, 0.0], 0.05, 4.8)?; let top = y + 6.8 - d;
    [1.0, 3.0].iter().all(|h| [(1.0, 0.0), (-1.0, 0.0), (0.0, 1.0), (0.0, -1.0)].iter().all(|(a, b)| hit([x, y + h, z], [a * far, 0.0, b * far]))).then_some(top)
}

/// The stela being raised near here, by anyone: last seen, coordinates, foot of the stone, and whether it breaks for want of room.
struct Stone { seen: Instant, base: [f32; 3], foot: [f32; 3], broken: bool }
static STONE: Mutex<Option<Stone>> = Mutex::new(None);
/// No room for the stone at `foot`: a ceiling over it, or walls on two opposite sides. A single wall, or a slope, does not matter.
unsafe fn cramped([x, y, z]: [f32; 3]) -> bool {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return false }
    let tall = STELE.2; let ways: [(f32, f32); 8] = std::array::from_fn(|k| (k as f32 * 45.0).to_radians().sin_cos());
    let wall = |k: usize| [1.6, 3.2].iter().all(|h| hit([x, y + h, z], [ways[k].0 * 3.2, 0.0, ways[k].1 * 3.2]));
    let roof = |k: usize| { let (a, b) = (ways[k].0 * 2.0, ways[k].1 * 2.0); !hit([x, y + 1.6, z], [a, 0.0, b]) && hit([x + a, y + 1.6, z + b], [0.0, tall + 0.2, 0.0]) };
    hit([x, y + 1.0, z], [0.0, tall + 0.8, 0.0]) || (0..4).any(|k| wall(k) && wall(k + 4)) || (0..8).filter(|k| roof(*k)).count() > 1
}
/// At every frame. In a cramped place the stela breaks as it comes out: its blow and its blessing remain, but no stone is left to push anyone through
/// the scenery. Each computer creates its own stone: each one looks at the same place, and decides the same.
unsafe fn settle() {
    let Ok(mut s) = STONE.lock() else { return }; let now = allies::drift();
    if let Some(s) = s.as_mut() { s.foot = allies::moved(s.foot, s.base, now); s.base = now }
    let raised = player().into_iter().chain(allies::session()).find_map(|c| allies::moves(c).into_iter().take(3).find(|m| (m.0, m.1) == (640000, 294) && m.3 > 2.2 && m.3 < BIRTH + 0.6).map(|m| (c, m.3)));
    let Some((c, clock)) = raised else { if s.as_ref().is_some_and(|s| s.seen.elapsed().as_secs_f32() > 2.0) { bosses::stone(true); *s = None } return };
    if clock < 3.1 || s.is_none() { let Some(foot) = allies::place(c) else { return }; let broken = cramped(foot); bosses::stone(!broken); *s = Some(Stone { seen: Instant::now(), base: now, foot, broken }) }
    else if let Some(s) = s.as_mut() { s.seen = Instant::now() }
}
/// Did the stela being raised break?
fn broken() -> bool { STONE.lock().is_ok_and(|s| s.as_ref().is_some_and(|s| s.broken)) }

/// At every frame of the move: lifts the Raider at the right time. Returns 1 during the movement.
unsafe fn rise() -> i32 {
    let (Ok(mut r), Some(b), Some((V4([x, y, z, _]), ..))) = (RISE.lock(), body(), stance()) else { return 0 };
    let now = Instant::now(); if r.map_or(true, |r| r.seen.elapsed().as_secs_f32() > 0.3) { *r = Some(Rise { start: now, seen: now, base: allies::drift(), from: [x, y, z], settled: 0 }) }
    let r = r.as_mut().unwrap(); r.seen = now; let shift = allies::drift(); r.from = allies::moved(r.from, r.base, shift); r.base = shift; let (birth, run, tall) = STELE; let t = r.start.elapsed().as_secs_f32();
    let place = |at: [f32; 3]| (b.add(0x70) as *mut [f32; 3]).write_unaligned(at);
    if t < birth - run { r.from = [x, y, z]; return 0 }
    if t > birth + 0.5 || r.settled > 2 || broken() { return 0 }
    allies::risk();
    let [fx, fy, fz] = r.from; let s = ((t - birth + run) / run).clamp(0.0, 1.0);
    match if t > birth - 0.1 { summit(r.from, 3.4) } else { None } {
        Some(top) => { place([fx, top + 0.02, fz]); r.settled += 1 }
        None => place([fx, fy + tall * s * (2.0 - s), fz]),
    }
    1
}

/// An ally raises a stela next to this computer's hero: they go up with it. Elden Ring does not say whom the stela touched on the other computers;
/// the ally's move does, and it creates the stone here too, at the same instant. (start, time into the move, coordinates, hero, middle, frames on top)
type Ride = (Instant, f32, [f32; 3], [f32; 3], [f32; 3], i32);
static RIDE: Mutex<Option<Ride>> = Mutex::new(None);
static RIDING: Mutex<Option<Instant>> = Mutex::new(None);
const BIRTH: f32 = 3.52;                                         // when the stone is there: the move creates it at 3.13, the game takes a while
const EDGE: f32 = 2.9;                                           // from its middle to its farthest corner
unsafe fn ride() {
    let (Ok(mut r), Some(b), Some((V4([x, y, z, _]), ..))) = (RIDE.lock(), body(), stance()) else { return }; let (_, run, tall) = STELE; let at = [x, y, z];
    let raised = allies::session().into_iter().find_map(|c| allies::moves(c).into_iter().take(3).find(|m| (m.0, m.1) == (640000, 294) && m.3 > BIRTH - run - 0.15 && m.3 < BIRTH + 0.6).map(|m| (c, m.3)));
    let Some((c, t)) = raised else { *r = None; return }; let Some(middle) = allies::place(c) else { return };
    let now = allies::drift(); let (start, t, base, from, middle, on) = r.get_or_insert((Instant::now(), t, now, at, middle, 0));
    *from = allies::moved(*from, *base, now); *middle = allies::moved(*middle, *base, now); *base = now;
    let clock = *t + start.elapsed().as_secs_f32(); let (dx, dz) = (from[0] - middle[0], from[2] - middle[2]); let flat = dx.hypot(dz);
    if flat > EDGE || (from[1] - middle[1]).abs() > 1.8 || clock > BIRTH + 0.6 || *on > 2 || broken() { return }
    if clock < BIRTH - run { *from = at; return }
    allies::risk(); if let Ok(mut r) = RIDING.lock() { *r = Some(Instant::now()) }
    let s = ((clock - BIRTH + run) / run).clamp(0.0, 1.0); let place = |to: [f32; 3]| (b.add(0x70) as *mut [f32; 3]).write_unaligned(to);
    let keep = (1.3 / flat.max(0.01)).min(1.0) - 1.0; let to = [from[0] + dx * keep * s, from[1], from[2] + dz * keep * s];           // towards the middle, where the top is flat
    match if clock > BIRTH - 0.05 { summit(to, 5.6) } else { None } {
        Some(top) => { place([to[0], top + 0.02, to[2]]); *on += 1 }
        None if clock < BIRTH + 0.3 => place([to[0], from[1] + tall * s * (2.0 - s), to[2]]),
        None => {}
    }
}
/// The friendly characters and the spirits standing there go up too, whoever raises the stela. Each one: address, where they stood, frames on top, since when.
type Lift = (usize, [f32; 3], i32, Instant);
static CARRIED: Mutex<([f32; 3], Vec<Lift>)> = Mutex::new(([0.0; 3], vec![]));
const STANDS: f32 = 21.0;                                        // seconds until the stela is gone
unsafe fn carry() {
    if RAY.load(Relaxed) == 0 || PHYSICS.load(Relaxed) == 0 { return }
    let Ok(mut all) = CARRIED.lock() else { return }; let (_, run, tall) = STELE;
    let now = allies::drift(); let base = std::mem::replace(&mut all.0, now); for l in all.1.iter_mut() { l.1 = allies::moved(l.1, base, now) }
    let raised = player().into_iter().chain(allies::session()).find_map(|c| allies::moves(c).into_iter().take(3).find(|m| (m.0, m.1) == (640000, 294) && m.3 > BIRTH - run && m.3 < BIRTH + 0.6).map(|m| (c, m.3)));
    if raised.is_none() && all.1.is_empty() { return } let raised = raised.filter(|_| !broken());
    let there = crowd(); let heroes = allies::session();
    if let Some((middle, clock)) = raised.and_then(|(c, t)| Some((allies::place(c)?, t))) {
        if clock < BIRTH - 0.05 { for c in &there {
            if Some(*c) == player() || heroes.contains(c) || allies::foe(*c) || all.1.iter().any(|l| l.0 == *c as usize) || vitality(*c).map_or(true, |h| *h <= 0) { continue }
            if (c.add(0x60) as *const i32).read_unaligned() / 10_000 == 8000 { continue }                                    // Torrent
            if let Some(p) = allies::place(*c) { if (p[0] - middle[0]).hypot(p[2] - middle[2]) < EDGE && (p[1] - middle[1]).abs() < 1.8 { all.1.push((*c as usize, p, 0, Instant::now())) } }
        } }
        let s = ((clock - BIRTH + run) / run).clamp(0.0, 1.0);
        for (c, from, on, _) in all.1.iter_mut().filter(|l| l.2 < 3 && there.contains(&(l.0 as *mut u8))) {
            let Some(b) = physics(*c as *mut u8) else { continue }; let place = |y: f32| (b.add(0x70) as *mut [f32; 3]).write_unaligned([from[0], y, from[2]]);
            match if clock > BIRTH - 0.05 { summit(*from, 5.6) } else { None } {
                Some(top) => { place(top + 0.02); *on += 1 }
                None if clock < BIRTH + 0.2 => place(from[1] + tall * s * (2.0 - s)),
                None => {}
            }
        }
    }
    // some characters never fall by themselves: once the stela is gone they are put back where they stood
    all.1.retain(|(c, from, _, since)| {
        if since.elapsed().as_secs_f32() < STANDS + 1.5 { return true } let c = *c as *mut u8;
        if there.contains(&c) { if let (Some(b), Some(p)) = (physics(c), allies::place(c)) { if (p[0] - from[0]).hypot(p[2] - from[2]) < 4.0 && p[1] - from[1] > 1.5 && !hit([p[0], p[1] + 0.3, p[2]], [0.0, -1.3, 0.0]) {
            (b.add(0x70) as *mut [f32; 3]).write_unaligned(*from)
        } } }
        false
    });
}
/// Going up with an ally's stela right now?
fn riding() -> i32 { RIDING.lock().ok().and_then(|r| *r).is_some_and(|t| t.elapsed().as_secs_f32() < 0.15) as i32 }

/// Ally caught in the stela when it appears: put on its top. Its blessing reaches much farther than the stone: only who stands where it rose is
/// concerned, and only its own top counts, or the floor above would pass for it in a small room.
unsafe fn hoist() -> i32 {
    let (Some(b), Some((V4([x, y, z, _]), ..))) = (body(), stance()) else { return 0 };
    let Some(foot) = STONE.lock().ok().and_then(|s| s.as_ref().filter(|s| !s.broken && s.seen.elapsed().as_secs_f32() < 2.0).map(|s| s.foot)) else { return 0 };
    if (x - foot[0]).hypot(z - foot[2]) > EDGE + 0.5 { return 0 }
    let Some(top) = summit([x, y, z], 5.6).filter(|t| (t - foot[1] - STELE.2).abs() < 1.5) else { return 0 }; (b.add(0x70) as *mut [f32; 3]).write_unaligned([x, top + 0.02, z]); 1
}

/// Harmless falls. Elden Ring kills in mid-air whoever falls for about a second with no ground nearby (timer of the fall module).
/// It restarts from zero as long as there is ground below. Distant ground may not be loaded yet: with no visible ground, the pit is only
/// declared bottomless after ABYSSAL seconds; the script then lets the hero die. Returns 2 in that case, 1 while harmless. The game's chasms have their own death zones, which remain.
/// On landing, it also kills beyond twenty meters, whatever effect is carried. It measures from the height where the foot left the ground
/// (physics module, +0x154): that point follows the fall, DROP meters away at most.
const DROP: f32 = 17.0;
const ABYSSAL: f32 = 2.5;
static ABYSS: Mutex<Option<(Instant, Instant)>> = Mutex::new(None);              // start and last frame without visible ground
/// Some deadly pits do have a floor: whoever survived the fall would be trapped down there. In the maps, the surface that freezes the camera goes
/// with the one that kills: whoever goes through it is doomed, ground below or not. Last frame in the air; forgotten once caught by a ledge or a wall.
static DOOM: Mutex<Option<Instant>> = Mutex::new(None);
const CAUGHT: f32 = 0.3;
/// The doomed hero held on after all: the camera, which only death would have given back, follows them again.
unsafe fn doomed(p: *mut u8, falling: bool) -> bool {
    let Ok(mut doom) = DOOM.lock() else { return false }; let Some(last) = *doom else { return false };
    if falling { *doom = Some(Instant::now()); return true }
    if last.elapsed().as_secs_f32() < CAUGHT { return true }
    *doom = None; if vitality(p).is_some_and(|v| *v > 0) { let flags = p.add(0x1C8); *flags &= 0xFB } false
}
unsafe fn float() -> i32 {
    let (Ok(mut abyss), Some(p), Some((V4([x, y, z, _]), ..))) = (ABYSS.lock(), player(), stance()) else { return 0 };
    let deep = abyss.is_some_and(|a| a.1.elapsed().as_secs_f32() < 0.5 && a.0.elapsed().as_secs_f32() > ABYSSAL);
    if let (Some(b), false) = (body(), deep || DOOM.lock().is_ok_and(|d| d.is_some())) { let from = b.add(0x154) as *mut f32; if *from - y > DROP && *from - y < 2000.0 { *from = y + DROP } }
    let fall = *((*(p.add(0x190) as *const *mut u8)).add(0x70) as *const *mut u8); if fall.is_null() { return 0 }
    let timer = fall.add(0x18) as *mut f32; if doomed(p, *timer > 0.0) { return 2 } if *timer <= 0.0 { return 0 }
    if hit([x, y + 0.5, z], [0.0, -300.0, 0.0]) { *abyss = None; *timer = 0.0; *fall.add(0x1D) = 0; return 1 }
    let now = Instant::now(); let start = abyss.filter(|a| a.1.elapsed().as_secs_f32() < 0.5).map_or(now, |a| a.0); *abyss = Some((start, now));
    if start.elapsed().as_secs_f32() < ABYSSAL { *timer = 0.0; 1 } else { 2 }
}

/// Crossing certain surfaces of the scenery freezes the camera for good: in Elden Ring, whoever goes through them dies, and only that gives the camera back.
/// Only a deadly pit has such a surface: the hero is doomed (float), and the camera stays above as in Elden Ring.
#[cfg(feature = "trial")]
static SPARED: std::sync::atomic::AtomicI32 = std::sync::atomic::AtomicI32::new(0);        // tests: times the game wanted to freeze it
static HARMLESS: Mutex<Option<Instant>> = Mutex::new(None);
unsafe extern "system" fn freeze(c: *mut u8, on: bool) {
    let harmless = HARMLESS.lock().is_ok_and(|h| h.is_some_and(|t| t.elapsed().as_secs_f32() < 0.5));
    #[cfg(feature = "trial")]
    if on && player() == Some(c) { SPARED.fetch_add(1, Relaxed); }
    if on && harmless && player() == Some(c) { if let Ok(mut d) = DOOM.lock() { *d = Some(Instant::now()) } }
    let flags = c.add(0x1C8); *flags = *flags & 0xFB | (on as u8) << 2;
}

/// Direction of the wall hit, or of the enemy's body, in degrees from the gaze (0 ahead, 90 to the right), or 999.
unsafe fn wall() -> i32 {
    let near: Vec<i32> = (-7..=8).map(|k| k * 45 / 2).filter(|a| probe(*a, 60, 75) == 1 && probe(*a, 130, 75) == 1).collect();
    if near.is_empty() {
        let (Some((x, z)), Some((_, sx, sz))) = (allies::body_near(), stance()) else { return 999 };
        return (x * sz - z * sx).atan2(x * sx + z * sz).to_degrees() as i32
    }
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
        9562 => owner(state).map_or(0, |c| { phantom::fade(c, 0.0, arg(2).max(1) as f32 / 100.0); 1 }),      // invisible, then back within this time (hundredths of a second)
        9503..=9599 if !mine(state) => if matches!(id, 9517..=9521 | 9525 | 9531 | 9534 | 9540 | 9541 | 9546..=9548 | 9550..=9556 | 9559..=9561) { 0 } else { 999 },
        9531 => { let what = arg(2); allies::ask(what, if what == 9 || what >= 90 { arg(3) } else { 0 }) }
        9532 => allies::gauge(arg(2), arg(3)),
        9534 => allies::hook(arg(2), arg(3) != 0),
        9559 => allies::aiming(),
        9535 => allies::tick(arg(2)),
        9536 => allies::anchor(arg(2)),
        9537 => allies::restage(arg(2), arg(3)),
        9517 => relics::stored(arg(2), arg(3)),
        9518 => relics::specimens(),
        9519 => relics::wound(arg(2)),
        9525 => allies::spot(arg(2) != 0),
        9543 => rest::quick(),
        9551 => rest::fated(),
        9553 => bosses::won(),
        9554 => bosses::fight(),
        9555 => powers::brew(arg(2)),
        9557 => { allies::glide(arg(2) as f32 / 100.0, arg(3) as f32); 0 }
        9558 => { allies::air(arg(2) as f32 / 100.0, arg(3) as f32); 0 }
        9556 => { bosses::cursed(arg(2)); 0 }
        9544 => spells::carry(arg(2)),
        9545 => spells::ready(arg(2), arg(3) != 0, arg(4)),
        9546 => allies::earned(),
        9547 => allies::duty(arg(2) & 1 != 0, arg(2) & 2 != 0),
        9548 => allies::join(),
        9550 => risen::necromancy(arg(2)),
        9552 => powers::gaze(arg(2) as f32),
        9538 => allies::fly(arg(2), arg(3) as f32 / 10000.0),
        9560 => allies::pull(arg(2), arg(3) as f32 / 10000.0),
        9561 => allies::stake(arg(2), arg(3) != 0),
        9540 => pad::held(arg(2)),
        9541 => pad::asked(arg(2), arg(3)),
        #[cfg(feature = "trial")]
        9597 => { let t: String = (arg(2)..arg(3)).map(|k| format!("{k} {}\n", hud::icon(k))).collect(); if let Some(d) = DIR.lock().ok().and_then(|d| d.clone()) { let _ = fs::write(d.join("touches.txt"), t); } 1 }
        #[cfg(feature = "trial")]
        9598 => pad::simulate(arg(2)),
        #[cfg(feature = "trial")]
        9595 => trial::gift(arg(2) | arg(3) << 28, 1),         // 2: talisman, 4: item; Lua's numbers only have 24 bits
        #[cfg(feature = "trial")]
        9594 => trial::trip(arg(2) * 1000 + arg(3)),
        #[cfg(feature = "trial")]
        9593 => { if let Some(p) = player() { freeze(p, true) } 1 }      // as if a deadly pit's surface was crossed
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
        #[cfg(feature = "trial")]
        9599 => { if let Some(b) = body() { (b.add(0x70) as *mut [f32; 3]).write_unaligned([arg(2) as f32 / 100.0, arg(3) as f32 / 100.0, arg(4) as f32 / 100.0]); 1 } else { 0 } }
        9530 => hud::set(arg(2), arg(3)),
        9549 => ASKED.load(Relaxed) as i32,
        9515 => player().map_or(1, |p| { let g = *(p.add(0x580) as *const *mut u8); if g.is_null() { 1 } else { (g.add(0x68) as *const i32).read_unaligned() } }),
        9520 => ledge(),
        9521 => climb(),
        9522 => wall(),
        9523 => { let r = float(); if let Ok(mut h) = HARMLESS.lock() { *h = (r != 2).then(Instant::now) } r }
        9526 => brand(arg(2)),
        9527 => player().and_then(|p| vitality(p)).map_or(0, |h| { *h = arg(2).clamp(1, *h.add(1)); 1 }),
        9528 => bagcraft(arg(2)),
        9529 => 1,                                               // "this is this computer's player" (otherwise 999, above)
        #[cfg(feature = "trial")]
        9524 if arg(2) == 3 => SPARED.load(Relaxed),
        9524 => match arg(2) { 0 => rise(), 1 => hoist(), _ => riding() },
        9513 => stance().map_or(0, |(_, x, z)| x.atan2(z).to_degrees() as i32),
        _ => std::mem::transmute::<usize, Callback>(ENV.load(Relaxed))(state),
    }
}

/// Crash log: address of the fault, registers and likely return addresses, relative to the game (+) or to the DLL (dll+).
static DIR: Mutex<Option<PathBuf>> = Mutex::new(None);           // only if the log is requested
static HOME: Mutex<Option<PathBuf>> = Mutex::new(None);
static FAULTS: AtomicI32 = AtomicI32::new(0);
static MODULE: AtomicUsize = AtomicUsize::new(0);
unsafe extern "system" fn fault(info: *const *const u8) -> i32 {
    let (record, context) = (*info, *info.add(1)); let kind = (record as *const u32).read_unaligned();
    if kind != 0xC000_0005 && kind != 0xC000_001D && kind != 0xC000_0094 || FAULTS.fetch_add(1, Relaxed) >= 6 { return 0 }
    let base = GetModuleHandleW(std::ptr::null()) as usize; let own = MODULE.load(Relaxed);
    let name = |a: usize| if a >= base && a < base + 0x600_0000 { Some(format!("+{:x}", a - base)) } else if a >= own && a < own + 0x40000 { Some(format!("dll+{:x}", a - own)) } else { None };
    let word = |p: *const u8, o: usize| (p.add(o) as *const usize).read_unaligned();
    let at = word(record, 16); let mut text = format!("fault {kind:x} at {}; address {:x}\n  registers", name(at).unwrap_or(format!("{at:x}")), word(record, 40));
    for k in 0..16 { text += &format!(" {:x}", word(context, 0x78 + 8 * k)) }
    let stack = word(context, 0x98) as *const u8; text += "\n  stack";
    for k in 0..160 { if let Some(n) = name(word(stack, 8 * k)) { text += &format!(" {n}") } }
    text += "\n";
    if let Ok(d) = DIR.try_lock() { if let Some(d) = d.as_ref() {
        use std::io::Write;
        if let Ok(mut f) = fs::OpenOptions::new().create(true).append(true).open(d.join("nightfarer.log")) { let _ = f.write_all(text.as_bytes()); }
    } }
    0
}

/// When a hit reaches the victim of a critical, the game only accepts the critical's own damage (hit of type 2) and drops the rest.
/// `p`: "victim of a critical? hit of type 2?". There we ask allies::lands whether the other hits must apply as usual.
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

/// The body of a critical hit's victim stays among what weapons touch (allies::exposed). `p`: the choice of its collision group.
// The game rewrites parts of this page itself: it must get its original protection back, or the game stops.
unsafe fn expose(p: *mut u8) -> bool {
    let mut c: Vec<u8> = vec![0x48, 0x8B, 0xCE, 0x48, 0xB8]; c.extend((allies::exposed as *const () as usize).to_le_bytes());                 // mov rcx,rsi ; mov rax,exposed
    c.extend([0xFF, 0xD0, 0x84, 0xC0, 0x48, 0xB8]); c.extend((p as usize + 15).to_le_bytes()); c.extend([0x74, 0x02, 0xFF, 0xE0]);           // call rax ; test al,al ; mov rax,usual group ; je +2 ; jmp rax
    c.extend([0x48, 0xB9]); c.extend((p as usize + 8).to_le_bytes()); c.extend([0xB8, 0x2E, 0, 0, 0, 0x40, 0x84, 0xFB, 0xFF, 0xE1]);          // mov rcx,next ; mov eax,2Eh ; test bl,dil ; jmp rcx
    let mut old = 0; let done = divert(p.add(3), &c); if done { VirtualProtect(p.add(3) as *mut c_void, 5, 0x40, &mut old); *p.add(3) = 0xE9; FlushInstructionCache(-1, p.add(3) as *const c_void, 5); let was = old; VirtualProtect(p.add(3) as *mut c_void, 5, was, &mut old); } done
}

/// The game applies a hit in a single place: `call` is that call (victim's damage, attacker, hit). We first go through
/// allies::blow, which only takes notes, then the game's function goes on with everything it expected.
unsafe fn witness(call: *mut u8) -> bool { through(call, allies::blow as *const () as usize) }
/// The call `call` first goes through `first`, with the same arguments, then goes on as planned.
unsafe fn through(call: *mut u8, first: usize) -> bool {
    let own = target(call.add(1));
    let mut c: Vec<u8> = vec![0x51, 0x52, 0x41, 0x50, 0x41, 0x51, 0x48, 0x83, 0xEC, 0x28, 0x48, 0xB8];      // save rcx, rdx, r8, r9 ; sub rsp,40 ; mov rax,blow
    c.extend(first.to_le_bytes());
    c.extend([0xFF, 0xD0, 0x48, 0x83, 0xC4, 0x28, 0x41, 0x59, 0x41, 0x58, 0x5A, 0x59, 0x48, 0xB8]);        // call rax ; add rsp,40 ; restore all four ; mov rax,own
    c.extend(own.to_le_bytes()); c.extend([0xFF, 0xE0]);                                                   // jmp rax
    divert(call, &c)
}
/// Code that only jumps to `to`: mov rax,to ; jmp rax.
fn leap(to: usize) -> Vec<u8> { let mut c = vec![0x48, 0xB8]; c.extend(to.to_le_bytes()); c.extend([0xFF, 0xE0]); c }
/// The `call` instruction now calls code `c`, placed within reach.
unsafe fn divert(call: *mut u8, c: &[u8]) -> bool {
    let mut room = std::ptr::null_mut();
    for k in 1..2000usize { room = VirtualAlloc((call as usize & !0xFFFF).wrapping_sub(k << 20) as *mut c_void, 0x1000, 0x3000, 0x04); if !room.is_null() { break } }
    if room.is_null() || (call as isize - room as isize).abs() > 0x7FF0_0000 { return false }
    std::ptr::copy_nonoverlapping(c.as_ptr(), room as *mut u8, c.len());
    let mut old = 0; if VirtualProtect(room as *mut c_void, 0x1000, 0x20, &mut old) == 0 || VirtualProtect(call as *mut c_void, 5, 0x40, &mut old) == 0 { return false }
    (call.add(1) as *mut i32).write_unaligned((room as isize - call as isize - 5) as i32);
    VirtualProtect(call as *mut c_void, 5, old, &mut old); FlushInstructionCache(-1, call as *const c_void, 5); true
}

/// The `size` bytes at `p` become a call to `to`, after the instructions `first` that hand it its arguments.
unsafe fn ask(p: *mut u8, first: &[u8], size: usize, to: usize) -> bool {
    let mut old = 0; if first.len() + 5 > size || VirtualProtect(p as *mut c_void, size, 0x40, &mut old) == 0 { return false }
    let was = std::slice::from_raw_parts(p, size).to_vec(); let mut new = vec![0x90u8; size]; new[..first.len()].copy_from_slice(first); new[first.len()] = 0xE8;
    std::ptr::copy_nonoverlapping(new.as_ptr(), p, size); let done = divert(p.add(first.len()), &leap(to)); if !done { std::ptr::copy_nonoverlapping(was.as_ptr(), p, size) }
    let mut now = 0; VirtualProtect(p as *mut c_void, size, old, &mut now); FlushInstructionCache(-1, p as *const c_void, size); done
}

unsafe fn install(dir: PathBuf) {
    let base = GetModuleHandleW(std::ptr::null()); let code = code(base); let mut report = String::new();
    // natives/Nightfarer holds this DLL, mod the files made from the players' games
    report += &format!("attacks timed: {}\n", fs::read(dir.join("../../mod/hits.bin")).map_or(0, |raw| allies::learn(&raw)));
    let mut seek = |name: &str, pattern: &str| {
        let r = find(&code, pattern);
        report += &format!("{name}: {}\n", r.map_or("not found".into(), |p| format!("{:x}", p as usize - base as usize))); r
    };
    // where the game keeps the script's act and env functions
    let setup = seek("script", "48 8D 05 ?? ?? ?? ?? 48 89 05 ?? ?? ?? ?? 48 8D 05 ?? ?? ?? ?? 48 89 05 ?? ?? ?? ?? 48 8B C1 C3");
    let argument = seek("arguments", "48 83 78 10 00 74 6D BA 01 00 00 00 48 89 74 24 30 48 8B CB E8");
    if let Some(p) = seek("summons", "49 83 BF E8 00 00 00 00 74 4C E8 ?? ?? ?? ?? 84 C0 75") { ALLOW.store(target(p.add(11)), Relaxed) }
    if let Some(p) = seek("rays", "48 8B 0D ?? ?? ?? ?? 48 8B 89 98 00 00 00 4C 8D 4D ?? 4C 8D 45 ?? BA 5D 00 00 00 E8") {
        PHYSICS.store(target(p.add(3)), Relaxed); RAY.store(target(p.add(0x1C)), Relaxed);
    }
    if let Some(p) = seek("call", "48 89 74 24 10 57 48 83 EC 20 8B FA 83 CE FF 8B D6 48 8B D9 E8") { CALL.store(p as usize - 5, Relaxed) } // Seamless Co-op replaces the first 5 bytes
    if let Some(p) = seek("tables", "48 8B 0D ?? ?? ?? ?? 48 85 C9 0F 84 ?? ?? ?? ?? 45 33 C0 BA 8D 00 00 00 E8") { TABLES.store(target(p.add(3)), Relaxed) }
    // both places first ask whether this is the player of this computer, the only one the game would hide for sure
    let mut laid = [false; 2]; let local = |call: *mut u8| { if *call != 0xE8 { return false } rescue::LOCAL.store(target(call.add(1)), Relaxed); divert(call, &leap(rescue::hideable as *const () as usize)) };
    if let Some(p) = seek("enemy sight", "0F B6 05 ?? ?? ?? ?? 88 87 A1 00 00 00") {
        allies::HIDE.store(target(p.add(3)), Relaxed); laid[0] = local(p.sub(0x52)) && ask(p, &[0x48, 0x8B, 0xCE, 0x48, 0x8B, 0xD7], 13, rescue::sight as *const () as usize);         // mov rcx,rsi ; mov rdx,rdi
    }
    if let Some(p) = seek("enemy hearing", "80 3D ?? ?? ?? ?? 00 74 05 0F B6 C3 EB 02 32 C0 F6 C3 01 74 07 83 E3 FE") {
        allies::HUSH.store(target(p.add(2)) + 1, Relaxed); laid[1] = local(p.sub(0x5B)) && ask(p, &[0x48, 0x8B, 0xCF], 12, rescue::hearing as *const () as usize);                      // mov rcx,rdi
    }
    if let Some(p) = seek("fall camera", "48 8B 0B B2 01 E8 ?? ?? ?? ?? 48 8B 03 48 8B 88 90 01 00 00 48 8B 89 E8 00 00 00 E8 ?? ?? ?? ?? 84 C0") { divert(p.add(5), &leap(freeze as *const () as usize)); }
    if let Some(p) = seek("effect removal", "48 83 EC 28 8B C2 48 8B 51 08 48 85 D2 74 ?? 90 39 42 08") { relics::REMOVE.store(p as usize, Relaxed) }
    if let Some(p) = seek("effect giving", "48 8B C4 48 89 58 08 48 89 70 10 57 48 81 EC C0 00 00 00 0F 28 05 ?? ?? ?? ?? 48 8B F1 0F 28 0D ?? ?? ?? ?? 48 8D 48 88 0F 29 40 A8 41 0F B6 D8") { powers::GIVE.store(p as usize, Relaxed) }
    if let Some(p) = seek("texts", "48 8B 3D ?? ?? ?? ?? 44 0F B6 30 48 85 FF 75") { relics::WORDS.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("text reading", "8B DA 44 8B CA 33 D2 48 8B F9 44 8D 42 6F E8 ?? ?? ?? ?? 48 85 C0 75 41 44 8B CB 44 8D 40 0A") { relics::SAY.store(target(p.add(15)), Relaxed) }
    if let Some(p) = seek("rest", "48 89 5C 24 08 57 48 83 EC 20 48 8B D9 E8 ?? ?? ?? ?? 48 8B 13 48 8B CB 0F B6 F8 FF 92 68 01 00 00 48 85 C0 74 11") { rest::REFILL.store(p as usize, Relaxed) }
    if let Some(p) = seek("session states", "48 8B 3D ?? ?? ?? ?? 48 85 FF ?? ?? 32 C0 E9") { rest::FLAGS.store(target(p.add(3)), Relaxed) }
    if let Some(p) = seek("state reading", "48 83 EC 28 8B 12 85 D2") { rest::RAISED.store(p as usize, Relaxed) }
    let critical = seek("criticals", "C0 E9 03 F6 C1 01 74 10 80 BB D9 00 00 00 02 75 5C C6 44 24 20 01 EB 43");
    let group = seek("victim collisions", "40 84 FB B8 2E 00 00 00 0F 44 D8 85 DB 79");
    let blows = seek("hits", "44 0F B6 8C 24 A8 00 00 00 4D 8B C6 49 8B D4 44 88 6C 24 20 48 8B CD E8 ?? ?? ?? ?? 44 0F B6 A4 24");
    let request = seek("requested move", "48 8B 49 28 E8 ?? ?? ?? ?? 48 8B C8 8B D3 E8 ?? ?? ?? ?? EB");
    let tongue = seek("voices", "48 83 EC 28 48 8B 01 FF 90 68 01 00 00 48 85 C0 74 0C 0F B6 80 C2 00 00 00 48 83 C4 28 C3");
    if let Some(p) = seek("session data", "48 8B 05 ?? ?? ?? ?? 48 85 C0 74 05 48 8B 40 58 C3 C3") { creation::SHEET.store(target(p.add(3)), Relaxed) }
    let hello = seek("title notice", "BA 83 1A 06 00 48 8D 4D F8 E8 ?? ?? ?? ?? 90 48 8B 0E 4C 8B C0 48 8B 51 30");
    let body = seek("body type", "4D 8B C5 48 8D 54 24 60 48 8D 4C 24 40 E8 ?? ?? ?? ?? 90 4D 8B C4 49 8B D6 48 8B C8 E8");
    // the lock-on goes through all the characters around, and asks whether each one is hostile
    let lock = seek("lock-on", "48 8B D0 49 8B CF E8 ?? ?? ?? ?? 85 C0 0F 84 ?? ?? ?? ?? 4D 3B F7 0F 84");
    if let Some(p) = seek("aim points", "48 8B 05 ?? ?? ?? ?? 48 8B 78 10 48 89 7C 24 48 48 85 FF 0F 84") { rescue::AIMS.store(target(p.add(3)), Relaxed) }
    // the stall of a merchant, being filled
    if let Some(p) = seek("stalls", "48 8D 4C 24 40 E8 ?? ?? ?? ?? 48 8D 4C 24 40 E8 ?? ?? ?? ?? 84 C0 74 ?? 48 8D 54 24 40 48 8D 8D 88 00 00 00") {
        relics::ON_SALE.store(target(p.add(16)), Relaxed); divert(p.add(15), &leap(relics::on_sale as *const () as usize));
    }
    let cloth = (seek("fabric, bones given", figure::GIVEN), seek("fabric, bones taken back", figure::TAKEN)); let volumes = seek("fabric, volumes", figure::VOLUMES);
    let own = seek("look", "48 83 EC 40 8B 81 40 05 00 00 45 33 F6 41 8B DE 48 8B F9");
    // the function that tells whether a spirit can be called: it asks if there is already one, then looks at the player's state
    if let Some(p) = seek("player", "E8 ?? ?? ?? ?? 84 C0 75 0B 83 7B 20 00 7D 05 40 32 FF EB 03 40 B7 01 48 8B 05 ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? ?? 48 8B 80") {
        ACTIVE.store(target(p.add(1)), Relaxed); WORLD.store(target(p.add(26)), Relaxed); PLAYER.store((p.add(84) as *const u32).read_unaligned() as usize, Relaxed);
    }
    // "no stake in reach": the call that sends the spirits away
    if let Some(p) = seek("no stake", "41 80 BF B7 00 00 00 00 75 ?? 41 80 BF B5 00 00 00 00 75 08 49 8B CF E8") {
        AWAY.store(target(p.add(24)), Relaxed); report += &format!("the family stays: {}\n", divert(p.add(23), &leap(stray as *const () as usize)));
    }
    #[cfg(feature = "trial")]
    { report += &trial::install(&code); let ok = pad::intercept(base, |p| { let mut old = 0; VirtualProtect(p, 8, 4, &mut old); }); report += &format!("simulated controller: {ok}\n"); }
    if VALUES[5].load(Relaxed) != 0 { report += &hud::install(base, &code) }
    if VALUES[5].load(Relaxed) != 0 && VALUES[9].load(Relaxed) != 0 { report += &grail::install(&code) }
    if let Some(p) = critical { report += &format!("shared criticals: {}\n", soften(p)) }
    if let Some(p) = group { report += &format!("victims within reach: {}\n", expose(p)) }
    if let (Some(given), Some(taken)) = cloth { report += &format!("fabric at the hero's size: {}\n", figure::fabric(given, taken)) }
    if let Some(p) = volumes { report += &format!("fabric around a body at rest: {}\n", figure::volumes(p)) }
    if let Some(p) = blows { report += &format!("hits followed: {}\n", witness(p.add(23))) }
    if let Some(p) = request {
        let turn = target(p.add(15)) as *mut u8; let call = |o: usize| (*turn.add(o) == 0xE8).then(|| target(turn.add(o + 1)));
        if let (Some(name), Some(send)) = (call(0x4D), call(0x79)) { phantom::NAME.store(name, Relaxed); phantom::SEND.store(send, Relaxed); report += &format!("named moves: {}\n", through(p.add(14), phantom::utter as *const () as usize)) }
    }
    if let (Some(p), true) = (lock, VALUES[2].load(Relaxed) != 0) {
        rescue::HOSTILE.store(target(p.add(7)), Relaxed); report += &format!("downed out of sight: {laid:?}\n"); report += &format!("downed allies aimed at: {}\n", divert(p.add(6), &leap(rescue::aimed as *const () as usize)))
    }
    if let Some(p) = tongue { VOICE.store(p as usize, Relaxed); report += &format!("voice tables: {}\n", swap(base, p as usize, voice as *const () as usize)) }
    if let (Some(p), Some(then)) = (hello, body) { report += &format!("title step: {}\n", welcome::install(VALUES[15].load(Relaxed) != 0 && !welcome::seen(), p, target(then.add(14)), &code)) }
    report += &creation::install(base, body.map(|p| p.add(13)));
    if let Some(p) = own { report += &format!("look tables: {}\n", dress(base, p as usize - 5)) }
    if let (Some(setup), Some(argument)) = (setup, argument) {
        ARGUMENT.store(target(argument.add(21)), Relaxed); let first = target(setup.add(3)); let second = target(setup.add(17));
        // both functions start alike; env is the one the "arguments" pattern comes from
        let near = |f: usize| (argument as usize).wrapping_sub(f) < 0x100;
        let (own, slot) = if near(first) { (first, target(setup.add(10))) } else { (second, target(setup.add(24))) };
        ENV.store(own, Relaxed); let slot = slot as *mut usize; CONTEXT.store(target((own as *mut u8).add(14)), Relaxed);
        // the game fills this slot while starting: wait, then step in
        for _ in 0..6000 {
            if slot.read_volatile() == ENV.load(Relaxed) { slot.write_volatile(env as *const () as usize); report += "ready\n"; break }
            std::thread::sleep(std::time::Duration::from_millis(50));
        }
    }
    if VALUES[7].load(Relaxed) != 0 { let _ = fs::write(dir.join("nightfarer.log"), report); }
}

#[no_mangle]
extern "system" fn DllMain(module: *mut c_void, reason: u32, _: *mut c_void) -> i32 {
    if reason == 1 {
        unsafe { DisableThreadLibraryCalls(module); }
        let dir = folder(module); options(&dir); bosses::read(&dir);
        #[cfg(feature = "trial")] VALUES[7].store(1, Relaxed);
        if let Ok(mut h) = HOME.lock() { *h = Some(dir.clone()) }
        if VALUES[7].load(Relaxed) != 0 {
            MODULE.store(module as usize, Relaxed); if let Ok(mut d) = DIR.lock() { *d = Some(dir.clone()) }
            unsafe { AddVectoredExceptionHandler(1, fault); }
        }
        std::thread::spawn(move || unsafe { install(dir) });
    }
    1
}
