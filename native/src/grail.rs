//! The grail's three slots on the equipment screen: relics are put on and taken off there, like talismans.
//!
//! The screen is a grid of thirty cells, five per row; the fourth row holds the talismans. No cell is left for the grail, so the
//! cells of that row serve twice: when the cursor steps below the talismans, they move to the grail's row, and what the game reads,
//! puts on or takes off through them is the grail's content (relics.rs). hud.rs draws the row that has no cells.
//!
//! Relics only go in the grail: the talismans' slots refuse them, and each list only offers what its slots accept.
use super::*;

const GRID: usize = 0xA38;                                    // in the screen: cursor at +0xD4, cells per row at +0xD8
const CELLS: usize = 0x2550;                                  // thirty cells of 0x58 bytes: kind, slot, item
const FIRST: i32 = 17;                                        // slots 17 to 20: the talismans
const ROW: i32 = 3;
static MOVE: AtomicUsize = AtomicUsize::new(0);               // (grid, cell, false): moves the cursor
static WORN: AtomicUsize = AtomicUsize::new(0);               // (equipment, slot) -> rank in the inventory, or -1
static PUT: AtomicUsize = AtomicUsize::new(0);                // (slot, item): the item chosen in the list
static TAKE: AtomicUsize = AtomicUsize::new(0);               // (slot, bool)
static COUNT: AtomicUsize = AtomicUsize::new(0);              // (equipment) -> talisman slots owned
static FRESH: AtomicUsize = AtomicUsize::new(0);              // (screen): shows the details of the cell under the cursor
static ITEM: AtomicUsize = AtomicUsize::new(0);               // (out, rank): the item a list shows, its kind at +0x4C, -1 for none
static USED: AtomicUsize = AtomicUsize::new(0);               // (equipment, rank) -> slot that holds the item, or -1
static NOW: AtomicUsize = AtomicUsize::new(0);                // (menus, out): the hero's figures
static THEN: AtomicUsize = AtomicUsize::new(0);               // (menus, out, change): the same after a change of equipment
static OPEN: AtomicI32 = AtomicI32::new(4);                   // that number, when the screen opened
static BELOW: AtomicI32 = AtomicI32::new(0);                  // the cells are on the grail's row
static BEAT: Mutex<Option<Instant>> = Mutex::new(None);       // last time the screen was drawn
static TITLES: Mutex<Option<Vec<(usize, Vec<u16>)>>> = Mutex::new(None);
const TITLE: u32 = 298100;                                    // "Relic 1" and following, in the menus' texts
static CURSOR: AtomicI32 = AtomicI32::new(0);

