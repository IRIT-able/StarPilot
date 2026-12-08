"""Every rounded card, button, panel and frame has the same corner (shape.RADIUS), or is a full pill (shape.PILL).

(a) A source lint: no file the StarPilot UI shows may call rl.draw_rectangle_rounded* itself (that is how fixed raylib
    roundness fractions crept in, giving one corner per widget size), apart from the icon glyphs in GLYPHS. A pixel radius
    passed to the shape helpers must be RADIUS or PILL, never a number.
(b) Headless renders of the home page (with and without drive stats, both layouts) and the feature settings page, checking
    the radius every rounded draw actually produces.
"""

import ast
from contextlib import ExitStack
from dataclasses import replace
from pathlib import Path
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

from openpilot.starpilot.ui.raylib import rl
from openpilot.starpilot.ui import shape

ROOT = Path(__file__).resolve().parents[3]   # .../openpilot
COVERED = sorted(
  [p for p in (ROOT / "starpilot/ui").rglob("*.py") if "tests" not in p.parts and p.name != "shape.py"] +
  [ROOT / f for f in (
    "selfdrive/ui/layouts/home.py", "selfdrive/ui/layouts/sidebar.py", "selfdrive/ui/layouts/settings/settings.py",
    "selfdrive/ui/onroad/alert_renderer.py", "selfdrive/ui/onroad/augmented_road_view.py", "selfdrive/ui/onroad/cabin_camera_dialog.py",
    "selfdrive/ui/onroad/hud_renderer.py", "selfdrive/ui/widgets/exp_mode_button.py", "selfdrive/ui/widgets/offroad_alerts.py",
    "selfdrive/ui/widgets/pairing_dialog.py", "selfdrive/ui/widgets/prime.py", "selfdrive/ui/widgets/setup.py",
    "system/ui/spinner.py", "system/ui/widgets/button.py", "system/ui/widgets/list_view.py", "system/ui/widgets/nav_widget.py",
    "system/ui/widgets/network.py", "system/ui/widgets/option_dialog.py", "system/ui/widgets/toggle.py")])
# Not covered (not shown by the StarPilot UI on this device): selfdrive/ui/mici/** (comma four layouts),
# selfdrive/ui/layouts/arabesque/** (desktop tools), system/ui/tici_setup.py and system/ui/tici_updater.py (installer/updater).

# Icon glyphs drawn with rounded rectangles: drawings, not cards (file relative to openpilot/, enclosing function).
GLYPHS = {
  ("starpilot/ui/home.py", "draw_jetlink"),                    # Jetlink tablet icon
  ("starpilot/ui/onroad_cem_gauge.py", "_draw_lead_car"),      # car silhouette
  ("starpilot/ui/onroad_cem_gauge.py", "_draw_traffic_light"),
  ("starpilot/ui/onroad_compact_widgets.py", "draw_lead_icon"),
  ("starpilot/ui/onroad_now_playing.py", "_pause"),            # media control glyphs
  ("starpilot/ui/onroad_now_playing.py", "_skip"),
  ("starpilot/ui/onroad_now_playing.py", "_repeat"),
  ("starpilot/ui/onroad_weather.py", "draw_weather_icon"),
}
RAW = ("draw_rectangle_rounded", "draw_rectangle_rounded_lines_ex", "draw_rectangle_rounded_lines")
HELPERS = {"draw_round_fill": 2, "draw_round_stroke": 3, "draw_rounded_fill": 2, "draw_rounded_stroke": 3}   # r's position


def _calls(path):
  tree = ast.parse(path.read_text())
  stack = []

  def visit(node):
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
      stack.append(node.name)
    if isinstance(node, ast.Call):
      name = node.func.attr if isinstance(node.func, ast.Attribute) else node.func.id if isinstance(node.func, ast.Name) else None
      yield node, name, stack[-1] if stack else ""
    for child in ast.iter_child_nodes(node):
      yield from visit(child)
    if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
      stack.pop()
  yield from visit(tree)


