"""Nightreign's title background: the blue smoke, a movie of 12 seconds that loops, read with the video library of the player's own copy."""
import ctypes as C
from pathlib import Path
import numpy as np

MOVIE, SCALE = "movie/00001010.bk2", 10     # 3840 x 2160, 30 images per second; kept at 384 x 216: smoke has no fine detail
KEYS = 180                                  # images kept, one in two: fewer make the movement jerky

def frames(game):
    """Images of the movie, reduced: floats, so that the darkest shades keep their nuances."""
    lib = C.WinDLL(str(Path(game) / "bink2w64.dll")); handle, number = C.c_void_p, C.c_uint32
    lib.BinkOpen.restype, lib.BinkOpen.argtypes = handle, [C.c_char_p, number]
    lib.BinkCopyToBuffer.argtypes = [handle, handle, C.c_int32, number, number, number, number]
    lib.BinkSetSoundTrack.argtypes = [number, handle]
    for f in (lib.BinkDoFrame, lib.BinkNextFrame, lib.BinkClose): f.argtypes = [handle]
    lib.BinkSetSoundTrack(0, None); movie = lib.BinkOpen(str(Path(game) / MOVIE).encode("mbcs"), 0)
    if not movie: raise OSError("movie not readable")
    try:
        w, h, count = (number * 3).from_address(movie); image = np.zeros((h, w, 4), np.uint8); half = SCALE // 2
        for _ in range(count):
            lib.BinkDoFrame(movie); lib.BinkCopyToBuffer(movie, image.ctypes.data, w * 4, h, 0, 0, 3)      # 3: blue, green, red, unused
            # one row and one column in two: enough for an average, and faster
            rows = image[1::2, 1::2].reshape(h // SCALE, half, w // 2, 4).sum(1, dtype=np.uint16)
            yield rows.reshape(h // SCALE, w // SCALE, half, 4).sum(2, dtype=np.uint16)[..., 2::-1] / np.float32(half * half)
            lib.BinkNextFrame(movie)
    finally: lib.BinkClose(movie)

def keys(game):
    """The images kept, evenly spread over the loop, as 8-bit colors with a grain that hides the steps between dark shades. Over time,
    a median drops the sparks, then an average evens out the movement: the images fade into each other without a visible beat."""
    film = np.stack(list(frames(game))); n = len(film); assert n % KEYS == 0, n
    calm = np.stack([np.median(film[[(k + i) % n for i in range(-2, 3)]], 0) for k in range(n)])
    weights = np.exp(-np.arange(-9, 10) ** 2 / 18, dtype=np.float32); weights /= weights.sum()
    grain = np.random.default_rng(0).random(film.shape[1:3], np.float32)[..., None]
    for k in range(0, n, n // KEYS):
        image = sum(w * calm[(k + i) % n] for i, w in zip(range(-9, 10), weights)); yield np.clip(image + grain, 0, 255).astype(np.uint8)
