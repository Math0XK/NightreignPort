//! The Restage phantoms: a spectral copy of each enemy hit goes through its last seconds again, where they happened, while the hits land again.
//! They are only there to be seen: the replayed damage is powers::echo's.
//!
//! Nightreign keeps the last three seconds of every character, then has a copy of it play them from the first hit on, at normal speed, between
//! two fades (PlayerCommonParam: look 370, fades of 0.55 s, effect 460801 at both ends). Elden Ring lacks that recorder but kept from its
//! development the means to spawn a character: so the DLL films the enemies itself, and hands the film to a copy, born at the first hit then
//! kept, hidden, for the next times. Solo only: with several players, nothing guarantees that an extra character on a single computer does not
//! disturb the shared session; the hits are then replayed without it. Humans (c0000) have none either: their equipment comes from elsewhere.
use super::*;
use allies::{apart, drift, foe, mark, moved, moves, place, session, team};
use std::time::Duration;

const MAKER: usize = 0x150;                                   // after the player, in the list of characters
const NURSERY: usize = 0x1E508 - 0x10FE8;                     // group of the characters born this way
pub const SWITCHES: usize = 0x538;                                // character switches: 0x8 no hit reaches it, 0x100 frozen (disabling it entirely, 0x1000, reloads its script at every return)
const OPACITY: usize = 0x24C;                                 // then its change per second
const REQUEST: usize = 0x18;                                  // move requested from the events module
const MEMORY: f32 = 3.0;
pub const FADE: f32 = 0.55;
const FAR: f32 = 30.0;                                        // enemies filmed around the Duchess (m)
const SAME: usize = 3;                                        // copies of the same enemy, at most
const MOST: usize = 6;                                        // copies kept at once
const SPARE: usize = 8;                                       // slots left to the game
const MIND: i32 = 1;                                          // no will of its own
const ENDS: i32 = 9700682;                                    // effect of its arrival and departure

#[derive(Clone)]
struct Frame { at: Instant, place: [f32; 3], turn: [f32; 4], base: [f32; 3] }
struct Film { name: u64, frames: Vec<Frame>, starts: Vec<(Instant, i32)>, last: (i32, f32), hurt: Option<Instant> }
/// `begun`: when the show started, for the instant `from` of the film; `until`: last hit.
struct Show { begun: Instant, from: Instant, until: Instant, frames: Vec<Frame>, starts: Vec<(Instant, i32)>, over: Option<Instant> }
struct Copy { chr: usize, name: u64, kind: (i32, i32), born: Instant, used: Instant, show: Option<Show> }
struct Stage { films: Vec<(usize, Film)>, copies: Vec<Copy>, asked: Option<(Instant, usize, (i32, i32))>, barren: Vec<(i32, i32)> }
static STAGE: Mutex<Stage> = Mutex::new(Stage { films: vec![], copies: vec![], asked: None, barren: vec![] });
static WHO: [AtomicUsize; MOST] = [const { AtomicUsize::new(0) }; MOST];

pub fn is(c: *mut u8) -> bool { !c.is_null() && WHO.iter().any(|w| w.load(Relaxed) == c as usize) }