fn alive() -> bool { BEAT.lock().ok().and_then(|b| *b).is_some_and(|t| t.elapsed().as_secs_f32() < 0.5) }
fn slot(slot: i32) -> Option<usize> {
    (alive() && BELOW.load(Relaxed) != 0 && (FIRST..FIRST + 4).contains(&slot)).then_some((slot - FIRST) as usize)
}
unsafe extern "system" fn worn(gear: *mut u8, at: i32) -> i32 {
    if let Some(k) = slot(at) { return relics::held(k).and_then(|id| relics::rank(id)).unwrap_or(-1) }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> i32>(WORN.load(Relaxed))(gear, at)
}
unsafe extern "system" fn put(at: i32, item: *mut u8) -> usize {
    let (rank, kind) = ((item.add(0x48) as *const i32).read_unaligned(), (item.add(0x4C) as *const i32).read_unaligned());
    let id = if kind == -1 { None } else { relics::at(rank) };
    if let Some(k) = slot(at) { let id = id.unwrap_or(0); if id == 0 || relics::held(k) == Some(id) { relics::hold(k, 0) } else if relics::relic(id) { relics::hold(k, id) } return 0 }
    if (FIRST..FIRST + 4).contains(&at) && id.is_some_and(relics::relic) { return 0 }
    std::mem::transmute::<usize, unsafe extern "system" fn(i32, *mut u8) -> usize>(PUT.load(Relaxed))(at, item)
}
unsafe extern "system" fn take(at: i32, all: u8) -> usize {
    if let Some(k) = slot(at) { relics::hold(k, 0); return 0 }
    std::mem::transmute::<usize, unsafe extern "system" fn(i32, u8) -> usize>(TAKE.load(Relaxed))(at, all)
}
/// An item of a list. On the talismans' row and the grail's, those their slots refuse are left out.
unsafe extern "system" fn item(out: *mut u8, rank: i32) -> *mut u8 {
    let r = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> *mut u8>(ITEM.load(Relaxed))(out, rank);
    if CURSOR.load(Relaxed) / 5 == ROW && alive() && relics::at(rank).is_some_and(|id| relics::relic(id) != (BELOW.load(Relaxed) != 0)) { (out.add(0x4C) as *mut i32).write_unaligned(-1) }
    r
}
unsafe extern "system" fn used(gear: *mut u8, rank: i32) -> i32 {
    if slot(FIRST).is_some() { if let Some(id) = relics::at(rank) { if let Some(k) = (0..3).find(|k| relics::held(*k) == Some(id)) { return FIRST + k as i32 } } }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32) -> i32>(USED.load(Relaxed))(gear, rank)
}
/// Figures shown next to the list. A relic of the grail takes no talisman's place: they stay the same.
unsafe extern "system" fn then(menus: *mut u8, out: *mut u8, change: *mut u8) -> *mut u8 {
    if slot(FIRST).is_some() { return std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8) -> *mut u8>(NOW.load(Relaxed))(menus, out) }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, *mut u8) -> *mut u8>(THEN.load(Relaxed))(menus, out, change)
}
/// "Talisman 1" becomes "Relic 1" while the cells are on the grail's row: the game reads its text again each time. The new one, made by
/// tools/classes.py, is copied over it if it fits; the game's own is put back afterwards.
unsafe fn title(relics: bool) {
    let Ok(mut kept) = TITLES.lock() else { return }; if relics == kept.is_some() { return }
    let long = |t: *const u16| (0..64).take_while(|k| *t.add(*k) != 0).count();
    if relics {
        let mut own = vec![];
        for k in 0..3 {
            let (Some(to), Some(from)) = (relics::say(&[200], 103050 + k), relics::say(&[200], TITLE + k)) else { continue }; let (room, new) = (long(to), long(from));
            if new == 0 || new > room { continue }
            own.push((to as usize, std::slice::from_raw_parts(to, room + 1).to_vec())); paint(to, std::slice::from_raw_parts(from, new + 1));
        }
        *kept = Some(own);
    } else if let Some(own) = kept.take() { for (at, t) in own { paint(at as *mut u16, &t) } }
}
unsafe fn paint(at: *mut u16, text: &[u16]) {
    let mut old = 0; if VirtualProtect(at as *mut c_void, 2 * text.len(), 4, &mut old) == 0 { return }
    std::ptr::copy_nonoverlapping(text.as_ptr(), at, text.len()); VirtualProtect(at as *mut c_void, 2 * text.len(), old, &mut old);
}
/// Relics worn as talismans, as former versions allowed: they move to the grail if it has room, or go back to the inventory.
pub unsafe fn sort() {
    if TAKE.load(Relaxed) == 0 { return }
    for (k, id) in relics::worn_charms().into_iter().enumerate().take(4) {
        if !relics::relic(id) { continue }
        let kept: Vec<Option<i32>> = (0..relics::slots() as usize).map(|k| relics::held(k)).collect();
        if !kept.contains(&Some(id)) { if let Some(free) = kept.iter().position(|x| x.is_none()) { relics::hold(free, id) } }
        std::mem::transmute::<usize, unsafe extern "system" fn(i32, u8) -> usize>(TAKE.load(Relaxed))(FIRST + k as i32, 0);
    }
}
/// The screen creates a cell per talisman slot: with the grail, it always needs the four of them.
unsafe extern "system" fn count(gear: *mut u8) -> i32 {
    let own = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> i32>(COUNT.load(Relaxed))(gear);
    OPEN.store(own, Relaxed); BELOW.store(0, Relaxed); CURSOR.store(0, Relaxed); title(false); if relics::slots() > 0 { 4 } else { own }
}

/// The list too has its cells, one per slot.
unsafe extern "system" fn listed(gear: *mut u8) -> i32 {
    if slot(FIRST).is_some() { return relics::slots() }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8) -> i32>(COUNT.load(Relaxed))(gear)
}