class CornerLintTests(unittest.TestCase):
  def test_no_raw_rounded_draws_outside_the_shape_helpers(self):
    found, used_glyphs = [], set()
    for path in COVERED:
      rel = path.relative_to(ROOT).as_posix()
      for node, name, function in _calls(path):
        if name in RAW:
          if (rel, function) in GLYPHS:
            used_glyphs.add((rel, function))
          else:
            found.append(f"{rel}:{node.lineno} in {function}()")
    self.assertEqual(found, [], "draw rounded shapes with shape.draw_round_fill/draw_round_stroke (RADIUS or PILL)")
    self.assertEqual(used_glyphs, GLYPHS, "a GLYPHS entry no longer draws anything rounded: remove it")

  def test_helper_radii_are_radius_or_pill_never_a_number(self):
    found = []
    for path in COVERED:
      rel = path.relative_to(ROOT).as_posix()
      for node, name, function in _calls(path):
        if name not in HELPERS:
          continue
        given = [k.value for k in node.keywords if k.arg in ("r", "radius_px")]
        if len(node.args) > HELPERS[name]:
          given.append(node.args[HELPERS[name]])
        for value in given:
          if isinstance(value, ast.Constant) or (isinstance(value, ast.Name) and value.id not in ("PILL", "RADIUS", "r")):
            found.append(f"{rel}:{node.lineno} {ast.unparse(value)}")
    self.assertEqual(found, [])

  def test_raw_calls_are_only_in_the_shape_module(self):
    for name in ("draw_rectangle_rounded", "draw_rectangle_rounded_lines_ex"):
      self.assertIn(f"rl.{name}(", (ROOT / "starpilot/ui/shape.py").read_text())


def _effective(call):
  rect, roundness = call.args[0], call.args[1]
  return rect, roundness * min(rect.width, rect.height) / 2


class ShapeTests(unittest.TestCase):
  def test_one_pixel_radius_for_every_size(self):
    with patch.object(rl, "draw_rectangle_rounded") as fill, patch.object(rl, "draw_rectangle_rounded_lines_ex") as stroke:
      for w, h in ((40, 40), (75, 40), (493.5, 184), (1005, 895), (1640, 1060), (2160, 1080)):
        rect = rl.Rectangle(10, 10, w, h)
        shape.draw_round_fill(rect, rl.WHITE)
        shape.draw_round_stroke(rect, rl.WHITE, 2)
        self.assertAlmostEqual(_effective(fill.call_args)[1], min(shape.RADIUS, min(w, h) / 2), places=4)
        # The outline is drawn on a rectangle half a pixel larger each side, with the corner half a pixel larger.
        self.assertAlmostEqual(_effective(stroke.call_args)[1], min(shape.RADIUS + 0.5, (min(w, h) + 1) / 2), places=4)
        shape.draw_round_fill(rect, rl.WHITE, shape.PILL)
        self.assertEqual(fill.call_args.args[1], 1.0)

  def test_settings_geometry_no_longer_halves_the_radius(self):
    from openpilot.starpilot.ui import settings_geometry as geometry
    with patch.object(rl, "draw_rectangle_rounded") as fill:
      geometry.draw_rounded_fill(rl.Rectangle(0, 0, 696, 461), rl.WHITE)
      self.assertAlmostEqual(_effective(fill.call_args)[1], shape.RADIUS, places=4)


def _fonts(profile):
  from openpilot.starpilot.ui.presentation import Profile
  profile = profile or Profile.LARGE
  return SimpleNamespace(profile=profile, draw=Mock(),
                         font=lambda role: object(),
                         measure=lambda text, _role, size: SimpleNamespace(width=len(str(text)) * size * .5, height=size),
                         vertical_ink=lambda *_args: (6, 33))


