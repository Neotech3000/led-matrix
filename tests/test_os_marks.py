import unittest

from matrix_deck import HEIGHT, WIDTH
from matrix_deck.anim import create_animation
from matrix_deck.canvas import Canvas
from matrix_deck.omarchy import APPLE, TUX, TUX_EYES, WINDOWS_LEFT, WINDOWS_MULLION_X, WINDOWS_RIGHT


def _frame(anim_id: str, t: float = 0.4) -> Canvas:
    anim = create_animation(anim_id)
    canvas = Canvas()
    anim.step(t, canvas)
    return canvas


def _lit(canvas: Canvas, threshold: int = 20) -> list[tuple[int, int, int]]:
    cells = []
    for y in range(HEIGHT):
        for x in range(WIDTH):
            value = canvas.get(x, y)
            if value >= threshold:
                cells.append((x, y, value))
    return cells


class OsMarkTests(unittest.TestCase):
    def test_os_frames_stay_on_the_9x34_well(self):
        for anim_id in ("om-windows", "om-linux", "om-arch", "om-mac"):
            canvas = _frame(anim_id, 1.1)
            self.assertEqual(len(canvas.pixels), WIDTH * HEIGHT)
            self.assertTrue(all(0 <= value <= 255 for value in canvas.pixels), anim_id)
            self.assertGreater(sum(canvas.pixels), 800, anim_id)
            self.assertGreater(max(canvas.pixels), 80, anim_id)
            self.assertLess(sum(1 for value in canvas.pixels if value > 12), WIDTH * HEIGHT, anim_id)

    def test_windows_is_a_four_pane_emblem_with_a_cross_mullion(self):
        canvas = _frame("om-windows", 0.6)
        pane_means = []
        for xs, ys in (
            (WINDOWS_LEFT, range(9, 16)),
            (WINDOWS_RIGHT, range(9, 16)),
            (WINDOWS_LEFT, range(17, 24)),
            (WINDOWS_RIGHT, range(17, 24)),
        ):
            values = [canvas.get(x, y) for y in ys for x in xs]
            pane_means.append(sum(values) / len(values))
            self.assertGreater(min(values), 40)
        mullion = [canvas.get(WINDOWS_MULLION_X, y) for y in range(9, 24)]
        self.assertLess(sum(mullion) / len(mullion), min(pane_means) - 20)
        self.assertEqual(canvas.get(0, 12), 0)
        self.assertEqual(canvas.get(8, 20), 0)
        self.assertEqual(canvas.get(2, 4), 0)

    def test_mac_is_a_bitten_apple_not_a_donut(self):
        canvas = _frame("om-mac", 0.3)
        apple_rows = APPLE
        oy = 10
        # Body is solid through the middle — the old mark punched a hole here.
        mid_y = oy + 5
        self.assertGreater(canvas.get(3, mid_y), 80)
        self.assertGreater(canvas.get(4, mid_y), 80)
        # Right-side bite: far-right cells go dark while the left stays lit.
        bite_y = oy + 7
        self.assertGreater(canvas.get(1, bite_y), 80)
        self.assertLess(canvas.get(7, bite_y), 40)
        self.assertLess(canvas.get(8, bite_y), 40)
        # Leaf sits above the body, angled toward the top-right.
        self.assertGreater(canvas.get(6, oy), 40)
        self.assertEqual(len(apple_rows[0]), WIDTH)

    def test_linux_tux_has_eyes_beak_belly_feet_and_a_blink(self):
        open_frame = _frame("om-linux", 0.4)
        oy = 9
        left_eye = open_frame.get(TUX_EYES[0][0], oy + TUX_EYES[0][1])
        right_eye = open_frame.get(TUX_EYES[1][0], oy + TUX_EYES[1][1])
        self.assertLess(left_eye, 50)
        self.assertLess(right_eye, 50)
        self.assertGreater(open_frame.get(4, oy + 4), 180)  # beak
        self.assertGreater(open_frame.get(4, oy + 9), 120)  # belly
        self.assertGreater(open_frame.get(1, oy + 15), 80)  # left foot
        self.assertGreater(open_frame.get(7, oy + 15), 80)  # right foot
        blink = _frame("om-linux", 3.62)
        self.assertGreater(blink.get(TUX_EYES[0][0], oy + TUX_EYES[0][1]), 100)
        self.assertGreater(blink.get(TUX_EYES[1][0], oy + TUX_EYES[1][1]), 100)
        self.assertEqual(len(TUX[0]), WIDTH)

    def test_arch_chevron_is_symmetric_with_an_inner_cutout(self):
        canvas = _frame("om-arch", 0.8)
        for y in range(HEIGHT):
            for x in range(WIDTH):
                self.assertEqual(canvas.get(x, y), canvas.get(WIDTH - 1 - x, y), f"asymmetry at {x},{y}")
        peak_y = 8
        self.assertGreater(canvas.get(4, peak_y), 200)
        self.assertEqual(canvas.get(0, peak_y), 0)
        # Legs and a dark inner cutout near the base.
        base_y = 24
        self.assertGreater(canvas.get(1, base_y), 40)
        self.assertGreater(canvas.get(7, base_y), 40)
        self.assertLess(canvas.get(4, base_y), 30)

    def test_os_marks_change_over_time_without_strobing_the_well(self):
        for anim_id in ("om-windows", "om-linux", "om-arch", "om-mac"):
            first = _frame(anim_id, 0.25)
            later = _frame(anim_id, 1.7)
            self.assertNotEqual(list(first.pixels), list(later.pixels), anim_id)
            self.assertLess(abs(sum(first.pixels) - sum(later.pixels)), 20000, anim_id)