unsafe fn maker() -> Option<*mut u8> {
    let world = *(WORLD.load(Relaxed) as *const *mut u8); let m = *(world.add(PLAYER.load(Relaxed) + MAKER) as *const *mut u8); if m.is_null() { return None }
    ((m.add(0xE0) as *const [f32; 4]).read_unaligned() == [1.0; 4]).then_some(m)                    // scale: the structure is the expected one
}
pub unsafe fn ready() -> bool { maker().is_some() }
/// Slots left for characters born this way: a slot taken is only freed at the next loading.
pub unsafe fn room() -> usize {
    let set = (*(WORLD.load(Relaxed) as *const *mut u8)).add(PLAYER.load(Relaxed) - NURSERY); let most = (set.add(0x10) as *const u32).read_unaligned() as usize;
    let list = *(set.add(0x18) as *const *const usize); if list.is_null() || most > 200 { return 0 } (0..most).filter(|k| *list.add(2 * k) == 0).count()
}
/// Spawns a character: model, place, [NpcParam, NpcThinkParam], CharaInitParam row, kind (0 creature, 1 like a player, hence equipped).
/// Returns the last one born, which `born` compares to recognize the new one.
pub unsafe fn create(model: &str, at: [f32; 3], who: [i32; 2], chara: i32, kind: u8) -> Option<usize> {
    let m = maker()?; let old = *(m.add(0x1B0) as *const usize); *m.add(0x178) = kind;
    (m.add(0xB0) as *mut [f32; 4]).write_unaligned([at[0], at[1] + 0.1, at[2], 0.0]); (m.add(0xF0) as *mut [i32; 4]).write_unaligned([who[0], who[1], 0, 0]);
    let mut name = [0u16; 0x20]; for (k, c) in model.encode_utf16().take(0x1F).enumerate() { name[k] = c } (m.add(0x100) as *mut [u16; 0x20]).write_unaligned(name);
    (m.add(0x17C) as *mut i32).write_unaligned(chara); m.add(0x44).write_volatile(1); Some(old)
}
pub unsafe fn born(old: usize) -> Option<usize> { let c = *(maker()?.add(0x1B0) as *const usize); (c != 0 && c != old).then_some(c) }
/// Dismisses it: the game unloads it.
pub unsafe fn dismiss(c: *mut u8) { *(c.add(SWITCHES) as *mut u32) |= 0x400 }
/// Places a copy; `seen`: present. It hurts nobody and nothing hurts it; when absent, it waits frozen and invisible, far above.
unsafe fn hold(c: *mut u8, at: Option<[f32; 3]>, turn: Option<[f32; 4]>, seen: bool, still: bool) {
    *c.add(0x6C) = 0; let f = c.add(0x1C5); *f = if seen { *f | 0x18 } else { *f & !0x08 | 0x10 };
    let fall = *((*(c.add(0x190) as *const *mut u8)).add(0x70) as *const *mut u8); if !fall.is_null() { *(fall.add(0x18) as *mut f32) = 0.0 }     // it did not fall from there
    let s = c.add(SWITCHES) as *mut u32; *s = if still { *s | 0x108 } else { *s & !0x100 | 0x8 };
    if let Some(h) = vitality(c) { *h = *h.add(1) }
    if let Some(b) = physics(c) { if let Some(p) = at { (b.add(0x70) as *mut [f32; 3]).write_unaligned(p); *(b.add(0x154) as *mut f32) = p[1] } if let Some(t) = turn { (b.add(0x50) as *mut [f32; 4]).write_unaligned(t) } }
}
pub unsafe fn fade(c: *mut u8, from: f32, seconds: f32) { let o = c.add(OPACITY) as *mut f32; *o = from; *o.add(1) = if from < 0.5 { 1.0 / seconds } else { -1.0 / seconds } }
unsafe fn request(c: *mut u8, code: i32) { let m = *((*(c.add(0x190) as *const *mut u8)).add(0x58) as *const *mut u8); if !m.is_null() { (m.add(REQUEST) as *mut i32).write_unaligned(code) } }
/// The game only turns a requested number into an event of the W_Event series, where enemies have their attacks. The other moves have an event
/// of their own: `utter`, placed where the request is turned, sends it. All enemies share this behavior, with the same numbers.
const NAMED: i32 = 900_000;
pub static NAME: AtomicUsize = AtomicUsize::new(0);           // number of an event from its name
pub static SEND: AtomicUsize = AtomicUsize::new(0);           // hands it to the behavior
fn event(n: i32) -> Option<String> {
    let size = |k: i32| ["Small", "Middle", "Large"][k as usize % 3];
    Some("W_".to_string() + &match n {
        2000..=2003 => format!("Walk{}Battle", ["Front", "Back", "Left", "Right"][n as usize - 2000]), 2100 => "RunBattle".into(), 2300 => "WalkFrontDefault".into(), 2310 => "RunDefault".into(),
        6000..=6023 => format!("Step{n}"), 8000..=8029 => format!("Damage{}", size((n - 8000) / 10)), 8030..=8059 => format!("Damage{}Front", size((n - 8030) / 10)),
        8100 => "DamageSmallBlow".into(), 8101 => "DamageLargeBlow".into(), 8110 => "DamageFling".into(), 8120..=8123 => "DamagePush".into(), 8130 => "DamageUpper".into(), 8140..=8143 => "DamageWeak".into(),
        8150..=8152 => "DamageSmallFire".into(), 8160..=8163 => "DamageLargeFire".into(), 8190 | 8191 => "DamageMinimum".into(), 8200..=8229 => format!("GuardDamage{}", size((n - 8200) / 10)),
        8300 => "AttackBoundEnemy1".into(), 8310 => "AttackBoundEnemy2".into(), 8410 => "GuardBreak".into(), 8500 => "DamageParryEnemy1".into(), 8501 => "DamageParryEnemy2".into(),
        8600..=8602 => "DamageSpecial".into(), 8700..=8703 => "SABreak".into(), 8851..=8853 => "DamageSpecialBlow".into(), _ => return None,
    })
}
/// The number to request for move `n`, if a copy can play it.
fn playable(n: i32) -> Option<i32> { if matches!(n, 1500 | 1600 | 1700..=1759 | 3000..=4999) { Some(n) } else { event(n).map(|_| NAMED + n) } }
/// `behavior`: where the game would send the request; it then goes on, and finds nothing under this number.
pub unsafe extern "system" fn utter(behavior: *const *const *mut u8, n: i32) {
    let (name, send) = (NAME.load(Relaxed), SEND.load(Relaxed)); if n < NAMED || name == 0 || send == 0 || behavior.is_null() || (*behavior).is_null() { return }
    let Some(text) = event(n - NAMED) else { return }; let text: Vec<u16> = text.encode_utf16().chain([0]).collect(); let mut id = -1i32;
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut i32, *const u16) -> *mut i32>(name)(&mut id, text.as_ptr()); if id < 0 { return }
    let what = [id as u32 as u64, 0, 0]; std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *const [u64; 3])>(send)(*((*behavior).add(0xD0 / 8)), &what)
}
/// What to copy: its NpcParam and its model.
unsafe fn kind(c: *mut u8) -> Option<(i32, i32)> {
    let int = |o: usize| (c.add(o) as *const i32).read_unaligned(); let k = (int(0x60), int(0x188)); (k.0 > 1 && k.1 > 0 && k.1 <= 9999).then_some(k)
}

