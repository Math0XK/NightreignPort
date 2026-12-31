//! Skill and ultimate art on Nightreign's keys: action + left / right trigger on a controller, one key each on the keyboard.
//! Elden Ring's quick access (action button held, Y by default) keeps these buttons for itself: so we read them directly, without changing what the game gets.
use std::ffi::c_void;
use std::sync::atomic::{AtomicI32, AtomicUsize, Ordering::Relaxed};
use std::sync::Mutex;
use std::time::{Duration, Instant};

#[repr(C)]
#[derive(Clone, Copy, Default)]
pub struct Pad { packet: u32, buttons: u16, left: u8, right: u8, sticks: [i16; 4] }
type Read = unsafe extern "system" fn(u32, *mut Pad) -> u32;

#[link(name = "kernel32")]
extern "system" {
    fn GetModuleHandleW(name: *const u16) -> *mut u8;
    fn GetProcAddress(module: *mut u8, name: *const u8) -> *mut c_void;
    fn GetCurrentProcessId() -> u32;
}
#[link(name = "user32")]
extern "system" {
    fn GetAsyncKeyState(key: i32) -> i16;
    fn GetForegroundWindow() -> *mut c_void;
    fn GetWindowThreadProcessId(window: *mut c_void, process: *mut u32) -> u32;
}

// Buttons chosen by the player in the game menu: action, weapon skill, strong attack (key numbers in its texts).
// Bits of an XInput controller; the triggers as 0x10000 and 0x20000.
const NAMES: [(&str, i32); 14] = [("KG_R_D'", 0x1000), ("KG_R_R'", 0x2000), ("KG_R_L'", 0x4000), ("KG_R_U'", 0x8000), ("KG_L1'", 0x100), ("KG_R1'", 0x200),
    ("KG_L2'", 0x1_0000), ("KG_R2'", 0x2_0000), ("KG_L3'", 0x40), ("KG_R3'", 0x80), ("KG_L_U'", 1), ("KG_L_D'", 2), ("KG_L_L'", 4), ("KG_L_R'", 8)];
const ICONS: [i32; 3] = [27, 25, 23];
static CHOSEN: [AtomicI32; 3] = [AtomicI32::new(0x8000), AtomicI32::new(0x1_0000), AtomicI32::new(0x2_0000)];
unsafe fn chosen(k: usize) -> i32 { CHOSEN[k].load(Relaxed) }
/// Reads the buttons again now and then; on the keyboard, the game shows other images and the last known buttons remain.
unsafe fn learn(s: &mut State, now: Instant) {
    if s.learnt.map_or(false, |t| now - t < Duration::from_secs(2)) { return }
    s.learnt = Some(now);
    for k in 0..3 { let icon = crate::hud::icon(ICONS[k]); if let Some((_, bit)) = NAMES.iter().find(|n| icon.contains(n.0)) { CHOSEN[k].store(*bit, Relaxed) } }
}
const PULLED: u8 = 60;
const BUFFER: Duration = Duration::from_millis(350);      // a press slightly too early still counts, as for the game's attacks
const QUEUE: Duration = Duration::from_millis(800);       // during an attack, until the next move may start: the longest wait in Nightreign's animations
pub static KEYS: [AtomicI32; 2] = [AtomicI32::new(b'T' as i32), AtomicI32::new(b'G' as i32)];
static READ: AtomicUsize = AtomicUsize::new(0);

// ---- vibration: a downed hero feels each hit that revives them -------------------------------------------------------
type Shake = unsafe extern "system" fn(u32, *const [u16; 2]) -> u32;
static PULSE: Mutex<Option<(Instant, u16)>> = Mutex::new(None);
/// Shakes the controller for an instant, harder for a strong hit, as strongly as the game's own setting allows.
pub unsafe fn pulse(blows: i32) {
    let force = crate::vibration().clamp(0, 10); if force == 0 { return }
    let power = (if blows > 20 { 65535 } else { 42000 }) * force / 10; let long = if blows > 20 { 320 } else { 200 };
    if let Ok(mut p) = PULSE.lock() { *p = Some((Instant::now() + Duration::from_millis(long), power as u16)) }
}
/// At every frame: the game also sets the motors, so ours is repeated as long as it lasts, then stopped once.
pub unsafe fn tick() {
    if let Ok(mut s) = STATE.lock() { poll(&mut s) }          // no press is missed, even when the script asks for none
    let Ok(mut p) = PULSE.lock() else { return }; let Some((end, power)) = *p else { return };
    let port = STATE.lock().ok().and_then(|s| s.port); let over = Instant::now() >= end; if over { *p = None }
    let name: Vec<u16> = "XINPUT1_4.dll\0".encode_utf16().collect(); let module = GetModuleHandleW(name.as_ptr()); if module.is_null() { return }
    let shake = GetProcAddress(module, b"XInputSetState\0".as_ptr()); let Some(port) = port else { return }; if shake.is_null() { return }
    let motors = if over { [0, 0] } else { [power, power] }; std::mem::transmute::<*mut c_void, Shake>(shake)(port, &motors);
}

