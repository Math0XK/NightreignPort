//! Nightreign's display: animates the elements grafted by tools/hud.py ("NF") with the values sent by the script.
//! The game draws its display in FrontEndView; we run right after it, on the same thread, with its own functions.
use super::*;
use std::collections::HashMap;

/// Values sent by the script (env 9530): see NF.hud in nightfarer.lua.
pub static SHOWN: [AtomicI32; 20] = [const { AtomicI32::new(0) }; 20];
static LAST: Mutex<Option<Instant>> = Mutex::new(None);
static OWN: AtomicUsize = AtomicUsize::new(0);
static BENCH: AtomicUsize = AtomicUsize::new(0);
static UP: AtomicUsize = AtomicUsize::new(0);
static BOARD: Mutex<Option<(Memory, Instant, u32)>> = Mutex::new(None);
static FIND: AtomicUsize = AtomicUsize::new(0);
static FREE: AtomicUsize = AtomicUsize::new(0);
static SHOW: AtomicUsize = AtomicUsize::new(0);
static WORDS: AtomicUsize = AtomicUsize::new(0);
static KEYS: AtomicUsize = AtomicUsize::new(0);
static MENUS: AtomicUsize = AtomicUsize::new(0);
static CAMERA: AtomicUsize = AtomicUsize::new(0);
static BURSTS: Mutex<Vec<(usize, [f32; 3], Instant)>> = Mutex::new(vec![]);
static MEMORY: Mutex<Option<Memory>> = Mutex::new(None);

/// Marks shown at the same time ("Mark_0" and following, in tools/hud.py).
const BRANDS: usize = 4;
/// Analyse dials ("Dial_0" and following).
const DIALS: usize = 8;
/// Gauges of downed allies ("Ally_0" and following).
const ALLIES: usize = 4;
/// Communion's symbols on the linked enemies ("Bond_0" and following).
const BONDS: usize = 8;
/// One dial: whose, since when, since when it is leaving, filled since, captured since, size (0 near to 2 far), last thing known.
#[derive(Clone, Copy)]
struct Dial { who: usize, born: Instant, left: Option<Instant>, full: Option<Instant>, caught: Option<Instant>, size: usize, last: powers::Seen }
struct Memory { root: usize, values: HashMap<String, i32>, flash: Option<Instant>, ready: bool, ring: Option<(bool, Instant)>, brands: [Option<(usize, Instant)>; BRANDS], lens: Option<(bool, Instant)>, dials: [Option<Dial>; DIALS] }

impl Memory { fn new(root: usize) -> Self { Memory { root, values: HashMap::new(), flash: None, ready: false, ring: None, brands: [None; BRANDS], lens: None, dials: [None; DIALS] } } }

pub fn set(slot: i32, value: i32) -> i32 {
    let Some(s) = SHOWN.get(slot as usize) else { return 0 }; s.store(value, Relaxed);
    if slot == 0 { if let Ok(mut l) = LAST.lock() { *l = Some(Instant::now()) } }
    1
}
fn get(slot: usize) -> i32 { SHOWN[slot].load(Relaxed) }

/// A mark just broke there.
pub fn burst(who: usize, at: [f32; 3]) { if let Ok(mut b) = BURSTS.lock() { b.push((who, at, Instant::now())) } }

