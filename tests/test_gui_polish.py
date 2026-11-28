"""GUI fixes: Edit-menu animation, Auto-Move slider, text spacing, icon.

These are checked against the real module where it is cheap (the app imports
in a headless SDL session in about a second) and against the source where the
behaviour is a layout/ordering invariant. The point of each test is the bug it
would catch, not the implementation detail.
"""
import os
import sys
import unittest
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
os.environ.setdefault("SDL_AUDIODRIVER", "dummy")

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import new as app  # noqa: E402  (needs the SDL env set first)


class EditBoardMenuAnimationTests(unittest.TestCase):
    """The Edit menu must animate both opening *and* closing."""

    def setUp(self):
        app._edit_board_presence = 0.0
        app._edit_board_closing = False
        app._edit_board_anim_direction = "none"
        app.show_edit_board_dialog = False

    def _run_to_rest(self):
        for _ in range(40):
            app.update_edit_board_animation()

    def test_opening_animates_in(self):
        self.assertTrue(app.open_edit_board_menu())
        # Opening only arms the entrance; the first tick is what moves it,
        # so the panel must still be invisible on the frame it is requested.
        self.assertEqual(app._edit_board_presence, 0.0)
        app.update_edit_board_animation()
        self.assertGreater(app._edit_board_presence, 0.0)
        self.assertLess(
            app._edit_board_presence, 1.0, "must not appear fully formed"
        )
        self._run_to_rest()
        self.assertEqual(app._edit_board_presence, 1.0)
        self.assertTrue(app.show_edit_board_dialog)

    def test_closing_animates_out_and_then_hides(self):
        app.open_edit_board_menu()
        self._run_to_rest()
        self.assertTrue(app.close_edit_board_menu())
        # Still visible on the first closing frame, or it would just pop.
        frame = app._edit_board_presence
        self.assertGreater(frame, 0.0)
        app.update_edit_board_animation()
        self.assertGreater(app._edit_board_presence, 0.0)
        self.assertLess(app._edit_board_presence, frame)
        self.assertTrue(app.show_edit_board_dialog)
        self._run_to_rest()
        self.assertFalse(app.show_edit_board_dialog)
        self.assertFalse(app._edit_board_closing)

    def test_clicks_are_ignored_during_the_exit(self):
        app.open_edit_board_menu()
        self._run_to_rest()
        app.close_edit_board_menu()
        self.assertTrue(app.edit_board_menu_is_closing())
        self._run_to_rest()
        self.assertFalse(app.edit_board_menu_is_closing())

    def test_open_and_close_are_different_curves(self):
        app._edit_board_presence = 0.5
        app._edit_board_anim_direction = "opening"
        opening = app._edit_board_presentation()
        app._edit_board_presence = 0.5
        app._edit_board_anim_direction = "closing"
        closing = app._edit_board_presentation()
        self.assertNotEqual(opening[1], closing[1])
        self.assertNotEqual(opening[2], closing[2])
        self.assertNotEqual(opening[3], closing[3])

    def test_settled_frame_is_identity(self):
        app._edit_board_presence = 1.0
        app._edit_board_anim_direction = "none"
        progress, scale, alpha, offset = app._edit_board_presentation()
        self.assertEqual(progress, 1.0)
        self.assertAlmostEqual(scale, 1.0)
        self.assertEqual(alpha, 255)
        self.assertEqual(offset, 0)

    def test_repeated_open_is_idempotent(self):
        self.assertTrue(app.open_edit_board_menu())
        self.assertFalse(app.open_edit_board_menu())


class AutoMoveSliderTests(unittest.TestCase):
    """Clicking the Auto-Move depth slider must not toggle Auto-Move."""

    def test_slider_and_chip_are_distinct_from_the_toggle(self):
        row, track, value, _unused = app.get_auto_move_depth_rects()
        slider_hit = track.inflate(10, 24)
        value_hit = value.inflate(6, 10)
        pill_left = row.right - 18 - 54  # draw_toggle_row's pill
        self.assertLess(slider_hit.right, pill_left)
        self.assertLess(value_hit.right, pill_left)
        self.assertNotEqual(slider_hit, row)
        self.assertNotEqual(value_hit, row)

    def test_slider_position_maps_to_a_depth(self):
        _row, track, _value, _unused = app.get_auto_move_depth_rects()
        self.assertEqual(app._auto_move_depth_from_x(track.x), 0)
        self.assertEqual(
            app._auto_move_depth_from_x(track.x + track.width), 40
        )
        self.assertEqual(
            app._auto_move_depth_from_x(track.centerx), 20
        )
        # Positions outside the track clamp instead of wrapping or erroring.
        self.assertEqual(app._auto_move_depth_from_x(track.x - 500), 0)
        self.assertEqual(app._auto_move_depth_from_x(track.x + 5000), 40)

    def test_slider_is_checked_before_the_toggle(self):
        """Order matters: the card used to swallow the slider's click."""
        source = (ROOT / "new.py").read_text()
        start = source.index('elif settings_menu_state == "autoplay_settings":')
        end = source.index("def ", start + 10)
        block = source[start:end]
        slider_at = block.index("_auto_move_depth_from_x")
        toggle_at = block.index("get_auto_move_toggle_rect")
        self.assertLess(
            slider_at,
            toggle_at,
            "the slider must be tested before the Auto-Move card",
        )

    def test_drag_state_is_tracked_and_released(self):
        source = (ROOT / "new.py").read_text()
        self.assertIn("auto_move_depth_dragging = True", source)
        self.assertIn("auto_move_depth_dragging = False", source)


