"""Omarchy-branded loops and 9×34 takes on the Omarchy/tte screensaver effects.

Omarchy's idle screensaver runs terminaltexteffects / ttfx on branding text.
These are greyscale wells inspired by those effects — they run on any OS, with
or without Omarchy installed. No whole-well strobes.

Twenty-eight screensaver wells. Windows / Linux / Arch / Mac are their own kinds.
"""

from __future__ import annotations

import math

from matrix_deck import HEIGHT, WIDTH
from matrix_deck.formula import clamp, formula
from matrix_deck.utility import FONT3

# Screensaver cycle: tte-style paints mixed with a few loop-style ones.
CYCLE = (
    "beams",
    "matrix",
    "decrypt",
    "pour",
    "fireworks",
    "waves",
    "synthgrid",
    "wipe",
    "rings",
    "spotlights",
    "blackhole",
    "vhstape",
    "pendulum",
    "helix",
    "scanner",
    "fountain",
)


def _glyph_sideways(ch: str) -> list[tuple[int, int]]:
    """3×5 FONT3 rotated 90° CCW: 5 wide × 3 tall, so letters sit sideways."""
    rows = FONT3.get(ch.upper(), FONT3[" "])
    cells: list[tuple[int, int]] = []
    for dy, row in enumerate(rows):
        for dx, cell in enumerate(row):
            if cell != " ":
                cells.append((dy, 2 - dx))
    return cells


def _word_mask(text: str = "OMARCHY") -> list[tuple[int, int]]:
    """Sideways letters, first character at the bottom, reading toward the top."""
    cells: list[tuple[int, int]] = []
    ox = 2
    for i, ch in enumerate(text):
        oy = HEIGHT - 4 - i * 4
        for nx, ny in _glyph_sideways(ch):
            x, y = ox + nx, oy + ny
            if 0 <= x < WIDTH and 0 <= y < HEIGHT:
                cells.append((x, y))
    return cells


WORD = _word_mask()


def _paint_word(canvas, value: int = 220) -> None:
    for x, y in WORD:
        canvas.blend(x, y, value)


def _stamp(canvas, rows: tuple[str, ...], ox: int, oy: int, shift_x: int = 0) -> None:
    """Draw a greyscale sprite. @ bright, # mid, + hot, : dim, . skip."""
    tone = {"@": 230, "#": 190, "+": 255, ":": 90, "*": 140}
    for dy, row in enumerate(rows):
        for dx, ch in enumerate(row):
            if ch in tone:
                canvas.blend(ox + dx + shift_x, oy + dy, tone[ch])


# ----- Omarchy-branded -------------------------------------------------------

def _omarchy_mark(self, dt, canvas):
    """A slow breathing O — the Omarchy mark, not a theme wallpaper."""
    canvas.clear(0)
    t = self.t * 0.7
    r = 2.4 + 0.35 * math.sin(t)
    cx, cy = 4.0, 16.5
    for y in range(HEIGHT):
        for x in range(WIDTH):
            d = math.hypot(x - cx, (y - cy) * 0.45)
            ring = math.exp(-((d - r) ** 2) * 2.4)
            canvas.set(x, y, clamp(18 + 210 * ring))


def _omarchy_word(self, dt, canvas):
    canvas.clear(0)
    phase = (self.t * 0.35) % 1.0
    glow = 160 + int(70 * (0.5 + 0.5 * math.sin(self.t * 1.1)))
    _paint_word(canvas, glow)
    y = int(phase * HEIGHT)
    for x in range(WIDTH):
        canvas.blend(x, y, 90)


def _screensaver(self, dt, canvas):
    """Like omarchy-cmd-screensaver: pick a tte-style effect, then another."""
    store = self.store
    if "i" not in store:
        store["i"] = self.rng.randrange(len(CYCLE))
        store["age"] = 0.0
    store["age"] += dt
    fade = 1.0
    if store["age"] > 8.5:
        fade = max(0.0, 1.0 - (store["age"] - 8.5) / 0.5)
    if store["age"] > 9.0:
        store["i"] = (store["i"] + 1) % len(CYCLE)
        store["age"] = 0.05
        store.pop("d", None)
        store.pop("bits", None)
        store.pop("dust", None)
        store.pop("shots", None)
        fade = 0.12
    if store["age"] < 0.45:
        fade = max(fade, store["age"] / 0.45)
    PAINTS[CYCLE[store["i"]]](self, dt, canvas)
    if fade < 0.999:
        for i, v in enumerate(canvas.pixels):
            canvas.pixels[i] = clamp(v * fade)