/// Position of a point of the world on the 1920 x 1080 screen, if it is in front of the camera. The latter: three axes and its position at +0x10,
/// vertical field of view at +0x50, width over height at +0x54.
unsafe fn project(at: [f32; 3]) -> Option<(f64, f64)> { aim(at).filter(|(x, y)| (x - 960.0).abs() < 1056.0 && (y - 540.0).abs() < 594.0) }
/// The same, even beyond the edges of the screen.
pub unsafe fn aim(at: [f32; 3]) -> Option<(f64, f64)> {
    let all = *(CAMERA.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    let camera = *(all.add(8) as *const *const u8); if camera.is_null() { return None }
    let m = (camera.add(0x10) as *const [[f32; 4]; 4]).read_unaligned(); let [angle, wide] = (camera.add(0x50) as *const [f32; 2]).read_unaligned();
    let [x, y, z] = [0, 1, 2].map(|k| (0..3).map(|n| (at[n] - m[3][n]) * m[k][n]).sum::<f32>());
    if z < 0.1 || !(0.05..3.0).contains(&angle) { return None }
    let half = z * (angle / 2.0).tan(); let (x, y) = (x / (half * wide), y / half);
    Some((960.0 + 960.0 * x as f64, 540.0 - 540.0 * y as f64))
}

/// Where the camera is, and the way it looks.
pub unsafe fn gaze() -> Option<([f32; 3], [f32; 3])> {
    let all = *(CAMERA.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    let camera = *(all.add(8) as *const *const u8); if camera.is_null() { return None }
    let m = (camera.add(0x10) as *const [[f32; 4]; 4]).read_unaligned(); Some(([m[3][0], m[3][1], m[3][2]], [m[2][0], m[2][1], m[2][2]]))
}

/// Pixels per meter at that point of the world, on the 1920 x 1080 screen.
unsafe fn scale(at: [f32; 3]) -> Option<f64> { let (a, b) = (aim(at)?, aim([at[0], at[1] + 0.5, at[2]])?); Some(2.0 * (a.0 - b.0).hypot(a.1 - b.1)).filter(|s| *s > 1.0) }

/// Horizontal direction the camera looks in.
pub unsafe fn heading() -> Option<(f32, f32)> {
    let all = *(CAMERA.load(Relaxed) as *const *const u8).as_ref()?; if all.is_null() { return None }
    let camera = *(all.add(8) as *const *const u8); if camera.is_null() { return None }
    let m = (camera.add(0x10) as *const [[f32; 4]; 4]).read_unaligned(); let long = m[2][0].hypot(m[2][2]); (long > 0.1).then(|| (m[2][0] / long, m[2][2] / long))
}

/// Screen element, found by its path; `use_it` receives its value: operation table at +0x18, kind at +0x20, object at +0x28.
unsafe fn with<R>(screen: *mut u8, path: &str, use_it: impl FnOnce(*mut u8) -> R) -> Option<R> {
    type Find = unsafe extern "system" fn(*mut u8, *mut u8, *const u8, usize) -> *mut u8;
    let mut place = [0u128; 8]; let name = format!("{path}\0");
    let out = std::mem::transmute::<usize, Find>(FIND.load(Relaxed))(screen, place.as_mut_ptr() as *mut u8, name.as_ptr(), 0);
    let value = out.add(0x28); let kind = (value.add(0x20) as *const u32).read_unaligned() & 0x8F;
    let r = (kind == 10).then(|| use_it(value));                                        // 10: animated element
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8)>(FREE.load(Relaxed))(value); r
}
/// The element that contains `screen`, lent to `use_it` while it is needed.
unsafe fn above(screen: *mut u8, use_it: impl FnOnce(*mut u8)) {
    let up = UP.load(Relaxed); if up == 0 { return }
    let mut place = [0u128; 8]; let out = std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8) -> *mut u8>(up)(screen, place.as_mut_ptr() as *mut u8);
    use_it(out); std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8)>(FREE.load(Relaxed))(out.add(0x28));
}
unsafe fn operation(value: *mut u8, k: usize) -> (usize, *mut u8, *mut u8) {
    let table = *(value.add(0x18) as *const *mut u8); (*((*(table as *const *mut u8)).add(k) as *const usize), table, *(value.add(0x28) as *const *mut u8))
}

/// Replaces the key codes of a text with their images, according to the device and keys chosen by the player; `f` receives the result.
unsafe fn keyed<T>(source: *const u16, f: impl FnOnce(*const u16) -> T) -> T {
    let from = [source as usize, 0]; let mut ready = [0usize; 8]; let mut shown = source;
    if KEYS.load(Relaxed) != 0 {
        std::mem::transmute::<usize, unsafe extern "system" fn(*const usize, *mut usize) -> *mut usize>(KEYS.load(Relaxed))(from.as_ptr(), ready.as_mut_ptr());
        shown = if ready[5] >= 8 { ready[2] as *const u16 } else { ready.as_ptr().add(2) as *const u16 };       // string: allocator, text or address, length, room
    }
    let r = f(shown);
    if ready[5] >= 8 { let free = *((*(ready[1] as *const usize) + 0x68) as *const usize); std::mem::transmute::<usize, unsafe extern "system" fn(usize, usize)>(free)(ready[1], ready[2]) }
    r
}
/// Image of key number `n` in the game texts.
pub unsafe fn icon(n: i32) -> String {
    let code: Vec<u16> = format!("<?keyicon@{n}?>\0").encode_utf16().collect();
    keyed(code.as_ptr(), |t| { let n = (0..512).take_while(|k| *t.add(*k) != 0).count(); String::from_utf16_lossy(std::slice::from_raw_parts(t, n)) })
}

/// Changes the position of an element: the game's display record, doubles (x, y, angle, width and height in hundredths, opacity), and at
/// +0xD4 the fields to take into account, one bit each.
unsafe fn arrange(value: *mut u8, card: &[f64], fields: u16) {
    #[repr(align(16))] struct Card([u8; 0x100]);
    let mut c = Card([0; 0x100]); let d = c.0.as_mut_ptr(); for (k, x) in card.iter().enumerate() { *(d as *mut f64).add(k) = *x } *(d.add(0xD4) as *mut u16) = fields;
    let (f, table, object) = operation(value, 0xE0); std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, *const u8) -> bool>(f)(table, object, d);
}

