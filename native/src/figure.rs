//! The figure of each hero: their size, the build of their limbs, and the fabric that follows both.
use crate::{allies::session, divert, leap, player, relics, target, FlushInstructionCache, VirtualProtect};
use std::{ffi::c_void, sync::atomic::{AtomicUsize, Ordering::Relaxed}};

/// Size of each hero, from Wylder to the Undertaker. All the outfits are cut for the same body; Nightreign makes that body bigger or smaller (its
/// CharaInitParam, rows 30000 to 30900). Elden Ring kept the size of a character, on three axes, but nothing sets it for a player.
const TALL: [f32; 10] = [1.0, 1.15, 1.0, 0.96, 1.12, 0.85, 1.05, 1.02, 0.97, 0.99];
const SIZE: usize = 0x2D4;
/// Build of each hero, as on the sliders of the character creation (128 in the middle): head, chest, abdomen, right arm, right leg, left arm, left
/// leg. Nightreign sets it for two of them only, the Guardian and the Revenant (its FaceParam, rows 11 and 12).
const PLAIN: [u8; 7] = [128; 7];
const BUILD: [[u8; 7]; 10] = [PLAIN, [70, 70, 128, 128, 50, 128, 50], PLAIN, PLAIN, PLAIN, [128, 90, 90, 50, 50, 50, 50], PLAIN, PLAIN, PLAIN, PLAIN];
/// Look of a player: the sliders, which the game saves, and what it worked out from them, from -1 to 1, which it does not save. We only write there.
const LOOK: usize = 0x768;
const SLIDERS: usize = LOOK + 0xAC;
const WORKED: usize = LOOK + 0x128;

/// Every hero, ours and the allies', has their size and build; a player who no longer wears an outfit gets their own back.
pub unsafe fn tick() {
    for c in session().into_iter().chain(player()) {
        if (c.add(0x188) as *const i32).read_unaligned() != 0 { continue }                                    // the tests' stand-in is an enemy
        let (body, sheet) = (*(c.add(0x58) as *const *mut u8), *(c.add(0x580) as *const *mut u8)); if body.is_null() || sheet.is_null() { continue }
        let hero = relics::outfit(sheet).map(|h| h as usize - 1).filter(|h| *h < TALL.len());
        let want = hero.map_or(1.0, |h| TALL[h]);
        let size = body.add(SIZE) as *mut [f32; 3]; let now = size.read_unaligned();
        if now != [want; 3] && (now == [now[0]; 3]) && (0.8..1.2).contains(&now[0]) { size.write_unaligned([want; 3]) }
        if (sheet.add(LOOK) as *const [u8; 4]).read_unaligned() != *b"FACE" { continue }
        let want = hero.map_or_else(|| (sheet.add(SLIDERS) as *const [u8; 7]).read_unaligned(), |h| BUILD[h]).map(|b| b as f32 / 127.5 - 1.0);
        let worked = sheet.add(WORKED) as *mut [f32; 7]; let now = worked.read_unaligned();
        if now != want && now.iter().all(|v| (-1.01..1.01).contains(v)) { worked.write_unaligned(want) }
    }
}

