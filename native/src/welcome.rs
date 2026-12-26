//! Welcome message: the first time the game starts with the mod, a message box on the title screen, before the menu. It is the game's own box, the one that says
//! the last session was not closed properly; that notice still comes after ours when the game wants it. The text is in the menu texts
//! (tools/classes.py), in the player's language. A small file next to the DLL remembers that it was shown.
use std::{ffi::c_void, sync::atomic::{AtomicBool, AtomicI32, AtomicUsize, Ordering::Relaxed}};

/// Our text, among the system messages.
const TEXT: i32 = 904028000;
const SEEN: &str = "welcome.seen";
type Job = *mut u8;                                       // counted reference: the count is at +8
static NOTICE: AtomicUsize = AtomicUsize::new(0);         // the game's functions: notice step, text, box, "one, then the other"
static WORDS: AtomicUsize = AtomicUsize::new(0);
static BOX: AtomicUsize = AtomicUsize::new(0);
static THEN: AtomicUsize = AtomicUsize::new(0);
static DONE: AtomicBool = AtomicBool::new(false);

#[repr(C, align(16))]
struct Room([u8; 0x40]);                                  // the game's string takes 0x30 bytes

fn folder() -> Option<std::path::PathBuf> { crate::HOME.lock().ok().and_then(|d| d.clone()) }
/// Whether an earlier start of the game showed the message.
pub fn seen() -> bool { folder().is_some_and(|d| d.join(SEEN).exists()) }

/// Takes the place of the notice step: our message, then the notice, which the game leaves empty after a normal exit. The list of saved
/// games was just read: its pictures are put right.
unsafe extern "system" fn greet(step: *const *const u8, out: *mut Job) -> *mut Job {
    let notice: unsafe extern "system" fn(*const *const u8, *mut Job) -> *mut Job = std::mem::transmute(NOTICE.load(Relaxed));
    crate::creation::portraits(); let menu = *step; if DONE.swap(true, Relaxed) { return notice(step, out) }      // called whatever the state of the save
    let words: unsafe extern "system" fn(*mut Room, i32) -> *const c_void = std::mem::transmute(WORDS.load(Relaxed));
    let open: unsafe extern "system" fn(*mut Job, *const u8, *const c_void) -> *mut Job = std::mem::transmute(BOX.load(Relaxed));
    let then: unsafe extern "system" fn(*const Job, *mut Job, *const Job) -> *mut Job = std::mem::transmute(THEN.load(Relaxed));
    let (mut text, mut ours, mut theirs) = (Room([0; 0x40]), std::ptr::null_mut(), std::ptr::null_mut());
    notice(step, &mut theirs);
    open(&mut ours, *(menu.add(0x30) as *const *const u8), words(&mut text, TEXT));      // the box copies the text
    then(&ours, out, &theirs);
    if let Some(d) = folder() { let _ = std::fs::write(d.join(SEEN), "The welcome message was shown. Delete this file to see it again.\n"); }
    for job in [ours, theirs] { if !job.is_null() { (*(job.add(8) as *const AtomicI32)).fetch_sub(1, Relaxed); } }        // `out` holds them now
    out
}

/// `show`: our message is wanted. `ask`: where the notice step reads its text. `then`: the game's function that runs one job, then another. `code`: the game's code.
pub unsafe fn install(show: bool, ask: *mut u8, then: usize, code: &[(*mut u8, usize)]) -> bool {
    let own = ask as usize - 0x14C; if *(own as *const [u8; 6]) != [0x48, 0x8B, 0xC4, 0x55, 0x57, 0x41] { return false }
    let call = |o: usize| (*ask.add(o) == 0xE8).then(|| crate::target(ask.add(o + 1)));
    let (Some(words), Some(open)) = (call(0x9), call(0x1E)) else { return false };
    let Some(at) = code.iter().find_map(|&(p, n)| (0..n - 5).map(|o| p.add(o)).find(|p| **p == 0xE8 && crate::target(p.add(1)) == own)) else { return false };
    DONE.store(!show, Relaxed); NOTICE.store(own, Relaxed); WORDS.store(words, Relaxed); BOX.store(open, Relaxed); THEN.store(then, Relaxed);
    crate::divert(at, &crate::leap(greet as *const () as usize))
}
