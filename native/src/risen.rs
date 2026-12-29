//! The Revenant's Necromancy: an enemy she wounded, whoever kills it, sometimes rises and fights for her for a minute.
//!
//! Raising the body itself does not work: once dead, the game has put it to rest and it stays down. So it is erased, and the same enemy, new, is born
//! in its place (see maker, in phantom.rs), on her side and ghostly.
//!
//! In co-op, the Revenant's computer decides. Her hero wears an effect for as long as the risen one stands (TOLD + 16 x its slot + what kind of enemy
//! it is); each other computer then raises the same body, which it saw die too. Their risen one is only there to be seen: nothing hurts it, its
//! hits do nothing, and it leaves with the effect. Hers alone fights for good.
use super::*;
use allies::{mark, place, session, team};
use phantom::{born, create, room};

static CHANCE: Mutex<(i32, Option<Instant>)> = Mutex::new((0, None));
/// The dead one, then the one that replaced it.
enum Step { Lying, Asked(usize), Up, Gone }
/// `slot`: which of her risen ones, `of`: the ally who raised it, and when their effect was last seen; none for this computer's hero.
struct Risen { chr: usize, name: u64, npc: i32, mind: i32, model: i32, since: Instant, step: Step, slot: usize, of: Option<(usize, Instant)> }
static HOST: Mutex<Vec<Risen>> = Mutex::new(vec![]);
const LYING: f32 = 2.5;                                       // time to fall
const STAY: f32 = 60.0;
const FADE: f32 = 6.0;                                        // then it disappears
const ALLY: u8 = 47;                                          // side of the summoned spirits
const BOSS: u8 = 7;
const FAR: f32 = 25.0;
const MOST: usize = 3;
const TOLD: i32 = 9_700_800;                                  // to 9700847, one second each (skilldata.py)
const TWIN: i32 = 1_000_000_000;                              // from the mind of an enemy to the one it has once risen (skilldata.RISEN)
/// Elden Ring's own mark of a summoned spirit: the common script of all minds then follows the player, instead of guarding a place.
const SPIRIT: i32 = 297_000;
const LOST: f32 = 3.0;                                        // the effect is given again every second: past this, it is over
/// Enemies that just died here, to find the one an ally raises.
struct Body { chr: usize, name: u64, npc: i32, mind: i32, model: i32, at: Instant }
static BODIES: Mutex<Vec<Body>> = Mutex::new(vec![]);
/// Risen ones raised by allies: their hits do nothing here.
static SHOWN: [AtomicUsize; 16] = [const { AtomicUsize::new(0) }; 16];
pub fn harmless(c: *mut u8) -> bool { !c.is_null() && SHOWN.iter().any(|s| s.load(Relaxed) == c as usize) }
/// Blows of the risen ones on this computer, for the log: number, then life they were to remove.
static BLOWS: [AtomicI32; 2] = [const { AtomicI32::new(0) }; 2];
/// `from` strikes `victim`: counted if it is a risen one of this computer.
pub unsafe fn strikes(from: *mut u8, lost: i32) {
    if lost > 0 && !harmless(from) && team(from) == ALLY && is(from) { BLOWS[0].fetch_add(1, Relaxed); BLOWS[1].fetch_add(lost, Relaxed); }
}
/// The kind of an enemy, from 0 to 15.
fn sort(npc: i32) -> i32 { ((npc as u32).wrapping_mul(2_654_435_761) >> 28) as i32 }