struct State { learnt: Option<Instant>, polled: Option<Instant>, sought: Option<Instant>, port: Option<u32>, since: [Option<Instant>; 2], fresh: [Option<Instant>; 2],
    queued: [Option<Instant>; 2], pulled: [bool; 2], paired: [bool; 2] }
static STATE: Mutex<State> = Mutex::new(State { learnt: None, polled: None, sought: None, port: None, since: [None; 2], fresh: [None; 2], queued: [None; 2], pulled: [false; 2], paired: [false; 2] });

unsafe fn focused() -> bool {
    let mut id = 0; GetWindowThreadProcessId(GetForegroundWindow(), &mut id); id == GetCurrentProcessId()
}

unsafe fn pad(s: &mut State, now: Instant) -> Pad {
    let mut p = Pad::default();
    if READ.load(Relaxed) == 0 {
        let name: Vec<u16> = "XINPUT1_4.dll\0".encode_utf16().collect(); let module = GetModuleHandleW(name.as_ptr());
        if module.is_null() { return simulated(p) }
        READ.store(GetProcAddress(module, b"XInputGetState\0".as_ptr()) as usize, Relaxed);
        if READ.load(Relaxed) == 0 { return simulated(p) }
    }
    let read = std::mem::transmute::<usize, Read>(READ.load(Relaxed));
    if let Some(k) = s.port { if read(k, &mut p) == 0 { return simulated(p) } s.port = None; p = Pad::default() }
    // polling an empty port is slow: only look for one now and then
    if s.sought.map_or(true, |t| now - t > Duration::from_secs(3)) {
        s.sought = Some(now);
        for k in 0..4 { if read(k, &mut p) == 0 { s.port = Some(k); break } }
    }
    simulated(p)
}

unsafe fn poll(s: &mut State) {
    let now = Instant::now();
    if s.polled.map_or(false, |t| now - t < Duration::from_millis(3)) { return }
    s.polled = Some(now);
    learn(s, now); let p = pad(s, now); let front = focused();
    let bits = p.buttons as i32 | ((p.left > PULLED) as i32) << 16 | ((p.right > PULLED) as i32) << 17; let action = bits & chosen(0) != 0;
    for k in 0..2 {
        let trigger = bits & chosen(k + 1) != 0; let key = KEYS[k].load(Relaxed);
        // action held, then the trigger; action may be released afterwards
        let down = trigger && (action || s.since[k].is_some()) || front && key > 0 && GetAsyncKeyState(key) < 0;
        if trigger && !s.pulled[k] { s.paired[k] = action } s.pulled[k] = trigger;
        match (down, s.since[k]) {
            (true, None) => { s.since[k] = Some(now); s.fresh[k] = Some(now); s.queued[k] = Some(now); if trigger { s.paired[k] = true } }
            (false, Some(_)) => s.since[k] = None,
            _ => {}
        }
    }
}

/// How long the key has been held in milliseconds, 0 if it is not.
pub unsafe fn held(k: i32) -> i32 {
    let Ok(mut s) = STATE.lock() else { return 0 }; poll(&mut s);
    s.since[(k & 1) as usize].map_or(0, |t| (t.elapsed().as_millis() as i32).max(1))
}
/// 1 if a recent press is waiting for an answer. `way`: 1 removes it; 3 removes it too, except for the end of the attack under way; 4 asks for that one.
/// 2: was the last pull of the trigger made with the action button? The game remembers the trigger alone, and would take it for a strong attack.
pub unsafe fn asked(k: i32, way: i32) -> i32 {
    let Ok(mut s) = STATE.lock() else { return 0 }; poll(&mut s); let k = (k & 1) as usize;
    match way {
        1 => { s.fresh[k] = None; s.queued[k] = None }
        2 => return s.paired[k] as i32,
        3 => s.fresh[k] = None,
        4 => return s.queued[k].map_or(0, |t| (t.elapsed() < QUEUE) as i32),
        _ => {}
    }
    s.fresh[k].map_or(0, |t| (t.elapsed() < BUFFER) as i32)
}