struct Pen<'a> { screen: *mut u8, memory: &'a mut Memory }
impl Pen<'_> {
    fn changed(&mut self, kind: char, path: &str, value: i32) -> bool { self.memory.values.insert(format!("{kind}{path}"), value) != Some(value) }
    unsafe fn visible(&mut self, path: &str, on: bool) {
        if self.changed('v', path, on as i32) { with(self.screen, path, |v| std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, bool) -> usize>(SHOW.load(Relaxed))(v, on)); }
    }
    /// Goes to frame `n` (the first is 1) and stops there, or plays on from it.
    unsafe fn frame(&mut self, path: &str, n: i32) { if self.changed('f', path, n) { self.go(path, n, true) } }
    unsafe fn go(&mut self, path: &str, n: i32, stop: bool) {
        with(self.screen, path, |v| { let (f, table, object) = operation(v, 0x148);
            std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, u32, bool) -> bool>(f)(table, object, n as u32, stop) });
    }
    unsafe fn place(&mut self, path: &str, at: (f64, f64)) { with(self.screen, path, |v| arrange(v, &[at.0, at.1], 3)); }
    /// Ironeye's marks: a red cross on the target, which darkens with the damage, blinks when about to fade, and shatters.
    unsafe fn brands(&mut self, shown: bool) {
        let mut seen: Vec<_> = if shown { brands().into_iter().map(|(who, at, part, left)| (who, at, part, left, None)).collect() } else { vec![] };
        if let Ok(mut b) = BURSTS.lock() {
            b.retain(|x| x.2.elapsed().as_secs_f32() < 1.25);
            if shown { for x in b.iter() { seen.retain(|s| s.0 != x.0); seen.push((x.0, x.1, 1.0, 9.0, Some(x.2))) } }
        }
        for slot in self.memory.brands.iter_mut() { if slot.is_some_and(|b| !seen.iter().any(|s| s.0 == b.0)) { *slot = None } }
        for s in &seen {
            if self.memory.brands.iter().flatten().any(|b| b.0 == s.0) { continue }
            if let Some(free) = self.memory.brands.iter_mut().find(|b| b.is_none()) { *free = Some((s.0, Instant::now())) }
        }
        for k in 0..BRANDS {
            let own = format!("NF/Mark_{k}"); let slot = self.memory.brands[k];
            let Some((s, at, born)) = slot.and_then(|b| { let s = seen.iter().find(|s| s.0 == b.0)?; Some((s, project(s.1)?, b.1)) }) else { self.visible(&own, false); continue };
            self.place(&own, at); self.visible(&own, true); self.frame(&own, (2 + (born.elapsed().as_secs_f32() * 30.0) as i32).min(9));
            let blink = format!("{own}/Fade"); let ending = s.3 < 4.0;
            if ending { self.frame(&blink, 2 + (s.3 * 30.0) as i32 % 27) } else { self.frame(&blink, 1) }
            self.frame(&format!("{own}/Fade/Blink"), 1 + (s.2 * 60.0) as i32);
            let pieces = format!("{own}/Fade/Blink/Frame");
            match s.4 { Some(t) => self.frame(&pieces, (2 + (t.elapsed().as_secs_f32() * 30.0) as i32).min(40)), None => self.frame(&pieces, 1) }
        }
    }
    /// The Analyse lens and its dials, as Nightreign's code draws them: a dial keeps its place as long as its bearer is followed, stays within the screen, is
    /// larger from up close, brighter at each tier, dimmed out of the lens. Allies only get a blue ring.
    unsafe fn dials(&mut self, shown: bool) {
        let step = |t: Instant| (t.elapsed().as_secs_f32() * 30.0) as i32; let now = Instant::now(); let view = if shown { powers::lens() } else { None };
        match self.memory.lens { Some((on, _)) if on == view.is_some() => {} None if view.is_none() => {} _ => self.memory.lens = Some((view.is_some(), now)) }
        let n = match self.memory.lens { Some((true, t)) => (2 + step(t)).min(9), Some((false, t)) if step(t) < 8 => 10 + step(t), _ => 0 };
        self.visible("NF/Lens", n > 0); if n > 0 { self.frame("NF/Lens", n) }
        let guide = shown && view.is_some() && n < 10;
        for k in 0..3 { let line = format!("NF/Guide_{k}"); self.visible(&line, guide); if guide { self.frame(&line, 9); self.frame(&format!("{line}/Line_0/Text_0"), 1); self.text(&format!("{line}/Line_0/Text_0/Text/Text"), 274004 + k) } }
        let mut seen = view.unwrap_or_default(); seen.sort_by(|a, b| b.full.unwrap_or(-1.0).total_cmp(&a.full.unwrap_or(-1.0)).then(a.far.total_cmp(&b.far)));
        for slot in self.memory.dials.iter_mut() {
            let Some(d) = slot else { continue };
            match seen.iter().position(|s| s.who == d.who) {
                Some(k) => { d.last = seen.remove(k); if d.left.take().is_some() { d.born = now } }
                None => { let t = *d.left.get_or_insert(now); if !shown || step(t) >= 8 { *slot = None } }
            }
        }
        for s in seen { if let Some(free) = self.memory.dials.iter_mut().find(|d| d.is_none()) {
            *free = Some(Dial { who: s.who, born: now, left: None, full: None, caught: None, size: (s.far >= 12.0) as usize + (s.far >= 20.0) as usize, last: s }) } }
        for k in 0..DIALS {
            let own = format!("NF/Dial_{k}"); let Some(mut d) = self.memory.dials[k] else { self.visible(&own, false); continue }; let (far, full) = (d.last.far.powi(2), d.last.full.unwrap_or(0.0));
            // Nightreign's limits, 12 and 20 meters, and its margin: a dial does not change size back and forth
            let edge = |at: f32, from: usize| at * at + if d.size < from { 25.0 } else { 0.0 }; d.size = (far >= edge(12.0, 1)) as usize + (far >= edge(20.0, 2)) as usize;
            d.full = if full >= 0.999 { d.full.or(Some(now)) } else { None }; d.caught = if d.last.caught { d.caught.or(Some(now)) } else { None }; self.memory.dials[k] = Some(d);
            let Some((x, y)) = aim(d.last.at) else { self.visible(&own, false); continue };
            if step(d.born) < 3 { let (whole, inside) = (format!("v{own}"), format!("{own}/")); self.memory.values.retain(|k, _| *k == whole || !k.contains(&inside)) }      // its content may have just been created again
            self.place(&own, (x.clamp(130.0, 1790.0), y.clamp(175.0, 990.0))); self.visible(&own, true);
            self.frame(&own, match d.left { Some(t) => (10 + step(t)).min(17), None => (2 + step(d.born)).min(9) });
            for n in 0..3 { self.visible(&format!("{own}/Fade/State_{n}"), n == d.size) }
            let part = format!("{own}/Fade/State_{}", d.size); let foe = d.last.full.is_some(); self.visible(&format!("{part}/State_1"), !foe); self.visible(&format!("{part}/State_0"), foe); if !foe { continue }
            self.frame(&format!("{part}/State_0"), d.caught.map_or(1, |t| (2 + step(t)).min(11)));
            // each part of the dial has one frame per tier: left alone, it would play them in a loop
            let item = format!("{part}/State_0/Item"); self.frame(&item, 1); let gauge = format!("{item}/Gauge"); self.frame(&gauge, 1 + (full * 1999.0) as i32);
            for bright in ["Gauge_0", "Gauge_1", "Arrow/Arrow"] { self.frame(&format!("{gauge}/{bright}"), powers::tier(full)) }
            let dim = d.last.lit || d.caught.is_some(); if self.changed('a', &gauge, dim as i32) { with(self.screen, &gauge, |v| arrange(v, &[0.0, 0.0, 0.0, 0.0, 0.0, if dim { 100.0 } else { 60.0 }], 0x20)); }
            let charge = format!("{item}/Charge"); self.visible(&charge, d.full.is_some()); if let Some(t) = d.full { self.frame(&charge, (2 + step(t)).min(20)) }
        }
    }
    /// Communion: Nightreign shows this icon under the health bar of a linked enemy, which Elden Ring never does. Here it stands at the enemy's chest, where
    /// the lock-on looks: Nightreign's orb hides in the body of a large one, or floats out of sight at its head.
    unsafe fn bonds(&mut self, shown: bool) {
        let mut seen: Vec<_> = if shown { bonds().into_iter().filter_map(|b| project(b.1)).collect() } else { vec![] };
        seen.sort_by(|a, b| (a.0 - 960.0).abs().total_cmp(&(b.0 - 960.0).abs())); seen.truncate(BONDS);
        for k in 0..BONDS {
            let own = format!("NF/Bond_{k}");
            match seen.get(k) { Some((x, y)) => { self.place(&own, (x - 24.0, y - 24.0)); self.visible(&own, true) } None => { self.memory.values.remove(&format!("v{own}")); self.visible(&own, false) } }
        }
    }
    /// Gauge of a downed hero: three dark sectors, one filled per fall, larger each time, and a ring that shrinks with the time left (`left`,
    /// thousandths; above 1000 there is no limit, during a boss fight, and no ring).
    /// Its parts are told their state every time: shown again, their content is created anew, and left alone it plays all its frames in a loop.
    unsafe fn rescue(&mut self, own: &str, need: i32, left: i32) {
        let inside = format!("{own}/"); self.memory.values.retain(|k, _| !k.contains(&inside));
        self.visible(&format!("{own}/_/State_1"), false); let ring = format!("{own}/_/State_0/CircleGauge"); self.visible(&ring, left <= 1000); if left <= 1000 { self.frame(&ring, 1 + 1999 * left.max(0) / 1000) }
        for k in 0..3 {
            let own = format!("{own}/RescuePointGauge"); let (from, to) = (rescue::TOTAL[k as usize], rescue::TOTAL[k as usize + 1]); let part = ((need as f32 - from) / (to - from)).clamp(0.0, 1.0);
            self.visible(&format!("{own}/Base_{k}"), true); self.visible(&format!("{own}/Item_{k}"), part > 0.0); self.frame(&format!("{own}/Item_{k}/Current"), 1 + (99.0 * part) as i32);
        }
    }
    /// The same above each downed ally, kept within the screen: everyone knows whom to help, and how much is left.
    unsafe fn allies(&mut self, shown: bool) {
        let seen = if shown { rescue::shown() } else { vec![] };
        for k in 0..ALLIES {
            let own = format!("NF/Ally_{k}"); let spot = seen.get(k).and_then(|a| Some((a, aim([a.1[0], a.1[1] + 1.4, a.1[2]])?)));
            let Some((&(_, _, _, need, left), (x, y))) = spot else {
                // in the file it is visible, in the corner of the screen: hidden every time, should the display have been created anew
                self.memory.values.remove(&format!("v{own}")); self.visible(&own, false); continue
            };
            self.visible(&own, true); self.place(&own, (x.clamp(80.0, 1840.0) - 40.0, y.clamp(90.0, 940.0) - 40.0)); self.rescue(&own, need, (1000.0 * left) as i32);
        }
    }
    /// Text `id` in the game's language, stored by classes.py with the names of the ashes. Key codes become images in it.
    unsafe fn text(&mut self, path: &str, id: i32) {
        if WORDS.load(Relaxed) == 0 || !self.changed('t', path, id) { return }
        let words = std::mem::transmute::<usize, unsafe extern "system" fn(*const i32) -> *const u16>(WORDS.load(Relaxed))(&id); if words.is_null() { return }
        type Find = unsafe extern "system" fn(*mut u8, *mut u8, *const u8, usize) -> *mut u8;
        let mut place = [0u128; 8]; let name = format!("{path}\0");
        let out = std::mem::transmute::<usize, Find>(FIND.load(Relaxed))(self.screen, place.as_mut_ptr() as *mut u8, name.as_ptr(), 0); let v = out.add(0x28);
        keyed(words, |shown| if (v.add(0x20) as *const u32).read_unaligned() & 0x8F >= 6 {
            let (f, table, object) = operation(v, 0x128);
            std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, *const u16, bool) -> bool>(f)(table, object, shown, true);
        });
        std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8)>(FREE.load(Relaxed))(v);
    }
    /// A spirit's health bar: full at frame 1, empty at frame 100. The delayed bars follow at once.
    unsafe fn life(&mut self, path: &str, life: i32, callable: bool) {
        let n = 1 + (1000 - life.clamp(0, 1000)) * 99 / 1000;
        for part in ["Current", "Delay", "Loss/Bar"] { self.go(&format!("{path}/{part}"), n, true) }
        self.go(&format!("{path}/Current/State"), if callable { 1 } else { 2 }, true);
    }
}