/// Where the game hands the bones to the fabric, then takes back those the fabric moves (hair, veils). Both times it turns and shifts them with the
/// character, but forgets the size: at any other size than 1, capes float beside the shoulders and dresses swell. At size 1 nothing changes.
pub const GIVEN: &str = "0F 28 28 44 0F 28 40 10 44 0F 28 48 20 0F 28 75 10 0F 28 FE 0F C6 FE FF";
pub const TAKEN: &str = "0F 58 7C 24 50 44 0F 58 C1 0F 28 CA 0F C6 CA 55 0F C6 D2 AA";
pub unsafe fn fabric(given: *mut u8, taken: *mut u8) -> bool {
    let girth = taken.add(0x29); if std::slice::from_raw_parts(girth, 8) != [0x0F, 0x59, 0xB4, 0x24, 0xD0, 0, 0, 0] { return false }
    // movaps xmm5,[rax] (place of the bone) ; mulps xmm5,[rbp+20h] (size of the character) ; movaps xmm8,[rax+10h] ; movaps xmm9,[rax+20h]
    let give = [0x0F, 0x28, 0x28, 0x0F, 0x59, 0x6D, 0x20, 0x44, 0x0F, 0x28, 0x40, 0x10, 0x44, 0x0F, 0x28, 0x48, 0x20];
    // addps xmm7,[rsp+50h] ; mulps xmm7,[rsp+70h] (1 / size) ; addps xmm8,xmm1
    let take = [0x0F, 0x58, 0x7C, 0x24, 0x50, 0x0F, 0x59, 0x7C, 0x24, 0x70, 0x44, 0x0F, 0x58, 0xC1];
    if !bend(given, 13, &give) || !bend(taken, 9, &take) { return false }
    // the fabric gives bones of size 1 back: they keep it, and take the character's like all the others. mulps xmm6,[rsp+D0h] becomes movaps
    let mut old = 0; if VirtualProtect(girth as *mut c_void, 8, 0x40, &mut old) == 0 { return false }
    *girth.add(1) = 0x28; let was = old; VirtualProtect(girth as *mut c_void, 8, was, &mut old); FlushInstructionCache(-1, girth as *const c_void, 8); true
}
/// Where the fabric places the volumes that stand for the body (thighs, chest). It works out how each one turned from the place it had and the one it
/// takes, which carries the size of the character: at any other size than 1, a volume at rest was seen turning, one way then the other, one frame in
/// two. It pushed the fabric away each time, and the clothes flickered. We hand it the same place, at size 1.
pub const VOLUMES: &str = "0F 29 A4 24 B0 00 00 00 0F 58 D1 0F 29 94 24 80 00 00 00 E8 ?? ?? ?? ?? FF C7 49 83 C7 08";
static PLACE: AtomicUsize = AtomicUsize::new(0);
pub unsafe fn volumes(p: *mut u8) -> bool { let call = p.add(19); PLACE.store(target(call.add(1)), Relaxed); divert(call, &leap(place as *const () as usize)) }
type Place = [[f32; 4]; 4];                                                                 // three axes, then the position
unsafe extern "system" fn place(volume: *mut u8, to: *mut Place, from: *const Place, time: f32, exact: u8) {
    to.write_unaligned(squared(to.read_unaligned()));
    std::mem::transmute::<usize, unsafe extern "system" fn(*mut u8, *mut Place, *const Place, f32, u8)>(PLACE.load(Relaxed))(volume, to, from, time, exact)
}
/// The same place with axes of length 1, at right angles; as it was when they already are, or make no sense.
fn squared(mut m: Place) -> Place {
    let dot = |a: [f32; 4], b: [f32; 4]| a[0] * b[0] + a[1] * b[1] + a[2] * b[2];
    let long = [0, 1, 2].map(|k| dot(m[k], m[k]));
    if long.iter().all(|l| (l - 1.0).abs() < 1e-3) || !long.iter().all(|l| (1e-4..1e4).contains(l)) { return m }
    let unit = |a: [f32; 4]| { let l = dot(a, a).sqrt(); [a[0] / l, a[1] / l, a[2] / l, a[3]] };
    let x = unit(m[0]); let lean = dot(m[1], x); let y = unit([m[1][0] - lean * x[0], m[1][1] - lean * x[1], m[1][2] - lean * x[2], m[1][3]]);
    let z = [x[1] * y[2] - x[2] * y[1], x[2] * y[0] - x[0] * y[2], x[0] * y[1] - x[1] * y[0], m[2][3]];
    if dot(z, m[2]) <= 0.0 || !dot(y, y).is_finite() { return m }                                             // a mirrored place
    m[0] = x; m[1] = y; m[2] = z; m
}
/// The `size` bytes at `p` become a detour through `c`, which does their work and more.
unsafe fn bend(p: *mut u8, size: usize, c: &[u8]) -> bool {
    let mut c = c.to_vec(); c.extend([0xFF, 0x25, 0, 0, 0, 0]); c.extend((p as usize + size).to_le_bytes());       // jmp [the address that follows]
    if !divert(p, &c) { return false }
    let mut old = 0; if VirtualProtect(p as *mut c_void, size, 0x40, &mut old) == 0 { return false }
    *p = 0xE9; for k in 5..size { *p.add(k) = 0x90 }
    let was = old; VirtualProtect(p as *mut c_void, size, was, &mut old); FlushInstructionCache(-1, p as *const c_void, size); true
}