#[link(name = "user32")]
extern "system" {
    fn GetForegroundWindow() -> *mut c_void;
    fn GetCursorPos(at: *mut [i32; 2]) -> i32;
    fn ScreenToClient(window: *mut c_void, at: *mut [i32; 2]) -> i32;
    fn GetClientRect(window: *mut c_void, out: *mut [i32; 4]) -> i32;
}
static MOUSE: Mutex<Option<([i32; 2], Instant)>> = Mutex::new(None);
/// The mouse: moved lately, and the cell of these two rows it is over (grail's row, column).
unsafe fn mouse() -> (bool, Option<(bool, i32)>) {
    let (mut p, mut r) = ([0i32; 2], [0i32; 4]); let w = GetForegroundWindow();
    if GetCursorPos(&mut p) == 0 || ScreenToClient(w, &mut p) == 0 || GetClientRect(w, &mut r) == 0 || r[2] <= 0 || r[3] <= 0 { return (false, None) }
    let Ok(mut last) = MOUSE.lock() else { return (false, None) };
    match *last { Some((at, when)) if at == p => { if when.elapsed().as_secs_f32() > 0.15 { return (false, None) } } None => { *last = Some((p, Instant::now() - std::time::Duration::from_secs(1))); return (false, None) } _ => *last = Some((p, Instant::now())) }
    // the menus are 1920 x 1080, centred in the window
    let scale = (r[2] as f32 / 1920.0).min(r[3] as f32 / 1080.0); let (x, y) = ((p[0] as f32 - r[2] as f32 / 2.0) / scale + 960.0, (p[1] as f32 - r[3] as f32 / 2.0) / scale + 540.0);
    let col = ((x - 168.0) / 104.7).round(); if (x - 168.0 - 104.7 * col).abs() > 46.0 || !(0.0..4.0).contains(&col) { return (true, None) }
    (true, if (y - 574.0).abs() < 46.0 { Some((false, col as i32)) } else if (y - 684.0).abs() < 46.0 { Some((true, col as i32)) } else { None })
}

/// Once per frame, after the screen: follows the cursor. Returns (talisman slots owned, the cells are on the grail's row).
pub unsafe fn steer(view: *mut u8, room: i32) -> (i32, bool) {
    let grid = view.add(GRID); let read = |o: usize| (grid.add(o) as *const i32).read_unaligned(); let own = OPEN.load(Relaxed);
    if let Ok(mut b) = BEAT.lock() { *b = Some(Instant::now()) }
    if MOVE.load(Relaxed) == 0 || read(0xD8) != 5 { return (own, false) }
    if room == 0 { BELOW.store(0, Relaxed); title(false); CURSOR.store(read(0xD4), Relaxed); return (own, false) }
    let (at, last, below) = (read(0xD4), CURSOR.load(Relaxed), BELOW.load(Relaxed) != 0); let (row, col, from) = (at / 5, at % 5, last / 5);
    let mut next = below && row == ROW; let mut to = at;
    let (moved, over) = mouse();
    if moved {
        match over { Some((true, c)) if !below && (1..=room).contains(&c) => { next = true; to = 5 * ROW + c - 1 } Some((false, c)) if below && c < own => { next = false; to = 5 * ROW + c } _ => {} }
    } else if at != last {
        if !below && (from, row) == (ROW, ROW + 1) { next = true; to = 5 * ROW + (col - 1).clamp(0, room - 1) }              // down from the talismans
        else if !below && (from, row) == (ROW + 1, ROW) { next = true; to = 5 * ROW + (col - 1).clamp(0, room - 1) }         // up from the items
        else if below && (from, row) == (ROW, ROW - 1) { next = false; to = 5 * ROW + (last % 5 + 1).min(own - 1) }          // up from the grail
    }
    // the grid also stops on the cells left empty after the last slot: go round them
    let end = if next { room } else { own }.max(1);
    if to / 5 == ROW && to % 5 >= end {
        to = 5 * ROW + if from != ROW || last % 5 == 0 { end - 1 } else if moved { (last % 5).min(end - 1) } else { 0 };
    }
    BELOW.store(next as i32, Relaxed); title(next);
    let cells = view.add(CELLS); let cells = cells.add(cells.align_offset(8));
    for k in 0..4 {
        let real = k < if next { room } else { own }; let cell = cells.add(0x58 * (5 * ROW + k) as usize) as *mut [i32; 3];
        cell.write_unaligned(if real { [0x27, FIRST + k, -1] } else { [0, -1, -1] });
    }
    CURSOR.store(to, Relaxed);
    if to != at { std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, i32, u8) -> u8>(MOVE.load(Relaxed))(grid, to, 0); }
    if to != at || next != below { std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8)>(FRESH.load(Relaxed))(view) }
    (own, next)
}