unsafe fn draw(screen: *mut u8, m: &mut Memory) {
    let fresh = LAST.lock().ok().and_then(|l| *l).is_some_and(|t| t.elapsed().as_secs_f32() < 1.0);
    let hero = if fresh && VALUES[5].load(Relaxed) != 0 { get(0) } else { 0 };
    let menus = MENUS.load(Relaxed) as *const *const u8; let menus = if menus.is_null() { menus as *const u8 } else { *menus };
    let hero = if !menus.is_null() && *menus.add(0x1C) != 0 { 0 } else { hero };              // a menu is open: leave it the screen
    if get(12) == 0 { m.values.retain(|k, _| !k.starts_with('t')) }                          // the controller may have changed: read the keys again
    let ready = get(1) >= 1000; let flash = hero != 0 && ready && !m.ready && !m.values.is_empty(); m.ready = ready;
    if flash { m.flash = Some(Instant::now()) }
    let mut p = Pen { screen, memory: m };
    p.brands(hero != 0); p.dials(hero == 9); p.allies(hero != 0); p.bonds(hero != 0);
    // the claw shot being aimed: Nightreign's three points around the enemy the chain would reach
    let prey = if hero == 1 && get(19) == 1 { allies::sighted().and_then(|c| chest(c)).and_then(|at| project(at)) } else { None };
    p.visible("NF/Hook", prey.is_some()); if let Some(at) = prey { p.place("NF/Hook", at) }
    // no enemy: the place it would grip, or red if there is none. Nightreign's picture is 124 pixels per meter
    let spot = if hero == 1 && get(19) > 1 { allies::spotted().and_then(|at| Some((project(at)?, scale(at)? / 124.0))) } else { None };
    p.visible("NF/Claw", spot.is_some());
    if let Some((at, big)) = spot { p.frame("NF/Claw", get(19) - 1); let big = 100.0 * big.clamp(0.3, 1.5); with(p.screen, "NF/Claw", |v| arrange(v, &[at.0, at.1, 0.0, big, big], 0x1B)); }
    // ultimate art
    p.visible("NF/Ult", hero != 0); p.visible("NF/Skill", hero != 0 && hero != 7); p.visible("NF/Mix", hero == 7);
    p.visible("PlayerHUD/ItemPanel", hero != 6 || get(12) == 0);                            // lyre in hand: the spirits' names take the place of the items
    if hero == 6 { p.memory.values.remove("vBuddy"); }                                       // Elden Ring's nameless bar, which it turns on by itself: the family's bars replace it
    p.visible("Buddy", hero != 6);
    p.visible("NF/Family", hero == 6 && get(12) == 0); p.visible("NF/Stance", hero == 6 && get(12) != 0); p.visible("NF/Rescue", hero != 0 && get(13) != 0);
    // elemental trace on the locked enemy: Nightreign's reticle, played as in Nightreign (30 frames per second)
    let (trace, ring) = (if hero == 7 { get(18) } else { 0 }, "LockOn/NF_Element");
    match p.memory.ring { Some((on, _)) if on == (trace > 0) => {} None if trace <= 0 => {} _ => p.memory.ring = Some((trace > 0, Instant::now())) }
    let step = p.memory.ring.map_or(0, |(_, t)| (t.elapsed().as_secs_f32() * 30.0) as i32);
    let n = match p.memory.ring { Some((true, _)) => (2 + step).min(30), Some((false, _)) if step < 3 => 43 + step, _ => 0 };
    p.visible(ring, n > 0); if n > 0 { p.frame(ring, n) } if trace > 0 { p.frame(&format!("{ring}/Fade"), trace) }
    if hero == 0 { return }
    let linked = get(15) != 0;
    for (part, value, icon) in [("Ult", get(2), if linked { 11 } else { hero }), ("Skill", get(1), hero)] {
        let own = format!("NF/{part}/Fade"); let gauge = format!("{own}/Grayout/_/Gauge");
        p.frame(&own, 1); p.frame(&format!("{own}/Grayout"), 1); p.visible(&format!("{own}/Grayout/Stack"), false);
        p.frame(&format!("{gauge}/Gauge"), 2000 - 1999 * value.clamp(0, 1000) / 1000);
        p.frame(&format!("{gauge}/Gauge/ItemIcon/IconImage"), icon);
    }
    p.visible("NF/Ult/Fade/Grayout/_/Gauge/Charge", get(2) >= 1000); p.visible("NF/Ult/Fade/Grayout/_/Gauge/ResonanceCharge", linked);
    p.visible("NF/Skill/Fade/Grayout/_/Gauge/Charge", false); p.visible("NF/Skill/Fade/Grayout/_/Gauge/Enhanced", false);
    let burst = "NF/Skill/Fade/Grayout/_/Gauge/ChargeFinishAnim";
    if flash { p.go(burst, 2, false) }
    let on = p.memory.flash.is_some_and(|t| t.elapsed().as_secs_f32() < 0.75); p.visible(burst, on);
    if hero == 7 {
        // its content is created anew whenever the display comes back (menu, travel), and would then play every cocktail: told every time, like the spirits
        p.memory.values.retain(|k, _| !k.contains("NF/Mix/")); p.frame("NF/Mix/Fade", 1); let e = [get(4), get(5), get(6)]; let full = e.iter().all(|x| *x > 0);
        for (k, x) in e.iter().enumerate() { let at = format!("NF/Mix/Fade/_/Item_{k}"); p.visible(&at, *x > 0); if *x > 0 { p.frame(&at, *x) } }
        p.visible("NF/Mix/Fade/_/Charge", full); p.visible("NF/Mix/Fade/_/AllDifferentElement", full && e[0] != e[1] && e[1] != e[2] && e[0] != e[2]);
        p.frame("NF/Mix/Fade/_/Icon/ItemIcon/IconImage", 1 + get(7));
    }
    if hero == 6 {
        for k in 0..3 {
            let callable = get(16) >> k & 1 != 0; let shade = if callable { 1 } else { 2 };
            // turning a spirit's box grey, or back, creates its content anew: portrait and bar would then play all their frames, showing one
            // spirit after another. So they are told their frame every time, not only when it changes
            let large = get(12) != 0; let at = format!("NF/{}/Item_{k}", if large { "Stance" } else { "Family" });
            if large { p.frame(&format!("{at}/Name"), shade); p.text(&format!("{at}/Name/_/Text"), 274000 + k) } else { p.frame(&at, shade) }
            p.frame(&format!("{at}/Icon"), shade); p.go(&format!("{at}/Icon/_/IconImage"), k + 1, true); p.life(&format!("{at}/HP"), get(9 + k as usize), callable);
        }
        p.visible("NF/Stance/Unsummon", get(8) != 0); p.text("NF/Stance/Unsummon/KeyGuide/Text", 274003);
    }
    if get(13) != 0 {
        p.rescue("NF/Rescue", get(13), get(14));
    }
}

