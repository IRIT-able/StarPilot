"""Shared visual tokens for the StarPilot on-road control widgets."""

from openpilot.starpilot.ui.raylib import rl
from openpilot.starpilot.ui.shape import draw_round_fill, draw_round_stroke

from openpilot.starpilot.ui.onroad_customization import rgba

# The two left-hand control cards share a visible frame.  Keeping these values
# here prevents the Set Speed and SLC implementations from drifting apart.
CONTROL_WIDTH = 176
SET_SPEED_HEIGHT = 196
SLC_HEIGHT = SET_SPEED_HEIGHT
CONTROL_BORDER_WIDTH = 6
CONTROL_BG = rl.Color(0, 0, 0, 166)
CONTROL_BORDER = rl.Color(196, 205, 208, 180)
# The layout manager has historically anchored the left controls at x + 146.
# Keep that placement stable while making the width explicit and shared.
WIDGET_ANCHOR_OFFSET = 146


# The large screen's top shade: full behind the HUD, then blended out into the camera view by the horizon.
SCRIM_ALPHA, SCRIM_HOLD, SCRIM_END, SCRIM_STEPS = 115, 100, 760, 32


def scrim_alpha(y: float) -> int:
  # Smootherstep has no slope or curvature jump at either end, so no line shows where the fade starts or stops.
  t = min(1., max(0., (y - SCRIM_HOLD) / (SCRIM_END - SCRIM_HOLD)))
  return round(SCRIM_ALPHA * (1 - t * t * t * (t * (6 * t - 15) + 10)))


def draw_top_scrim(rect: rl.Rectangle) -> None:
  """Darken the top of the camera view so the white HUD reads over bright skies."""
  rows = [SCRIM_END * i // SCRIM_STEPS for i in range(SCRIM_STEPS + 1)]
  for top, bottom in zip(rows, rows[1:], strict=False):
    rl.draw_rectangle_gradient_v(int(rect.x), int(rect.y) + top, int(rect.width), bottom - top,
                                 rl.Color(0, 0, 0, scrim_alpha(top)), rl.Color(0, 0, 0, scrim_alpha(bottom)))


def draw_control_card(rect: rl.Rectangle, *, fill: rl.Color = CONTROL_BG,
                      border: rl.Color = CONTROL_BORDER,
                      border_width: float = CONTROL_BORDER_WIDTH) -> None:
  """Draw the common translucent rounded card used by left-hand controls."""
  draw_round_fill(rect, fill)
  draw_round_stroke(rect, border, border_width)


def draw_widget_frame(rect, document, profile, widget):
  fill = rl.Color(*rgba(document, "cardFill", profile, widget))
  border = rl.Color(*rgba(document, "cardBorder", profile, widget))
  if fill.a:
    draw_round_fill(rect, fill)
  if border.a:
    draw_round_stroke(rect, border, 2 if str(profile) == "compact" else 4)