/// The calls the menus make to those functions now go through ours.
pub unsafe fn install(code: &[(*mut u8, usize)]) -> String {
    let put_at = find(code, "48 8B C4 56 57 41 54 41 56 41 57 48 81 EC 90 00 00 00 48 C7 40 88 FE FF FF FF 48 89 58 08 48 89 68 18 8B F9 83 7A 4C FF 75");
    let take_at = find(code, "48 89 5C 24 08 48 89 74 24 10 57 48 83 EC 20 48 83 3D ?? ?? ?? ?? 00 0F B6 F2 8B D9 75");
    let count_at = find(code, "48 81 C1 B0 02 00 00 E8 ?? ?? ?? ?? 8B F0 41 8B FE");
    let worn_at = find(code, "48 8D 8F B0 02 00 00 8B D6 E8 ?? ?? ?? ?? 8B D0 48 8B CB E8 ?? ?? ?? ?? E9");
    let move_at = find(code, "48 89 5C 24 08 48 89 6C 24 10 48 89 74 24 18 48 89 7C 24 20 41 56 48 83 EC 20 44 8B B1 D4 00 00 00 41 0F B6 E8 8B F2 48 8B F9 E8");
    let fresh_at = find(code, "E8 ?? ?? ?? ?? 3B C6 74 08 49 8B CE E8 ?? ?? ?? ?? 49 8B 86 E8 01 00 00");
    let (Some(p), Some(t), Some(c), Some(w), Some(m), Some(f)) = (put_at, take_at, count_at, worn_at, move_at, fresh_at) else {
        return format!("grail slots: not found {put_at:?} {take_at:?} {count_at:?} {worn_at:?} {move_at:?} {fresh_at:?}\n")
    };
    FRESH.store(target(f.add(13)), Relaxed);
    let jump = |to: usize| { let mut c = vec![0x48, 0xB8]; c.extend(to.to_le_bytes()); c.extend([0xFF, 0xE0]); c };                    // mov rax,to ; jmp rax
    PUT.store(p as usize, Relaxed); TAKE.store(t as usize, Relaxed); COUNT.store(target(c.add(8)), Relaxed); WORN.store(target(w.add(10)), Relaxed);
    let mut n = 0;
    if let Some(s) = find(code, "E8 ?? ?? ?? ?? 90 E8 ?? ?? ?? ?? 48 8B C8 4C 8D 87 ?? ?? 00 00 48 8D 95 E0 00 00 00 E8") {
        NOW.store(target(s.add(1)), Relaxed); THEN.store(target(s.add(29)), Relaxed);
    }
    let own_count = target(c.add(8)); let own_then = THEN.load(Relaxed);
    for (own, new) in [(p as usize, put as *const () as usize), (t as usize, take as *const () as usize), (own_count, listed as *const () as usize), (own_then, then as *const () as usize)] {
        if own == 0 { continue }
        let mut calls = vec![];
        for &(at, size) in code { for i in 0..size.saturating_sub(5) { let j = at.add(i); if (*j == 0xE8 || *j == 0xE9 && own != own_count) && target(j.add(1)) == own && j != c.add(7) { calls.push(j) } } }
        for j in calls { n += divert(j, &jump(new)) as i32 }
    }
    for o in 9..0x80 { let j = w.add(o); if *j == 0xE8 && target(j.add(1)) == WORN.load(Relaxed) { n += divert(j, &jump(worn as *const () as usize)) as i32 } }
    ITEM.store(target(w.add(20)), Relaxed); let jump_item = jump(item as *const () as usize); let mut lists = 0;
    for &(at, size) in code { for i in 0..size.saturating_sub(32) {
        let j = at.add(i); let b = |k: usize| *j.add(k);
        if b(0) == 0xE8 && b(5) == 0x90 && b(6) == 0x83 && ((b(7), b(9)) == (0x7D, 0xFF) || (b(7), b(8), b(10)) == (0x7C, 0x24, 0xFF)) && target(j.add(1)) == ITEM.load(Relaxed) { lists += divert(j, &jump_item) as i32 }
        if b(0) == 0x8B && b(1) == 0x53 && std::slice::from_raw_parts(j, 16) == [0x8B, 0x53, 0x48, 0x48, 0x81, 0xC1, 0xB0, 0x02, 0, 0, 0x48, 0x83, 0xC4, 0x20, 0x5B, 0xE9] {
            // the same code leads to a neighbour that tells new items: only the search among the slots is ours
            let to = target(j.add(16)); if std::slice::from_raw_parts(to as *const u8, 13) != [0x48, 0x89, 0x74, 0x24, 0x18, 0x57, 0x48, 0x83, 0xEC, 0x20, 0x83, 0xCE, 0xFF] { continue }
            USED.store(to, Relaxed); lists += divert(j.add(15), &jump(used as *const () as usize)) as i32;
        }
    } }
    n += divert(c.add(7), &jump(count as *const () as usize)) as i32; MOVE.store(m as usize, Relaxed);
    format!("grail slots: {n} calls, {lists} lists\n")
}
