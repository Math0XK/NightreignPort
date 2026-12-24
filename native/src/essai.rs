//! Commandes d'essai, absentes de la version distribuee : se donner un objet, se rendre a un site de grace.
use super::*;
static BAG: AtomicUsize = AtomicUsize::new(0);
static GIFT: AtomicUsize = AtomicUsize::new(0);
static TRIP: AtomicUsize = AtomicUsize::new(0);
static EVENTS: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn install(code: &[(*mut u8, usize)]) -> String {
    if let Some(p) = find(code, "48 8B 0D ?? ?? ?? ?? C7 44 24 50 FF FF FF FF") { BAG.store(target(p.add(3)), Relaxed) }
    if let Some(p) = find(code, "8B 02 83 F8 0A") { GIFT.store(p as usize - 0x52, Relaxed) }
    if let Some(p) = find(code, "C3 ?? ?? ?? ?? ?? ?? 57 48 83 EC ?? 48 8B FA 44") { TRIP.store(p as usize + 2, Relaxed) }
    if let Some(p) = find(code, "48 83 3D ?? ?? ?? ?? 00 48 8B F9 0F 84 ?? ?? ?? ?? 48") { EVENTS.store(target(p.add(3)) + 1, Relaxed) }
    format!("essai : {:x?}\n", [BAG.load(Relaxed), GIFT.load(Relaxed), TRIP.load(Relaxed), EVENTS.load(Relaxed)])
}
pub unsafe fn gift(item: i32, count: i32) -> i32 {
    let (bag, at) = (BAG.load(Relaxed), GIFT.load(Relaxed)); if bag == 0 || at == 0 { return -1 } let m = *(bag as *const *mut u8); if m.is_null() { return -2 }
    #[repr(C, align(16))] struct List([i32; 48]);
    let mut list = List([0; 48]); list.0[..5].copy_from_slice(&[1, item, count, -1, -1]); let mut out = List([0; 48]);
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut List, *mut List, i32)>(at)(m, &mut list, &mut out, 0); 1
}
pub unsafe fn trip(grace: i32) -> i32 {
    let (at, man) = (TRIP.load(Relaxed), EVENTS.load(Relaxed)); if at == 0 || man == 0 { return -1 } let m = *(man as *const *mut u8); if m.is_null() { return -2 }
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut u8, i32)>(at)(*(m.add(0x18) as *const *mut u8), *(m.add(8) as *const *mut u8), grace - 1000); 1
}