# ----- tte / ttfx screensaver takes -----------------------------------------

def _beams(self, dt, canvas):
    canvas.clear(8)
    _paint_word(canvas, 40)
    for k in range(3):
        y = int((self.t * (11 + k * 3) + k * 9) % (HEIGHT + 6)) - 2
        for x in range(WIDTH):
            canvas.blend(x, y, 255)
            canvas.blend(x, y - 1, 120)
            canvas.blend(x, y + 1, 70)


def _blackhole(self, dt, canvas):
    canvas.clear(0)
    cx, cy = 4.0, 16.5 + 2 * math.sin(self.t * 0.4)
    for y in range(HEIGHT):
        for x in range(WIDTH):
            dx, dy = x - cx, y - cy
            ang = math.atan2(dy, dx) + self.t * 1.6
            r = math.hypot(dx, dy * 0.5) + 0.01
            v = 18 + 200 * (0.5 + 0.5 * math.sin(ang * 3 - r * 1.4)) * math.exp(-r * 0.22)
            canvas.set(x, y, clamp(v))
    canvas.set(4, int(cy), 8)


def _bubbles(self, dt, canvas):
    drops = self.store.setdefault("d", [])
    if self.rng.random() < 0.12:
        drops.append([self.rng.uniform(0, WIDTH), HEIGHT + 1.0, self.rng.uniform(6, 12), self.rng.uniform(0.8, 1.6)])
    canvas.clear(6)
    keep = []
    for x, y, vy, r in drops:
        y -= vy * dt
        x += math.sin(self.t * 2 + y) * 0.4 * dt
        if y > -2:
            canvas.blend(int(x), int(y), 210)
            canvas.blend(int(x), int(y) - 1, 80)
            keep.append([x, y, vy, r])
    self.store["d"] = keep[-14:]


def _burn(self, dt, canvas):
    canvas.clear(0)
    front = (self.t * 5.5) % (HEIGHT + 8) - 2
    for y in range(HEIGHT):
        heat = math.exp(-((y - front) ** 2) / 18.0)
        ember = 0.15 + 0.08 * math.sin(self.t * 3.1 + y * 0.4)
        for x in range(WIDTH):
            canvas.set(x, y, clamp(20 + (180 * heat + 40 * ember) * (0.7 + 0.3 * ((x + y) % 3 == 0))))
    _paint_word(canvas, 90)


def _crumble(self, dt, canvas):
    dust = self.store.setdefault("dust", [])
    phase = (self.t * 0.12) % 1.0
    canvas.clear(0)
    if phase < 0.45:
        _paint_word(canvas, 220)
        if self.rng.random() < 0.25:
            x, y = self.rng.choice(WORD)
            dust.append([float(x), float(y), self.rng.uniform(4, 10)])
    keep = []
    for x, y, vy in dust:
        y += vy * dt
        if y < HEIGHT:
            canvas.blend(int(x), int(y), 160)
            keep.append([x, y, vy])
    self.store["dust"] = keep[-40:]
    if phase > 0.7:
        reveal = (phase - 0.7) / 0.3
        n = int(len(WORD) * reveal)
        for x, y in WORD[:n]:
            canvas.blend(x, y, 230)


def _decrypt(self, dt, canvas):
    canvas.clear(0)
    lock = min(1.0, self.t * 0.08)
    n = int(len(WORD) * lock)
    for i, (x, y) in enumerate(WORD):
        if i < n:
            canvas.blend(x, y, 230)
        else:
            if (int(self.t * 6) + i * 3) % 4 == 0:
                canvas.blend(self.rng.randrange(WIDTH), y, 90)
            canvas.blend(x, y, 40)