/// The ghostly look is for it too (see look).
pub fn is(c: *mut u8) -> bool { HOST.try_lock().is_ok_and(|h| h.iter().any(|r| matches!(r.step, Step::Up | Step::Gone) && r.chr == c as usize)) }
/// Tests: at least this chance.
#[cfg(feature = "trial")]
pub static SURE: AtomicI32 = AtomicI32::new(0);
/// Asked by the script at every frame: `chance` out of a hundred, 0 to dismiss them all. Returns 1 if the DLL takes care of it.
pub unsafe fn necromancy(chance: i32) -> i32 {
    #[cfg(feature = "trial")]
    let chance = if chance > 0 { SURE.load(Relaxed).max(chance) } else { 0 };
    let able = phantom::ready();
    if let Ok(mut c) = CHANCE.lock() { *c = (if able { chance } else { 0 }, Some(Instant::now())) }
    able as i32
}
/// Number of the mind (NpcThinkParam) that drives this character.
unsafe fn mind(c: *mut u8) -> Option<i32> {
    let drive = *(c.add(0x58) as *const *const u8); if drive.is_null() { return None }
    let will = *(drive.add(0x18) as *const *const u8); if will.is_null() { return None }
    let id = (will.add(0x160) as *const i32).read_unaligned(); (id > 1).then_some(id)
}
/// An enemy just died; `mine`: the Revenant, or her spirit, had wounded it.
pub unsafe fn slain(c: *mut u8, mine: bool) {
    if team(c) == BOSS || is(c) { return }
    let int = |o: usize| (c.add(o) as *const i32).read_unaligned(); let (npc, model) = (int(0x60), int(0x188)); let Some(mind) = mind(c) else { return };
    if model <= 0 || model > 9999 || npc <= 1 { return }                                                 // a human (c0000) cannot be copied this way: its equipment comes from elsewhere
    let now = Instant::now(); if let Ok(mut b) = BODIES.lock() { b.retain(|b| b.at.elapsed().as_secs_f32() < 10.0); b.push(Body { chr: c as usize, name: mark(c), npc, mind, model, at: now }) }
    let Ok(chance) = CHANCE.lock() else { return }; if !mine || chance.0 <= 0 { return }
    let dice = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |t| t.subsec_nanos() / 100 % 100) as i32; if dice >= chance.0 { return }
    // a slot stays taken until its last one is gone: the other computers must see the effect end in between
    let Ok(mut h) = HOST.lock() else { return }; let Some(slot) = (0..MOST).find(|k| !h.iter().any(|r| r.of.is_none() && r.slot == *k)) else { return };
    h.push(Risen { chr: c as usize, name: mark(c), npc, mind, model, since: now, step: Step::Lying, slot, of: None });
}
/// Raises here what the allies raise on their computers.
unsafe fn follow(h: &mut Vec<Risen>) {
    let now = Instant::now(); let friends = session();
    for &ally in &friends {
        let seen = std::cell::RefCell::new(vec![]); worn(ally, |e| { if (TOLD..TOLD + 16 * MOST as i32).contains(&e) { seen.borrow_mut().push(e - TOLD) } false });
        for n in seen.into_inner() {
            let (slot, kind) = ((n / 16) as usize, n % 16);
            if let Some(r) = h.iter_mut().find(|r| r.slot == slot && r.of.is_some_and(|o| o.0 == ally as usize)) { r.of = Some((ally as usize, now)); continue }
            let Ok(mut bodies) = BODIES.lock() else { continue };
            let Some(b) = bodies.iter().rposition(|b| sort(b.npc) == kind && !h.iter().any(|r| r.chr == b.chr && r.name == b.name)).map(|k| bodies.remove(k)) else { continue };
            h.push(Risen { chr: b.chr, name: b.name, npc: b.npc, mind: b.mind, model: b.model, since: b.at, step: Step::Lying, slot, of: Some((ally as usize, now)) });
        }
    }
}
pub unsafe fn tick() {
    let wanted = CHANCE.lock().is_ok_and(|c| c.0 > 0 && c.1.is_some_and(|t| t.elapsed().as_secs_f32() < 1.0));
    let Ok(mut h) = HOST.lock() else { return }; follow(&mut h); let all = if h.is_empty() { vec![] } else { crowd() }; let mut busy = h.iter().any(|r| matches!(r.step, Step::Asked(_)));
    h.retain_mut(|r| {
        let c = r.chr as *mut u8; let age = r.since.elapsed().as_secs_f32();
        let wanted = r.of.map_or(wanted, |o| o.1.elapsed().as_secs_f32() < LOST);
        if r.of.is_none() && wanted && !matches!(r.step, Step::Gone) { if let Some(me) = player() { powers::tell(me, TOLD + 16 * r.slot as i32 + sort(r.npc)) } }
        if let Step::Asked(old) = r.step {                                                              // it is born
            let Some(new) = born(old) else { return age < 3.0 }; let n = new as *mut u8; if !all.contains(&n) { return age < 3.0 }
            *n.add(0x6C) = ALLY; *n.add(0x1C6) |= 3;                                                       // its loot and runes were already given
            rest::write(&format!("necromancy: {} rises, raised by {}, {} other players", r.npc, if r.of.is_some() { "an ally" } else { "this player" }, session().len()));
            r.chr = new; r.name = mark(n); r.since = Instant::now(); r.step = Step::Up; return true;
        }
        if !all.contains(&c) || mark(c) != r.name { return false } let Some(life) = vitality(c) else { return false };
        match r.step {
            Step::Lying => {
                if !wanted || *life > 0 { return false } if age < LYING || busy { return true }
                let Some(at) = place(c) else { return false }; if room() < 8 { return false }
                let Some(old) = create(&format!("c{:04}", r.model), at, [r.npc, r.mind + TWIN], -1, 0) else { return false };
                *c.add(0x1C5) &= !0x08; r.step = Step::Asked(old); r.since = Instant::now(); busy = true;
            }
            Step::Up => {
                if team(c) != ALLY { *c.add(0x6C) = ALLY } powers::affect(c, SPIRIT);
                if r.of.is_some() { *(c.add(phantom::SWITCHES) as *mut u32) |= 0x8 }                             // no hit reaches it
                let master = r.of.map_or(player(), |o| Some(o.0 as *mut u8)).filter(|m| player() == Some(*m) || all.contains(m) || session().contains(m));
                if let (Some(at), Some(here)) = (master.and_then(|p| place(p)), place(c)) { if allies::apart(at, here) > FAR { if let Some(b) = physics(c) { (b.add(0x70) as *mut [f32; 3]).write_unaligned([at[0], at[1] + 0.05, at[2]]); *(b.add(0x154) as *mut f32) = at[1] } } }      // it follows the Revenant
                if *life > 0 && (!wanted || r.of.is_none() && age > STAY) { *life = 0 } if *life <= 0 { rest::write(&format!("necromancy: {} leaves after {age:.0} s, blows struck on this computer so far: {} for {} life", r.npc, BLOWS[0].load(Relaxed), BLOWS[1].load(Relaxed))); r.step = Step::Gone; r.since = Instant::now() }
            }
            _ => if age > FADE { phantom::dismiss(c); return false },
        }
        true
    });
    let mut shown = h.iter().filter(|r| r.of.is_some() && matches!(r.step, Step::Up | Step::Gone)).map(|r| r.chr); for s in &SHOWN { s.store(shown.next().unwrap_or(0), Relaxed) }
}