/// The enemy `who` goes through its last hits again: `first` and `last` are their instants. The show starts now, the first hit lands after the fade.
pub unsafe fn show(who: *mut u8, first: Instant, last: Instant) {
    let Ok(mut s) = STAGE.lock() else { return }; let s = &mut *s; let Some(k) = kind(who) else { return }; let now = Instant::now();
    let Some((_, film)) = s.films.iter().find(|(c, f)| *c == who as usize && f.name == mark(who)) else { return }; if film.frames.is_empty() { return }
    let Some(copy) = s.copies.iter_mut().filter(|c| c.kind == k && c.show.is_none() && c.born.elapsed().as_secs_f32() > SETTLE).min_by_key(|c| c.used) else { return };
    let from = first.checked_sub(Duration::from_secs_f32(FADE)).unwrap_or(first); let c = copy.chr as *mut u8;
    // the move under way at that instant, then the following ones
    let under = film.starts.iter().rev().find(|(t, _)| *t <= from).copied(); let next = film.starts.iter().filter(|(t, _)| *t > from && *t <= last).copied();
    copy.show = Some(Show { begun: now, from, until: last, frames: film.frames.iter().filter(|f| f.at <= last).cloned().collect(), starts: under.into_iter().chain(next).collect(), over: None });
    copy.used = now; fade(c, 0.0, FADE); powers::cure(c, ENDS); powers::affect(c, ENDS);
}
const SETTLE: f32 = 1.0;                                      // time for it to find its footing, invisible, once born