def _fireworks(self, dt, canvas):
    shots = self.store.setdefault("shots", [])
    if self.rng.random() < 0.06 and len(shots) < 3:
        shots.append([self.rng.uniform(1, WIDTH - 2), HEIGHT - 1.0, self.rng.uniform(-18, -12), False, 0.0])
    canvas.clear(0)
    keep = []
    for x, y, vy, boom, age in shots:
        if not boom:
            y += vy * dt
            vy += 14 * dt
            canvas.blend(int(x), int(y), 240)
            if vy >= -1:
                boom, age = True, 0.0
        else:
            age += dt
            n = 7
            for i in range(n):
                ang = i * math.tau / n
                canvas.blend(int(x + math.cos(ang) * age * 7), int(y + math.sin(ang) * age * 9), clamp(200 - age * 160))
            if age > 1.1:
                continue
        keep.append([x, y, vy, boom, age])
    self.store["shots"] = keep


def _highlight(self, dt, canvas):
    canvas.clear(0)
    _paint_word(canvas, 90)
    y = int((self.t * 9) % HEIGHT)
    for x in range(WIDTH):
        canvas.blend(x, y, 255)
        canvas.blend(x, y - 1, 80)


def _laseretch(self, dt, canvas):
    canvas.clear(0)
    n = int(min(len(WORD), self.t * 8))
    for x, y in WORD[:n]:
        canvas.blend(x, y, 210)
    if n < len(WORD):
        x, y = WORD[n]
        canvas.blend(x, y, 255)
        for yy in range(y):
            canvas.blend(x, yy, 30)


def _matrix(self, dt, canvas):
    heads = self.store.setdefault("d", [self.rng.uniform(-HEIGHT, HEIGHT) for _ in range(WIDTH)])
    canvas.clear(0)
    for x in range(WIDTH):
        heads[x] += (10 + x * 1.1) * dt
        if heads[x] > HEIGHT + 8:
            heads[x] = -self.rng.uniform(2, 12)
        h = heads[x]
        for i in range(9):
            canvas.blend(x, int(h) - i, clamp(240 - i * 24))
        canvas.blend(x, int(h), 255)


def _pour(self, dt, canvas):
    canvas.clear(0)
    col = int(self.t * 1.3) % WIDTH
    h = min(HEIGHT, int((self.t * 7) % (HEIGHT + 4)))
    for y in range(HEIGHT - h, HEIGHT):
        canvas.blend(col, y, 210)
    for x in range(col):
        for y in range(HEIGHT):
            canvas.blend(x, y, 50)
    _paint_word(canvas, 90)


def _print(self, dt, canvas):
    canvas.clear(0)
    n = int(self.t * 6) % (len(WORD) + 8)
    for i, (x, y) in enumerate(WORD):
        if i < n:
            canvas.blend(x, y, 230)
    if 0 <= n < len(WORD):
        canvas.blend(WORD[n][0], WORD[n][1], 80 + int(80 * (0.5 + 0.5 * math.sin(self.t * 8))))


def _rain(self, dt, canvas):
    drops = self.store.setdefault("d", [])
    if self.rng.random() < 0.35:
        drops.append([self.rng.randrange(WIDTH), -1.0, 14 + self.rng.random() * 10])
    canvas.clear(4)
    keep = []
    for x, y, vy in drops:
        y += vy * dt
        if y < HEIGHT:
            canvas.blend(int(x), int(y), 200)
            canvas.blend(int(x), int(y) - 1, 70)
            keep.append([x, y, vy])
    self.store["d"] = keep[-20:]


def _rings(self, dt, canvas):
    canvas.clear(0)
    cx, cy = 4.0, 16.5
    for k in range(4):
        r = (self.t * 5 + k * 4) % 18
        for y in range(HEIGHT):
            for x in range(WIDTH):
                d = math.hypot(x - cx, (y - cy) * 0.5)
                if abs(d - r) < 0.85:
                    canvas.blend(x, y, clamp(210 - k * 30))


def _spotlights(self, dt, canvas):
    canvas.clear(8)
    _paint_word(canvas, 35)
    for i in range(2):
        x = 4 + 3 * math.sin(self.t * (0.7 + i * 0.3) + i)
        y = 8 + 16 * (0.5 + 0.5 * math.sin(self.t * (0.5 + i * 0.2)))
        for yy in range(HEIGHT):
            for xx in range(WIDTH):
                d = math.hypot(xx - x, (yy - y) * 0.6)
                canvas.blend(xx, yy, clamp(180 * math.exp(-d * d * 0.55)))


