//! Necromancie de la Revenante : un ennemi qu'elle a blesse, tue par qui que ce soit, se releve parfois et combat pour elle une minute durant.
//!
//! Relever le corps lui-meme ne marche pas : mort, le jeu l'a deja mis au repos et il reste couche. On l'efface donc, et le meme ennemi, neuf, nait
//! a sa place (voir maker, dans phantom.rs), de son camp et d'aspect fantomatique. Seulement en solo : a plusieurs, chaque ordinateur aurait son
//! propre avis sur qui est debout, et des spectres sont leves a la place (tools/nightfarer.lua).
use super::*;
use allies::{mark, place, session, team};
use phantom::{born, create, room};

static CHANCE: Mutex<(i32, Option<Instant>)> = Mutex::new((0, None));
/// Le mort, puis celui qui l'a remplace.
enum Step { Lying, Asked(usize), Up, Gone }
struct Risen { chr: usize, name: u64, npc: i32, mind: i32, model: i32, since: Instant, step: Step }
static HOST: Mutex<Vec<Risen>> = Mutex::new(vec![]);
const LYING: f32 = 2.5;                                       // le temps de tomber
const STAY: f32 = 60.0;
const FADE: f32 = 6.0;                                        // puis il disparait
const ALLY: u8 = 47;                                          // camp des esprits invoques
const BOSS: u8 = 7;
const FAR: f32 = 25.0;
const MOST: usize = 3;

/// L'aspect fantomatique est pour lui aussi (voir look).
pub fn is(c: *mut u8) -> bool { HOST.try_lock().is_ok_and(|h| h.iter().any(|r| matches!(r.step, Step::Up | Step::Gone) && r.chr == c as usize)) }
/// Demande par le script a chaque image : `chance` sur cent, 0 pour tout renvoyer. Rend 1 si la DLL s'en charge.
pub unsafe fn necromancy(chance: i32) -> i32 {
    let able = session().is_empty() && phantom::ready();
    if let Ok(mut c) = CHANCE.lock() { *c = (if able { chance } else { 0 }, Some(Instant::now())) }
    able as i32
}
/// Numero de l'esprit (NpcThinkParam) qui conduit ce personnage.
unsafe fn mind(c: *mut u8) -> Option<i32> {
    let drive = *(c.add(0x58) as *const *const u8); if drive.is_null() { return None }
    let will = *(drive.add(0x18) as *const *const u8); if will.is_null() { return None }
    let id = (will.add(0x160) as *const i32).read_unaligned(); (id > 1).then_some(id)
}
/// Un ennemi blesse par la Revenante vient de mourir.
pub unsafe fn slain(c: *mut u8) {
    let Ok(chance) = CHANCE.lock() else { return }; if chance.0 <= 0 || team(c) == BOSS || is(c) { return }
    let dice = std::time::SystemTime::now().duration_since(std::time::UNIX_EPOCH).map_or(0, |t| t.subsec_nanos() / 100 % 100) as i32; if dice >= chance.0 { return }
    let int = |o: usize| (c.add(o) as *const i32).read_unaligned(); let (npc, model) = (int(0x60), int(0x188)); let Some(mind) = mind(c) else { return };
    if model <= 0 || model > 9999 || npc <= 1 { return }                                                 // un humain (c0000) ne se copie pas ainsi : son equipement vient d'ailleurs
    let Ok(mut h) = HOST.lock() else { return }; if h.iter().filter(|r| !matches!(r.step, Step::Gone)).count() >= MOST { return }
    h.push(Risen { chr: c as usize, name: mark(c), npc, mind, model, since: Instant::now(), step: Step::Lying });
}
pub unsafe fn tick() {
    let wanted = CHANCE.lock().is_ok_and(|c| c.0 > 0 && c.1.is_some_and(|t| t.elapsed().as_secs_f32() < 1.0));
    let Ok(mut h) = HOST.lock() else { return }; if h.is_empty() { return } let all = crowd(); let mut busy = h.iter().any(|r| matches!(r.step, Step::Asked(_)));
    h.retain_mut(|r| {
        let c = r.chr as *mut u8; let age = r.since.elapsed().as_secs_f32();
        if let Step::Asked(old) = r.step {                                                              // il nait
            let Some(new) = born(old) else { return age < 3.0 }; let n = new as *mut u8; if !all.contains(&n) { return age < 3.0 }
            *n.add(0x6C) = ALLY; *n.add(0x1C6) |= 3;                                                       // son butin et ses runes sont deja donnes
            r.chr = new; r.name = mark(n); r.since = Instant::now(); r.step = Step::Up; return true;
        }
        if !all.contains(&c) || mark(c) != r.name { return false } let Some(life) = vitality(c) else { return false };
        match r.step {
            Step::Lying => {
                if !wanted || *life > 0 { return false } if age < LYING || busy { return true }
                let Some(at) = place(c) else { return false }; if room() < 8 { return false }
                let Some(old) = create(&format!("c{:04}", r.model), at, [r.npc, r.mind], -1, 0) else { return false };
                *c.add(0x1C5) &= !0x08; r.step = Step::Asked(old); r.since = Instant::now(); busy = true;
            }
            Step::Up => {
                if team(c) != ALLY { *c.add(0x6C) = ALLY }
                if let (Some(at), Some(here)) = (player().and_then(|p| place(p)), place(c)) { if allies::apart(at, here) > FAR { if let Some(b) = physics(c) { (b.add(0x70) as *mut [f32; 3]).write_unaligned([at[0], at[1] + 0.05, at[2]]); *(b.add(0x154) as *mut f32) = at[1] } } }      // il suit la Revenante
                if *life > 0 && (!wanted || age > STAY) { *life = 0 } if *life <= 0 { r.step = Step::Gone; r.since = Instant::now() }
            }
            _ => if age > FADE { phantom::dismiss(c); return false },
        }
        true
    });
}