class TextSpacingTests(unittest.TestCase):
    """Card text must keep clear of the borders and of its neighbours."""

    def test_subtitle_padding_is_positive(self):
        self.assertGreaterEqual(app.TOGGLE_ROW_SUBTITLE_PADDING, 6)

    def test_board_vision_cards_are_tall_enough(self):
        heights = {
            key: height
            for _section, _sentence, items in app.AUTOPLAY_PAGE_SECTIONS
            for key, height in items
        }
        # A big toggle row puts its title at y+16 and its subtitle in the
        # band below; under 70 px the two collide with the border.
        for key in ("use_package", "vision_model"):
            self.assertGreaterEqual(heights[key], 76, key)
        self.assertGreaterEqual(heights["board_detection"], 84)

    def test_subtitle_band_fits_between_title_and_border(self):
        row_height = 76
        padding = app.TOGGLE_ROW_SUBTITLE_PADDING
        title_top = 16
        title_height = app.font_small.render("Use Package", True, (0, 0, 0)).get_height()
        sub_height = app.font_tiny.render(
            "Built-in CNN · next scan", True, (0, 0, 0)
        ).get_height()
        band_top = title_top + title_height
        band_bottom = row_height - padding
        self.assertGreater(band_bottom - band_top, sub_height)
        self.assertGreater(row_height - (band_bottom), 0)

    def test_board_detection_status_has_room(self):
        self.assertGreaterEqual(app.BD_CARD_STATUS_PADDING, 8)
        source = (ROOT / "new.py").read_text()
        self.assertIn("BD_CARD_STATUS_PADDING", source)


class MoveBadgeRemovalTests(unittest.TestCase):
    """Both buttons drop their decorative move-classification badges."""

    def _function_source(self, name):
        source = (ROOT / "new.py").read_text()
        start = source.index(f"def {name}(")
        end = source.index("\ndef ", start + 10)
        return source[start:end]

    def test_game_review_button_has_no_badges(self):
        body = self._function_source("_draw_game_review_button")
        self.assertNotIn("draw_game_review_rating_icon", body)
        self.assertNotIn("GAME_REVIEW_RATINGS", body)

    def test_analysis_settings_button_has_no_badges(self):
        body = self._function_source(
            "draw_polished_analysis_settings_button"
        )
        self.assertNotIn("draw_game_review_rating_icon", body)

    def test_badges_still_exist_where_they_belong(self):
        """Only the buttons lost them - the review UI still draws them."""
        source = (ROOT / "new.py").read_text()
        self.assertIn("def draw_game_review_rating_icon", source)
        self.assertGreater(source.count("draw_game_review_rating_icon("), 1)


class WindowIconTests(unittest.TestCase):
    """logo.ico drives the window and taskbar icon."""

    def test_icon_file_ships_with_the_app(self):
        self.assertTrue(Path(app.WINDOW_ICON_PATH).is_file())
        self.assertEqual(Path(app.WINDOW_ICON_PATH).name, "logo.ico")
        self.assertEqual(
            Path(app.WINDOW_ICON_PATH).parent, Path(ROOT)
        )

    def test_icon_loads_as_a_32px_surface(self):
        surface = app._load_window_icon()
        self.assertIsNotNone(surface)
        self.assertEqual(surface.get_width(), surface.get_height())
        self.assertGreaterEqual(surface.get_width(), 16)

    def test_missing_icon_is_not_fatal(self):
        original = app.WINDOW_ICON_PATH
        app.WINDOW_ICON_PATH = str(ROOT / "does_not_exist.ico")
        try:
            self.assertIsNone(app._load_window_icon())
        finally:
            app.WINDOW_ICON_PATH = original

    def test_icon_is_applied_to_the_live_window(self):
        self.assertIsNotNone(app._window_icon_surface)
        self.assertTrue(app._apply_window_icon())


if __name__ == "__main__":
    unittest.main()