def _swarm(self, dt, canvas):
    swarm = self.store.setdefault(
        "d",
        [[self.rng.uniform(0, WIDTH), self.rng.uniform(0, HEIGHT), 0.0, 0.0] for _ in range(12)],
    )
    canvas.clear(0)
    tx = 4 + 2 * math.sin(self.t * 0.6)
    ty = 16 + 8 * math.sin(self.t * 0.4)
    for p in swarm:
        p[2] += (tx - p[0]) * 3 * dt
        p[3] += (ty - p[1]) * 3 * dt
        p[2] *= 0.92
        p[3] *= 0.92
        p[0] = (p[0] + p[2] * dt) % WIDTH
        p[1] = min(HEIGHT - 1, max(0, p[1] + p[3] * dt))
        canvas.blend(int(p[0]), int(p[1]), 230)


def _sweep(self, dt, canvas):
    canvas.clear(0)
    y = int((self.t * 8) % (HEIGHT * 2))
    if y >= HEIGHT:
        y = 2 * HEIGHT - y
        _paint_word(canvas, 220)
        for yy in range(y):
            for x in range(WIDTH):
                canvas.blend(x, yy, 30)
    else:
        _paint_word(canvas, 50)
        for yy in range(y):
            for x, wy in WORD:
                if wy == yy:
                    canvas.blend(x, yy, 230)


