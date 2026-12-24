//! Competence et technique ultime aux touches de Nightreign : action + gachette gauche / droite a la manette, une touche chacune au clavier.
//! L'acces rapide d'Elden Ring (bouton d'action tenu, Y par defaut) garde ces boutons pour lui : on les lit donc directement, sans rien changer a ce que le jeu recoit.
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

// Boutons choisis par le joueur dans le menu du jeu : action, competence d'arme, attaque puissante (numeros des touches dans ses textes).
// Bits d'une manette XInput ; les gachettes en 0x10000 et 0x20000.
const NAMES: [(&str, i32); 14] = [("KG_R_D'", 0x1000), ("KG_R_R'", 0x2000), ("KG_R_L'", 0x4000), ("KG_R_U'", 0x8000), ("KG_L1'", 0x100), ("KG_R1'", 0x200),
    ("KG_L2'", 0x1_0000), ("KG_R2'", 0x2_0000), ("KG_L3'", 0x40), ("KG_R3'", 0x80), ("KG_L_U'", 1), ("KG_L_D'", 2), ("KG_L_L'", 4), ("KG_L_R'", 8)];
const ICONS: [i32; 3] = [27, 25, 23];
static CHOSEN: [AtomicI32; 3] = [AtomicI32::new(0x8000), AtomicI32::new(0x1_0000), AtomicI32::new(0x2_0000)];
unsafe fn chosen(k: usize) -> i32 { CHOSEN[k].load(Relaxed) }
/// Relit les boutons de temps en temps ; au clavier, le jeu montre d'autres images et les derniers boutons connus restent.
unsafe fn learn(s: &mut State, now: Instant) {
    if s.learnt.map_or(false, |t| now - t < Duration::from_secs(2)) { return }
    s.learnt = Some(now);
    for k in 0..3 { let icon = crate::hud::icon(ICONS[k]); if let Some((_, bit)) = NAMES.iter().find(|n| icon.contains(n.0)) { CHOSEN[k].store(*bit, Relaxed) } }
}
const PULLED: u8 = 60;
const BUFFER: Duration = Duration::from_millis(350);      // un appui un peu trop tot compte encore, comme pour les attaques du jeu
pub static KEYS: [AtomicI32; 2] = [AtomicI32::new(b'T' as i32), AtomicI32::new(b'G' as i32)];
static READ: AtomicUsize = AtomicUsize::new(0);

struct State { learnt: Option<Instant>, polled: Option<Instant>, sought: Option<Instant>, port: Option<u32>, since: [Option<Instant>; 2], fresh: [Option<Instant>; 2] }
static STATE: Mutex<State> = Mutex::new(State { learnt: None, polled: None, sought: None, port: None, since: [None; 2], fresh: [None; 2] });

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
    // interroger un port vide est lent : n'en chercher un que de temps en temps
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
        // action tenue, puis la gachette ; l'action peut ensuite etre relachee
        let down = trigger && (action || s.since[k].is_some()) || front && key > 0 && GetAsyncKeyState(key) < 0;
        match (down, s.since[k]) {
            (true, None) => { s.since[k] = Some(now); s.fresh[k] = Some(now) }
            (false, Some(_)) => s.since[k] = None,
            _ => {}
        }
    }
}

/// Duree d'appui en millisecondes, 0 si la touche n'est pas tenue.
pub unsafe fn held(k: i32) -> i32 {
    let Ok(mut s) = STATE.lock() else { return 0 }; poll(&mut s);
    s.since[(k & 1) as usize].map_or(0, |t| (t.elapsed().as_millis() as i32).max(1))
}
/// 1 si un appui recent attend une reponse ; `used` le retire.
pub unsafe fn asked(k: i32, used: bool) -> i32 {
    let Ok(mut s) = STATE.lock() else { return 0 }; poll(&mut s); let k = (k & 1) as usize;
    if used { s.fresh[k] = None }
    s.fresh[k].map_or(0, |t| (t.elapsed() < BUFFER) as i32)
}

/// Touche du fichier d'options : une lettre, un chiffre, F1 a F12, ou « none ».
pub fn key(name: &str) -> Option<i32> {
    let n = name.to_ascii_uppercase(); let b = n.as_bytes();
    if n == "NONE" { return Some(0) }
    if b.len() == 1 && b[0].is_ascii_alphanumeric() { return Some(b[0] as i32) }
    n.strip_prefix('F').and_then(|x| x.parse::<i32>().ok()).filter(|x| (1..=12).contains(x)).map(|x| 0x6F + x)
}

#[cfg(not(feature = "essai"))]
fn simulated(p: Pad) -> Pad { p }

// Essais : une manette simulee, vue par le jeu comme par nous.
#[cfg(feature = "essai")]
static FAKE: AtomicI32 = AtomicI32::new(0);
#[cfg(feature = "essai")]
static REAL: AtomicUsize = AtomicUsize::new(0);
#[cfg(feature = "essai")]
fn simulated(mut p: Pad) -> Pad {
    let f = FAKE.load(Relaxed); if f == 0 { return p }
    p.buttons |= f as u16; if f & 0x1_0000 != 0 { p.left = 255 } if f & 0x2_0000 != 0 { p.right = 255 }
    if f & 0x4_0000 != 0 { p.sticks[1] = 32767 } p
}
/// Bits d'une manette XInput ; 0x10000 et 0x20000 : gachettes ; 0x40000 : stick gauche vers l'avant ; 0x80000 : seulement branchee.
#[cfg(feature = "essai")]
pub fn simulate(bits: i32) -> i32 { FAKE.store(bits, Relaxed); REAL.load(Relaxed) as i32 }
#[cfg(feature = "essai")]
unsafe extern "system" fn feed(port: u32, out: *mut Pad) -> u32 {
    static PACKET: AtomicI32 = AtomicI32::new(1);
    let r = std::mem::transmute::<usize, Read>(REAL.load(Relaxed))(port, out);
    if port != 0 || FAKE.load(Relaxed) == 0 { return r }
    if r != 0 { *out = Pad::default() }
    *out = simulated(*out); (*out).packet = (*out).packet.wrapping_add(PACKET.fetch_add(1, Relaxed) as u32); 0
}
/// Remplace la lecture de manette dans la table d'importation du jeu.
#[cfg(feature = "essai")]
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