unsafe extern "system" fn update(view: *mut u8, time: f32) {
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, f32)>(OWN.load(Relaxed))(view, time);
    let screen = view.add(0xA38);
    let Some(root) = with(screen, "NF", |v| *(v.add(0x28) as *const usize)) else { return };          // original screen: nothing to animate
    let Ok(mut memory) = MEMORY.try_lock() else { return };
    // after a loading, the new display may take the very place of the old one: a pause gives it away. Otherwise its parts, thought to be hidden already, would all show
    static DRAWN: Mutex<Option<Instant>> = Mutex::new(None);
    let paused = DRAWN.lock().ok().and_then(|mut d| d.replace(Instant::now())).map_or(true, |t| t.elapsed().as_secs_f32() > 0.4);
    if paused || memory.as_ref().map_or(true, |m| m.root != root) { *memory = Some(Memory::new(root)) }
    draw(screen, memory.as_mut().unwrap());
}

/// Equipment screen: one more row for the relics of the grail (tools/charms.py), between the worn talismans and the items.
/// The grid tightens to make room for it. Without the grail, nothing moves.
const TIGHT: f64 = 0.875;
const STEP: f64 = 126.1;
unsafe extern "system" fn bench(view: *mut u8, time: f32, more: *mut u8) {
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, f32, *mut u8)>(BENCH.load(Relaxed))(view, time, more);
    let front = view.add(0x1200); let Ok(mut board) = BOARD.try_lock() else { return };
    let Some(root) = with(front, "NF", |v| *(v.add(0x28) as *const usize)) else { return };
    let (mut memory, age) = match board.take() { Some((m, last, n)) if m.root == root && last.elapsed().as_secs_f32() < 0.25 => (m, n + 1), _ => (Memory::new(root), 0) };
    if age < 20 { memory.values.clear() }                                                  // the elements of a frame only exist at the next one
    if VALUES[9].load(Relaxed) != 0 { grail::sort() }
    let shown = relics::shown(); let room = shown.as_ref().map_or(0, |s| s.room); let (own, below) = if VALUES[9].load(Relaxed) != 0 { grail::steer(view, room) } else { (4, false) };
    let on = shown.is_some(); let tight = [-33.0, -43.75, 0.0, 100.0 * TIGHT, 100.0 * TIGHT];
    if age < 20 { above(front, |all| {
        with(all, "BackItemList/NF", |v| { let (f, table, object) = operation(v, 0x148);
            std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, u32, bool) -> bool>(f)(table, object, if on { room as u32 + 2 } else { 1 }, true) });
        if on {
            for list in ["BackItemList", "ItemList"] { with(all, list, |v| arrange(v, &tight, 0x1B)); } with(all, "BackItemList/NF_Low", |v| arrange(v, &[0.0, STEP], 3));
            for k in own..4 { with(all, &format!("BackItemList/Item_3_{k}"), |v| std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, bool) -> usize>(SHOW.load(Relaxed))(v, false)); }
        }
    }) }
    let mut p = Pen { screen: front, memory: &mut memory }; if p.changed('g', "", on as i32) { p.go("NF", if on { 3 } else { 1 }, true) }
    if let Some(row) = shown {
        const COLUMNS: [f64; 5] = [-204.35, -84.7, 34.95, 154.6, 274.35]; const TOP: f64 = 212.4;
        if age < 20 { for line in [4, 5] { for k in 0..5 { p.place(&format!("Item_{line}_{k}"), (COLUMNS[k], TOP + STEP * (line - 3) as f64)) } } }
        // the cells of the talismans are on one row or the other (grail.rs): images stand in for them on the row they left
        if p.changed('b', "", below as i32) || age < 20 {
            for k in 0..4 { p.place(&format!("Item_3_{k}"), if below { (COLUMNS[(k + 1).min(4)], TOP) } else { (COLUMNS[k], TOP - STEP) }) }
        }
        for k in 0..4 { p.frame(&format!("NF/Worn_{k}"), if below { row.worn[k].map_or(1, |n| n + 2) } else { 1 }) }
        for k in 0..3 {
            let own = format!("NF/Slot_{k}"); let (n, works) = row.kept[k].filter(|_| !below).map_or((1, true), |c| (c.0 + 2, c.1)); p.frame(&own, n);
            if p.changed('a', &own, works as i32) { with(front, &own, |v| arrange(v, &[0.0, 0.0, 0.0, 0.0, 0.0, if works { 100.0 } else { 35.0 }], 0x20)); }
        }
    }
    *board = Some((memory, Instant::now(), age.min(1000)));
}