def _synthgrid(self, dt, canvas):
    canvas.clear(0)
    for x in range(0, WIDTH, 2):
        for y in range(HEIGHT):
            canvas.set(x, y, 28)
    for y in range(0, HEIGHT, 4):
        for x in range(WIDTH):
            canvas.set(x, y, 40)
    cell = int(self.t * 3) % 18
    cy, cx = (cell // 3) * 4, (cell % 3) * 3
    for y in range(cy, min(HEIGHT, cy + 4)):
        for x in range(cx, min(WIDTH, cx + 3)):
            canvas.set(x, y, 160)
    _paint_word(canvas, 230)


def _vhstape(self, dt, canvas):
    canvas.clear(0)
    _paint_word(canvas, 180)
    roll = int(self.t * 3) % HEIGHT
    for x in range(WIDTH):
        canvas.blend(x, roll, 70)
        canvas.blend(x, (roll + 1) % HEIGHT, 40)
    jitter = int(math.sin(self.t * 1.4) * 1.2)
    if jitter:
        row = (roll + 8) % HEIGHT
        for x, y in WORD:
            if y == row:
                canvas.blend((x + jitter) % WIDTH, y, 200)


def _waves(self, dt, canvas):
    for y in range(HEIGHT):
        for x in range(WIDTH):
            v = 40 + 90 * (0.5 + 0.5 * math.sin(self.t * 1.3 + y * 0.28 + x * 0.5))
            canvas.set(x, y, clamp(v))
    _paint_word(canvas, 230)


def _wipe(self, dt, canvas):
    canvas.clear(0)
    y = int((self.t * 7) % (HEIGHT + 2))
    for yy in range(y):
        for x in range(WIDTH):
            canvas.set(x, yy, 24)
    for x, wy in WORD:
        if wy < y:
            canvas.blend(x, wy, 230)


# ----- mixed-in loop styles --------------------------------------------------

def _pendulum(self, dt, canvas):
    canvas.clear(0)
    _paint_word(canvas, 32)
    ang = math.sin(self.t * 1.15) * 0.62
    for dist in range(0, 30):
        x = 4 + math.sin(ang) * dist * 0.26
        y = dist * 1.05
        canvas.blend(int(round(x)), int(y), clamp(28 + dist * 5))
    bob_x = 4 + math.sin(ang) * 7.2
    bob_y = 27
    canvas.blend(int(round(bob_x)), int(bob_y), 255)
    canvas.blend(int(round(bob_x)), int(bob_y) - 1, 160)
    canvas.blend(int(round(bob_x)) - 1, int(bob_y), 110)
    canvas.blend(int(round(bob_x)) + 1, int(bob_y), 110)


def _helix(self, dt, canvas):
    canvas.clear(0)
    _paint_word(canvas, 28)
    for y in range(HEIGHT):
        a = y * 0.45 - self.t * 2.0
        x1 = 4 + 3.2 * math.sin(a)
        x2 = 4 + 3.2 * math.sin(a + math.pi)
        canvas.blend(int(round(x1)), y, 240)
        canvas.blend(int(round(x2)), y, 170)
        if int(y + self.t * 6) % 5 == 0:
            lo, hi = sorted((x1, x2))
            for x in range(int(lo) + 1, int(hi)):
                canvas.blend(x, y, 50)


def _scanner(self, dt, canvas):
    canvas.clear(0)
    _paint_word(canvas, 40)
    span = HEIGHT - 1
    cycle = (self.t * 10) % (span * 2)
    pos = cycle if cycle <= span else (span * 2 - cycle)
    for y in range(HEIGHT):
        dist = abs(y - pos)
        if dist > 7:
            continue
        v = 230 * (1.0 - dist / 7) ** 2
        for x in range(WIDTH):
            edge = 1.0 if x in (0, WIDTH - 1) else 0.8
            canvas.blend(x, y, clamp(v * edge))


def _fountain(self, dt, canvas):
    drops = self.store.setdefault("d", [])
    if self.rng.random() < 0.28:
        drops.append(
            [
                4.0 + self.rng.uniform(-0.5, 0.5),
                float(HEIGHT - 1),
                self.rng.uniform(-3.2, 3.2),
                self.rng.uniform(-26, -14),
            ]
        )
    canvas.clear(0)
    _paint_word(canvas, 30)
    keep = []
    for x, y, vx, vy in drops:
        vy += 32 * dt
        x += vx * dt
        y += vy * dt
        if 0 <= y < HEIGHT:
            canvas.blend(int(x), int(y), 220)
            keep.append([x, y, vx, vy])
    self.store["d"] = keep[-28:]
    for x in range(3, 6):
        canvas.blend(x, HEIGHT - 1, 90)


# ----- OS marks --------------------------------------------------------------

# 3-wide panes, 1-px cross mullion, 1-px side margin. 7+1+7 rows of vertical
# presence so the emblem reads on the tall 9×34 well.
WINDOWS_LEFT = (1, 2, 3)
WINDOWS_RIGHT = (5, 6, 7)
WINDOWS_TOP = tuple(range(9, 16))
WINDOWS_BOTTOM = tuple(range(17, 24))
WINDOWS_MULLION_X = 4
WINDOWS_MULLION_Y = 16

# Pixel-art Tux. @ body, # mid, + beak, : belly, E eye. 9×16, feet on the last rows.
TUX = (
    "..#####..",
    ".#######.",
    "##E###E##",
    "#########",
    ".##+++##.",
    "..##+##..",
    "...###...",
    "..#####..",
    ".##:::##.",
    "##:::::##",
    "##:::::##",
    ".##:::##.",
    "..#####..",
    ".##...##.",
    "###...###",
    "##.....##",
)
TUX_EYES = ((2, 2), (6, 2))

# True Apple silhouette: angled leaf, solid body, concave bite on the right.
APPLE = (
    "......#..",
    ".....##..",
    "....##...",
    "..#####..",
    ".#######.",
    "########.",
    "#######..",
    "#####....",
    "######...",
    "#######..",
    "########.",
    ".#######.",
    "..#####..",
    "...###...",
)

# Symmetric Arch chevron with a clean inner cutout. Drawn, not stamped, so
# left/right stay mirrored around x=4. The ridge widens quickly so the mark
# reads as the Arch A, not a bottle.
ARCH_PEAK = 8
ARCH_BASE = 26


def _tone_char(ch: str) -> int:
    return {"@": 230, "#": 190, "+": 255, ":": 150, "*": 140, "E": 40, ".": 0, " ": 0}.get(ch, 0)


def _stamp_subpixel(canvas, rows: tuple[str, ...], ox: float, oy: int, tones: dict[str, int] | None = None) -> None:
    """Stamp a sprite with a fractional x offset so motion is a brightness slide, not a 1-px hop."""
    palette = tones or {}
    nearest = int(round(ox))
    frac = ox - nearest
    ghost = abs(frac)
    ghost_dir = 1 if frac > 0 else -1
    for dy, row in enumerate(rows):
        y = oy + dy
        for dx, ch in enumerate(row):
            value = palette.get(ch, _tone_char(ch))
            if value <= 0:
                continue
            canvas.blend(nearest + dx, y, value)
            if ghost > 0.04:
                canvas.blend(nearest + dx + ghost_dir, y, clamp(value * ghost * 0.55))


def _windows(self, dt, canvas):
    """Four-pane Windows emblem with a 1-px cross and a diagonal light wave."""
    canvas.clear(0)
    wave_t = self.t * 1.15
    breath = 0.88 + 0.12 * math.sin(self.t * 0.65)
    panes = (
        (WINDOWS_LEFT, WINDOWS_TOP),
        (WINDOWS_RIGHT, WINDOWS_TOP),
        (WINDOWS_LEFT, WINDOWS_BOTTOM),
        (WINDOWS_RIGHT, WINDOWS_BOTTOM),
    )
    for xs, ys in panes:
        for y in ys:
            for x in xs:
                diag = 0.5 + 0.5 * math.sin(wave_t - (x + y) * 0.42)
                canvas.set(x, y, clamp((118 + 122 * diag) * breath))
    mullion = clamp(36 + 18 * (0.5 + 0.5 * math.sin(self.t * 0.8)))
    for y in WINDOWS_TOP + (WINDOWS_MULLION_Y,) + WINDOWS_BOTTOM:
        canvas.set(WINDOWS_MULLION_X, y, mullion)
    for x in WINDOWS_LEFT + (WINDOWS_MULLION_X,) + WINDOWS_RIGHT:
        canvas.set(x, WINDOWS_MULLION_Y, mullion)


def _linux(self, dt, canvas):
    canvas.clear(0)
    sway = 0.28 * math.sin(self.t * 0.85)
    oy = 9
    blink = (self.t % 3.6) < 0.16
    tones = {"E": 150 if blink else 28, "#": 196, "+": 245, ":": 172}
    _stamp_subpixel(canvas, TUX, sway, oy, tones)
    eye_x = int(round(sway))
    for ex, ey in TUX_EYES:
        canvas.set(ex + eye_x, oy + ey, 150 if blink else 18)


def _arch(self, dt, canvas):
    """Symmetric Arch chevron: filled ridge, clean inner cutout, upward shimmer."""
    canvas.clear(0)
    peak, base = ARCH_PEAK, ARCH_BASE
    span = base - peak
    shimmer = peak + (0.5 + 0.5 * math.sin(self.t * 0.7)) * span
    pulse = 0.92 + 0.08 * math.sin(self.t * 1.05)
    # Reach full 9-px width in the first third, then hold the legs.
    widen = 7
    hole_top = peak + 5
    for y in range(peak, base + 1):
        half = min(4, int(round((y - peak) * 4.0 / widen)))
        dist = abs(y - shimmer)
        glow = math.exp(-(dist * dist) / 12.0)
        fill = clamp((86 + 154 * glow) * pulse)
        hole_half = 0
        if y >= hole_top:
            hole_half = min(2, 1 + (y - hole_top) // 4)
        for x in range(4 - half, 4 + half + 1):
            if hole_half > 0 and abs(x - 4) < hole_half:
                continue
            edge = abs(x - 4) == half
            canvas.set(x, y, fill if edge or half <= 1 else clamp(fill * 0.78))
    canvas.set(4, peak, 255)


def _mac(self, dt, canvas):
    canvas.clear(0)
    oy = 10
    _stamp(canvas, APPLE, 0, oy)
    # Continuous diagonal specular: a bright band along x+y, wrapping smoothly.
    travel = (self.t * 7.5) % 22.0
    for dy, row in enumerate(APPLE):
        y = oy + dy
        for dx, ch in enumerate(row):
            if ch in " .":
                continue
            band = abs((dx + dy) - travel)
            if band > 1.6:
                continue
            shine = 255 if band < 0.7 else 230
            canvas.blend(dx, y, shine)


PAINTS = {
    "beams": _beams,
    "matrix": _matrix,
    "decrypt": _decrypt,
    "pour": _pour,
    "fireworks": _fireworks,
    "waves": _waves,
    "synthgrid": _synthgrid,
    "wipe": _wipe,
    "rings": _rings,
    "spotlights": _spotlights,
    "blackhole": _blackhole,
    "vhstape": _vhstape,
    "pendulum": _pendulum,
    "helix": _helix,
    "scanner": _scanner,
    "fountain": _fountain,
}

# Twenty-eight screensaver wells. OS marks live in OS_SPECS with their own kinds.
SPECS = [
    ("om-screensaver", "Omarchy Screensaver", "Cycles tte-style effects mixed with a few loop motions, the way Omarchy's idle screensaver does.", _screensaver),
    ("om-omarchy", "Omarchy", "OMARCHY sideways, first letter at the bottom, reading toward the top.", _omarchy_word),
    ("om-mark", "Omarchy Mark", "A slow ring — the O, not a wallpaper.", _omarchy_mark),
    ("om-beams", "Omarchy Beams", "Scanlines travel the well and light the letters behind them.", _beams),
    ("om-matrix", "Omarchy Matrix", "Screensaver digital rain on the 9×34 well.", _matrix),
    ("om-decrypt", "Omarchy Decrypt", "Movie-style scramble that locks onto OMARCHY.", _decrypt),
    ("om-pour", "Omarchy Pour", "Columns pour in from the top, tte-style.", _pour),
    ("om-fireworks", "Omarchy Fireworks", "A few sparse sparks climb and bloom — no strobe.", _fireworks),
    ("om-waves", "Omarchy Waves", "Sine wash behind the stacked word.", _waves),
    ("om-synthgrid", "Omarchy Synth Grid", "A grid fills block by block, then the word holds.", _synthgrid),
    ("om-wipe", "Omarchy Wipe", "A downward wipe leaves OMARCHY behind.", _wipe),
    ("om-rings", "Omarchy Rings", "Concentric rings expand down the well.", _rings),
    ("om-spotlights", "Omarchy Spotlights", "Two soft spots wander over the glyph.", _spotlights),
    ("om-blackhole", "Omarchy Black Hole", "The well shears around a dark center.", _blackhole),
    ("om-vhstape", "Omarchy VHS Tape", "Slow tracking roll — not a flicker.", _vhstape),
    ("om-rain", "Omarchy Rain", "Screensaver rain, sparse enough for the matrix.", _rain),
    ("om-print", "Omarchy Print", "The word types itself, cell by cell.", _print),
    ("om-crumble", "Omarchy Crumble", "Letters dust apart, then vacuum back together.", _crumble),
    ("om-bubbles", "Omarchy Bubbles", "Bubbles float up and pop off the top.", _bubbles),
    ("om-burn", "Omarchy Burn", "A slow ember front climbs the well.", _burn),
    ("om-highlight", "Omarchy Highlight", "A specular bar runs over the stacked word.", _highlight),
    ("om-laseretch", "Omarchy Laser Etch", "A beam etches OMARCHY one cell at a time.", _laseretch),
    ("om-sweep", "Omarchy Sweep", "A bar reveals the word, then colors it on the way back.", _sweep),
    ("om-swarm", "Omarchy Swarm", "A flock of motes hunts a wandering point.", _swarm),
    ("om-pendulum", "Omarchy Pendulum", "A loop-style bob swings over the sideways word.", _pendulum),
    ("om-helix", "Omarchy Helix", "A double helix twists through the branded well.", _helix),
    ("om-scanner", "Omarchy Scanner", "A comet bar sweeps the length of the module.", _scanner),
    ("om-fountain", "Omarchy Fountain", "Sparks climb from the base and fall back as glitter.", _fountain),
]

OS_SPECS = [
    ("om-windows", "Windows", "The four-pane emblem, 1-px cross, diagonal light wave.", _windows, "windows"),
    ("om-linux", "Linux", "Pixel-art Tux with a real blink and a smooth waddle.", _linux, "linux"),
    ("om-arch", "Arch", "The Arch chevron — symmetric ridge, inner cutout, upward shimmer.", _arch, "arch"),
    ("om-mac", "Mac", "A true bitten apple with a diagonal specular glint.", _mac, "mac"),
]


def factories() -> dict[str, type]:
    table = {anim_id: formula(anim_id, name, blurb, paint, kind="omarchy") for anim_id, name, blurb, paint in SPECS}
    for anim_id, name, blurb, paint, kind in OS_SPECS:
        table[anim_id] = formula(anim_id, name, blurb, paint, kind=kind)
    return table


def animation_ids() -> list[str]:
    return [item[0] for item in SPECS] + [item[0] for item in OS_SPECS]