class RenderedCornerTests(unittest.TestCase):
  def setUp(self):
    stack = ExitStack()
    self.addCleanup(stack.close)
    self.fill = stack.enter_context(patch.object(rl, "draw_rectangle_rounded"))
    self.stroke = stack.enter_context(patch.object(rl, "draw_rectangle_rounded_lines_ex"))
    for name in ("draw_rectangle_rec", "draw_rectangle", "draw_rectangle_gradient_ex", "draw_rectangle_gradient_v",
                 "draw_rectangle_gradient_h", "draw_line", "draw_line_ex", "draw_line_v", "draw_circle", "draw_circle_v",
                 "draw_circle_sector", "draw_ring", "draw_triangle", "draw_texture_ex", "draw_texture_pro", "draw_text_ex",
                 "begin_scissor_mode", "end_scissor_mode", "rl_push_matrix", "rl_pop_matrix", "rl_translatef",
                 "begin_blend_mode", "end_blend_mode", "draw_poly", "draw_spline_linear", "draw_triangle_strip",
                 "draw_triangle_fan", "draw_line_strip"):
      if hasattr(rl, name):
        stack.enter_context(patch.object(rl, name))
    for name in ("get_render_width", "get_screen_width", "get_render_height", "get_screen_height"):
      stack.enter_context(patch.object(rl, name, return_value=1))

  def assert_one_radius(self, where, required=True):
    calls = [(c, shape.RADIUS) for c in self.fill.call_args_list] + [(c, shape.RADIUS + 0.5) for c in self.stroke.call_args_list]
    self.assertTrue(calls or not required, f"{where}: nothing rounded was drawn")
    for call, radius in calls:
      rect, effective = _effective(call)
      if call.args[1] == 1.0:
        continue   # a pill: fully round ends
      self.assertAlmostEqual(effective, radius, delta=0.01, msg=f"{where}: corner {effective:.2f} px on {rect.width}x{rect.height}")

  def test_home_page(self):
    from openpilot.starpilot.ui import home
    from openpilot.starpilot.ui.preview_home import reference_state
    from openpilot.starpilot.ui.presentation import Profile
    texture = SimpleNamespace(id=1, width=40, height=40)
    with patch.object(home.HomeView, "_texture", return_value=texture), patch.object(home.HomeView, "_mode_atom"), \
         patch.object(home, "draw_jetlink"), \
         patch.object(home, "draw_moon", create=True), patch.object(home, "draw_mode_banner_gradient", create=True):
      for profile in (Profile.LARGE, Profile.COMPACT):
        for stats in (True, False):
          with self.subTest(profile=profile, stats=stats):
            self.fill.reset_mock()
            self.stroke.reset_mock()
            state = reference_state()
            home.HomeView(_fonts(profile), Path("/nonexistent")).render(state if stats else replace(state, stats=None))
            self.assert_one_radius(f"home {profile} stats={stats}", required=profile == Profile.LARGE)

  def test_feature_settings_page(self):
    from openpilot.starpilot.ui import feature_settings as view
    from openpilot.starpilot.ui.feature_settings_state import FeatureRow, FeatureSettingsState
    rows = (FeatureRow("switch", "Switch", "On", b"1", ("Off", "On"), available=True),
            FeatureRow("number", "Level", "50", available=True, step=5, minimum=0, maximum=100),
            FeatureRow("wifi:test", "Network", "Available", available=True, actions=(("CONNECT", True), ("Forget", True))),
            FeatureRow("choice", "Mode", "Auto", choices=("Off", "Auto", "On"), available=True))
    for expanded in (True, False):
      for editor in (False, True):
        with self.subTest(expanded=expanded, editor=editor):
          self.fill.reset_mock()
          self.stroke.reset_mock()
          state = FeatureSettingsState(rows=rows[1:2] if editor else rows, editor=editor, sidebar_expanded=expanded)
          view.FeatureSettingsView(_fonts(None)).render(state)
          self.assert_one_radius(f"feature settings expanded={expanded} editor={editor}")


if __name__ == "__main__":
  unittest.main()