pub unsafe fn tick() {
    let Ok(mut s) = STAGE.lock() else { return }; let s = &mut *s; let now = Instant::now();
    let Some(me) = player() else { return }; let (Some(at), Some(card)) = (place(me), { let c = *(me.add(0x580) as *const *mut u8); (!c.is_null()).then_some(c) }) else { return };
    let all = crowd(); let base = drift();
    if s.copies.iter().any(|c| !all.contains(&(c.chr as *mut u8)) || mark(c.chr as *mut u8) != c.name) { s.copies.retain(|c| all.contains(&(c.chr as *mut u8)) && mark(c.chr as *mut u8) == c.name); s.barren.clear() }
    let wanted = relics::outfit(card) == Some(4) && session().is_empty();
    if wanted { film(s, &all, at, base) } else { s.films.clear() }
    if let Some((when, old, k)) = s.asked {                                                          // it was just born
        let c = born(old).unwrap_or(0);
        if c != 0 && all.contains(&(c as *mut u8)) { s.copies.push(Copy { chr: c, name: mark(c as *mut u8), kind: k, born: now, used: now, show: None }); s.asked = None }
        else if when.elapsed().as_secs_f32() > 5.0 { s.asked = None; s.barren.push(k) }
    } else if wanted { cast(s, at) }
    for (k, w) in WHO.iter().enumerate() { w.store(s.copies.get(k).map_or(0, |c| c.chr), Relaxed) }
    for copy in &mut s.copies {
        let c = copy.chr as *mut u8;
        if copy.born.elapsed().as_secs_f32() < SETTLE { hold(c, None, None, false, false); continue }
        let Some(p) = copy.show.as_mut() else { hold(c, Some([at[0], at[1] + 60.0, at[2]]), None, false, true); continue };
        let then = p.from + now.duration_since(p.begun); let shot = p.frames.iter().rev().find(|f| f.at <= then).or(p.frames.first());
        let (here, turn) = shot.map_or((None, None), |f| (Some(moved(f.place, f.base, base)), Some(f.turn))); hold(c, here, turn, true, false);
        if let Some(n) = p.starts.first().filter(|(t, _)| *t <= then).map(|(_, n)| *n) { request(c, n); p.starts.remove(0); }
        if p.over.is_none() && then > p.until { p.over = Some(now); fade(c, 1.0, FADE); powers::cure(c, ENDS); powers::affect(c, ENDS) }
        if p.over.is_some_and(|t| t.elapsed().as_secs_f32() > FADE) { *c.add(0x1C5) &= !0x08; copy.show = None; copy.used = now }
    }
}
/// Films the enemies around: where they are, how they face, which moves they start.
unsafe fn film(s: &mut Stage, all: &[*mut u8], at: [f32; 3], base: [f32; 3]) {
    let now = Instant::now(); let mut films = std::mem::take(&mut s.films);
    for &c in all {
        if is(c) || !foe(c) || risen::is(c) || kind(c).is_none() { continue } let (Some(p), Some(b)) = (place(c), physics(c)) else { continue }; if apart(p, at) > FAR { continue }
        let mut f = films.iter().position(|(who, f)| *who == c as usize && f.name == mark(c)).map(|k| films.swap_remove(k).1).unwrap_or(Film { name: mark(c), frames: vec![], starts: vec![], last: (-1, 0.0), hurt: None });
        let old = |t: &Instant| now.duration_since(*t).as_secs_f32() > MEMORY + 2.0 * FADE;
        if f.frames.last().is_none_or(|l| now.duration_since(l.at).as_secs_f32() > 0.015) { f.frames.push(Frame { at: now, place: p, turn: (b.add(0x50) as *const [f32; 4]).read_unaligned(), base }) }
        f.frames.retain(|l| !old(&l.at)); f.starts.retain(|l| !old(&l.0));
        if let Some((n, _, _, to)) = moves(c).first().copied() {
            if n != f.last.0 || to + 0.1 < f.last.1 { if let Some(n) = playable(n) { f.starts.push((now.checked_sub(Duration::from_secs_f32(to.clamp(0.0, 0.2))).unwrap_or(now), n)) } }
            f.last = (n, to);
        }
        if f.hurt.is_some_and(|t| old(&t)) { f.hurt = None }
        s.films.push((c as usize, f));
    }
}
/// An enemy was just hit: its copy must be ready before the Duchess calls for it.
pub unsafe fn hurt(c: *mut u8) { if let Ok(mut s) = STAGE.lock() { if let Some((_, f)) = s.films.iter_mut().find(|(who, _)| *who == c as usize) { f.hurt = Some(Instant::now()) } } }
unsafe fn cast(s: &mut Stage, at: [f32; 3]) {
    let mut hit: Vec<_> = s.films.iter().filter(|(_, f)| f.hurt.is_some()).filter_map(|(c, _)| Some((*c as *mut u8, kind(*c as *mut u8)?, place(*c as *mut u8)?))).filter(|(_, k, _)| !s.barren.contains(k)).collect();
    hit.sort_by(|a, b| apart(a.2, at).total_cmp(&apart(b.2, at)));
    let Some((c, k, p)) = hit.iter().find(|(_, k, _)| s.copies.iter().filter(|c| c.kind == *k).count() < hit.iter().filter(|h| h.1 == *k).count().min(SAME)).copied() else { return };
    if s.copies.len() >= MOST {                                                                     // the one that waited longest makes room, unless it is still of use
        let Some(n) = s.copies.iter().enumerate().filter(|(_, o)| o.show.is_none() && !hit.iter().any(|h| h.1 == o.kind)).min_by_key(|(_, o)| o.used).map(|(n, _)| n) else { return };
        dismiss(s.copies.swap_remove(n).chr as *mut u8);
    }
    if room() < SPARE || team(c) == 0 { return }
    match create(&format!("c{:04}", k.1), p, [k.0, MIND], -1, 0) { Some(old) => s.asked = Some((Instant::now(), old, k)), None => s.barren.push(k) }
}
