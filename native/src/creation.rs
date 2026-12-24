//! Creation d'un personnage : un heros de Nightreign a deja son corps, son visage et sa voix. Quand sa classe est choisie, le menu ne propose
//! plus le type de corps, l'age, les modeles de base ni l'apparence detaillee, et la question « type A ou B » se repond toute seule.
//! Les classes d'Elden Ring gardent tout. Rien n'est ecrit dans les tables du jeu ni dans la sauvegarde.
use std::{ffi::c_void, sync::{Mutex, atomic::{AtomicUsize, Ordering::Relaxed}}};

/// Classes de depart des dix heros (rang dans le menu, garde dans les donnees du joueur).
const HEROES: std::ops::RangeInclusive<i32> = 12..=21;
/// Lignes du menu (CharMakeMenuTopParam) : type de corps, age, modele de base, apparence detaillee ; et la premiere de cette page, le nom.
const LOCKED: [i32; 4] = [3, 4, 9, 10];
const NAME: i32 = 2;
pub static SHEET: AtomicUsize = AtomicUsize::new(0);           // ou le jeu range l'adresse des donnees de la partie
static THEN: AtomicUsize = AtomicUsize::new(0);
/// Lignes retirees du menu ouvert. Une place vide est ce que le jeu met lui-meme entre deux groupes de lignes. Le jeu recopie sa liste en la
/// construisant : la reserve la suit. Un nouveau menu arrive avec toutes ses lignes, qui remplacent alors celles de l'ancien.
static AWAY: Mutex<[usize; 4]> = Mutex::new([0; 4]);

unsafe fn chosen() -> Option<i32> {
    let at = SHEET.load(Relaxed); if at == 0 { return None }
    let game = *(at as *const *const *const u8); if game.is_null() { return None }
    let sheet = *game.add(1); (!sheet.is_null()).then(|| *sheet.add(0xBF) as i32)
}

/// Nombre de lignes d'un menu de creation. Le jeu le demande avant chaque affichage et chaque deplacement : c'est la qu'on retire ou qu'on remet les notres.
pub unsafe extern "system" fn count(list: *const *mut *mut u8) -> usize {
    let (first, last) = (*list.add(2), *list.add(3)); let n = (last as usize).wrapping_sub(first as usize) / 8;
    if !(11..64).contains(&n) || first.is_null() || (*first).is_null() || row(*first) != NAME { return n }
    let hero = chosen().is_some_and(|c| HEROES.contains(&c));
    if let Ok(mut away) = AWAY.lock() {
        for (k, id) in LOCKED.iter().enumerate() {
            let slot = first.add((id - NAME) as usize); let line = *slot;
            if !line.is_null() { away[k] = 0; if hero && row(line) == *id { away[k] = line as usize; *slot = std::ptr::null_mut() } }
            else if !hero && away[k] != 0 { *slot = away[k] as *mut u8; away[k] = 0 }
        }
    }
    n
}
unsafe fn row(line: *const u8) -> i32 { (line.add(0x28) as *const i32).read_unaligned() }

/// « Choisissez un type de corps » : le jeu enchaine la question, puis la suite. Pour un heros, la suite seule, avec la premiere reponse.
/// `frame` : cadre de la fonction du jeu, ou se trouve la copie de la carte choisie.
unsafe extern "system" fn question(ask: *const *mut u8, out: *mut *mut u8, next: *const *mut u8, frame: *const u8) -> *mut *mut u8 {
    let card = (frame.add(0x68) as *const i32).read_unaligned() - 2000;         // ligne de BaseChrSelectMenuParam
    if HEROES.contains(&card) && !(*next).is_null() {
        let job = *next; (*(job.add(8) as *const std::sync::atomic::AtomicI32)).fetch_add(1, Relaxed); *out = job; return out
    }
    std::mem::transmute::<usize, unsafe extern "system" fn(*const *mut u8, *mut *mut u8, *const *mut u8) -> *mut *mut u8>(THEN.load(Relaxed))(ask, out, next)
}

/// Table de fonctions d'une classe du jeu, d'apres son nom.
unsafe fn table(base: *mut u8, name: &str) -> Option<*mut usize> {
    let parts: Vec<_> = crate::sections(base, |flags| flags & 0x40 != 0 && flags & 0x2000_0000 == 0);
    let bytes = |(at, size): &(*mut u8, usize)| std::slice::from_raw_parts(*at, *size);
    let kind = parts.iter().find_map(|p| bytes(p).windows(name.len() + 1).position(|w| w[name.len()] == 0 && &w[..name.len()] == name.as_bytes()).map(|o| p.0 as usize + o - 16))?;
    let mark = (kind - base as usize) as u32;
    let sheet = parts.iter().find_map(|&(at, size)| (3..size / 4 - 2).find(|k| {
        let w = |d: isize| *(at as *const u32).offset(*k as isize + d);
        w(0) == mark && w(-3) == 1 && w(2) as usize == at as usize + (k - 3) * 4 - base as usize
    }).map(|k| at as usize + (k - 3) * 4))?;
    parts.iter().find_map(|&(at, size)| (0..size / 8 - 1).find(|k| *(at as *const usize).add(*k) == sheet).map(|k| (at as *mut usize).add(k + 1)))
}

/// `call` : l'appel qui enchaine la question et la suite.
pub unsafe fn install(base: *mut u8, call: Option<*mut u8>) -> String {
    let mut old = 0;
    let lines = table(base, ".?AVChrMakeCommandList@CS@@").is_some_and(|t| {
        // la fonction remplacee ne fait que soustraire et diviser : on le verifie avant
        let own = *t.add(1) as *const [u8; 13]; if *own != [0x48, 0x8B, 0x41, 0x18, 0x48, 0x2B, 0x41, 0x10, 0x48, 0xC1, 0xF8, 0x03, 0xC3] { return false }
        if crate::VirtualProtect(t.add(1) as *mut c_void, 8, 4, &mut old) == 0 { return false }
        t.add(1).write_volatile(count as *const () as usize); crate::VirtualProtect(t.add(1) as *mut c_void, 8, old, &mut old); true
    });
    let asked = call.is_some_and(|p| {
        THEN.store(crate::target(p.add(1)), Relaxed);
        let mut c: Vec<u8> = vec![0x4C, 0x8B, 0xCD, 0x48, 0xB8]; c.extend((question as *const () as usize).to_le_bytes()); c.extend([0xFF, 0xE0]);      // mov r9,rbp ; mov rax,question ; jmp rax
        crate::divert(p, &c)
    });
    format!("creation : lignes {lines}, question {asked}\n")
}