/// Key from the options file: a letter, a digit, F1 to F12, or "none".
pub fn key(name: &str) -> Option<i32> {
    let n = name.to_ascii_uppercase(); let b = n.as_bytes();
    if n == "NONE" { return Some(0) }
    if b.len() == 1 && b[0].is_ascii_alphanumeric() { return Some(b[0] as i32) }
    n.strip_prefix('F').and_then(|x| x.parse::<i32>().ok()).filter(|x| (1..=12).contains(x)).map(|x| 0x6F + x)
}

#[cfg(not(feature = "trial"))]
fn simulated(p: Pad) -> Pad { p }

// Tests: a simulated controller, seen by the game as well as by us.
#[cfg(feature = "trial")]
static FAKE: AtomicI32 = AtomicI32::new(0x8_0000);              // the game only polls controllers it saw when it started
#[cfg(feature = "trial")]
static REAL: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "trial")]
fn simulated(mut p: Pad) -> Pad {
    let f = FAKE.load(Relaxed); if f == 0 { return p }
    p.buttons |= f as u16; if f & 0x1_0000 != 0 { p.left = 255 } if f & 0x2_0000 != 0 { p.right = 255 }
    if f & 0x4_0000 != 0 { p.sticks[1] = 32767 } if f & 0x10_0000 != 0 { p.sticks[1] = -32767 }
    if f & 0x20_0000 != 0 { p.sticks[0] = 32767 } if f & 0x40_0000 != 0 { p.sticks[0] = -32767 } if f & 0x80_0000 != 0 { p.sticks[2] = 32767 } p
}
/// Bits of an XInput controller; 0x10000 and 0x20000: triggers; 0x40000: left stick forward; 0x80000: merely connected;
/// 0x100000, 0x200000, 0x400000: left stick back, right, left; 0x800000: camera to the right.
#[cfg(feature = "trial")]
pub fn simulate(bits: i32) -> i32 { FAKE.store(bits, Relaxed); REAL.load(Relaxed) as i32 }
#[cfg(feature = "trial")]
unsafe extern "system" fn feed(port: u32, out: *mut Pad) -> u32 {
    static PACKET: AtomicI32 = AtomicI32::new(1);
    let r = std::mem::transmute::<usize, Read>(REAL.load(Relaxed))(port, out);
    // before a game is loaded there is no script to press the buttons: they are read in a file next to the DLL
    if let Some(bits) = crate::DIR.lock().ok().and_then(|d| d.clone()).and_then(|d| std::fs::read_to_string(d.join("pad.txt")).ok()).and_then(|t| t.trim().parse().ok()) { FAKE.store(bits, Relaxed) }
    if port != 0 || FAKE.load(Relaxed) == 0 { return r }
    if r != 0 { *out = Pad::default() }
    *out = simulated(*out); (*out).packet = (*out).packet.wrapping_add(PACKET.fetch_add(1, Relaxed) as u32); 0
}
/// Replaces the controller reading in the game's import table.
#[cfg(feature = "trial")]
pub unsafe fn intercept(base: *mut u8, protect: impl Fn(*mut c_void)) -> bool {
    let name: Vec<u16> = "XINPUT1_4.dll\0".encode_utf16().collect(); let module = GetModuleHandleW(name.as_ptr()); if module.is_null() { return false }
    let own = [GetProcAddress(module, b"XInputGetState\0".as_ptr()) as usize, GetProcAddress(module, 100 as *const u8) as usize];
    let u = |o: usize| (base.add(o) as *const u32).read_unaligned() as usize;
    let mut at = u(u(0x3C) + 0x90);
    while u(at + 12) != 0 {
        let mut slot = base.add(u(at + 16)) as *mut usize;
        while *slot != 0 {
            if own.contains(&*slot) { REAL.store(*slot, Relaxed); protect(slot as *mut c_void); *slot = feed as *const () as usize; return true }
            slot = slot.add(1);
        }
        at += 20;
    }
    false
}