/// Steps into FrontEndView's address table; no game function is modified.
pub unsafe fn install(base: *mut u8, code: &[(*mut u8, usize)]) -> String {
    let own = find(code, "40 53 48 83 EC 30 0F 29 74 24 20 48 8B D9 0F 28 F1 E8 ?? ?? ?? ?? 83 CA FF 48 8D 48 10 E8 ?? ?? ?? ?? 48 8D 8B 38 0A 00 00 0F 28 CE E8");
    let parts = find(code, "49 8B CE E8 ?? ?? ?? ?? 90 49 8D 8E C8 79 00 00 48 8B D0 E8 ?? ?? ?? ?? 90 48 8D 4D F8 E8");
    let show = find(code, "48 89 5C 24 10 48 89 7C 24 18 55 48 8D 6C 24 F0 48 81 EC 10 01 00 00 48 8B 05 ?? ?? ?? ?? 48 33 C4 48 89 45 00 8B 41 20 0F B6 FA 25 8F 00 00 00 48 8B D9 3C 0A");
    let words = find(code, "48 89 5C 24 08 57 48 83 EC 20 8B DA 44 8B CA 33 D2 48 8B F9 44 8D 42 2E E8");
    let (Some(own), Some(parts), Some(show)) = (own, parts, show) else { return format!("display: not found {own:?} {parts:?} {show:?}\n") };
    OWN.store(own as usize, Relaxed); FIND.store(target(parts.add(4)), Relaxed); FREE.store(target(parts.add(30)), Relaxed); SHOW.store(show as usize, Relaxed);
    // text reader: the small function that takes a number and jumps (E9) to this one with the game's text store
    if let Some(words) = words { for &(at, size) in code { for i in 0x30..size.saturating_sub(5) {
        let j = at.add(i); if *j != 0xE9 || target(j.add(1)) != words as usize { continue }
        if std::slice::from_raw_parts(j.sub(7), 7) == [0x8B, 0x13, 0x48, 0x83, 0xC4, 0x20, 0x5B] {
            let head = (8..0x60).map(|k| j.sub(k)).find(|h| std::slice::from_raw_parts(*h, 9) == [0x40, 0x53, 0x48, 0x83, 0xEC, 0x20, 0x48, 0x8B, 0xD9]);
            if let Some(h) = head { WORDS.store(h as usize, Relaxed) }
        }
    } } }
    if let Some(p) = find(code, "40 55 56 57 48 83 EC 70 48 C7 44 24 28 FE FF FF FF 48 89 9C 24 A0 00 00 00 48 8B 05 ?? ?? ?? ?? 48 33 C4 48 89 44 24 68 48 8B F2 48 8B F9 48 89 54 24 30 33 ED 89 6C 24 20 E8") { KEYS.store(p as usize, Relaxed) }
    if let Some(p) = find(code, "48 85 D2 0F 84 C0 00 00 00 48 8B 05 ?? ?? ?? ?? 48 85 C0 75 2E 48 8D 0D ?? ?? ?? ?? E8 ?? ?? ?? ?? 4C 8B C8") { MENUS.store(target(p.add(12)), Relaxed) }
    // camera: the same code serves other game objects, only the offset of the last call tells it apart
    if let Some(p) = find(code, "48 8B 0D ?? ?? ?? ?? 48 8B D7 E8 ?? ?? ?? ?? 80 BB B4 00 00 00 00 74 08 48 8B CB E8 64 00 00 00") { CAMERA.store(target(p.add(3)), Relaxed) }
    let n = swap(base, own as usize, update as *const () as usize);
    // another window starts the same way: only the last address of the pattern tells them apart
    let equip = find(code, &format!("48 89 5C 24 10 48 89 74 24 18 48 89 7C 24 20 41 56 48 83 EC 30 4C 8B F1 0F 29 74 24 20 48 81 C1 38 0A 00 00 49 8B D8 0F 28 F1 E8{} 49 8D 8E 60 30 00 00", " ??".repeat(104)));
    let up = find(code, "48 8B C4 48 89 50 10 57 48 83 EC 70 48 C7 40 B0 FE FF FF FF 48 89 58 18 48 8B FA 48 8B D9 C7 40 A8 00 00 00 00 48 83 C1 28 48 8D 50 B8").map_or(0, |p| p as usize); UP.store(up, Relaxed);
    let n = n + 10 * equip.filter(|_| up != 0).map_or(0, |p| { BENCH.store(p as usize, Relaxed); swap(base, p as usize, bench as *const () as usize) });
    format!("display: {n} table, texts {:x}, keys {:x}, menus {:x}, camera {:x}\n", WORDS.load(Relaxed).wrapping_sub(base as usize), KEYS.load(Relaxed).wrapping_sub(base as usize), MENUS.load(Relaxed).wrapping_sub(base as usize), CAMERA.load(Relaxed).wrapping_sub(base as usize))
}
