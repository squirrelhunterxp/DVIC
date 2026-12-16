"""
DVIC v0.2 problem fixers - Squirrel Hunter XP · Claude AI
Pure logic (no hardware), so the simulations drive it exactly like real controllers.

  ButtonFilter  one real button: slow keys -> double-press fix -> flicker fix -> missed-tap fix
  StickShaper   one real stick: dead zone (inner/outer), curve, anti-wobble smoothing,
                mirror filter, quiet drift fix
  TapDoubleHold one button that does 3 jobs: tap / double tap / hold
"""
import math

CURVES = ("straight", "gentle", "aggressive", "s-curve")


class ButtonFilter:
    """
    slow_ms    : must be held this long before it counts (stops bumps / palm rests). 0 = off
    bounce_ms  : DOUBLE-PRESS FIX. A new press closer than this to the last real press is ignored
                 (worn-switch chatter). Press-to-press, so fast mashing (his fastest 104 ms) is safe.
    flicker_ms : while held, a let-go shorter than this is ignored (switch blinking off for an instant)
    stretch_ms : MISSED-TAP FIX. A press always lasts at least this long, so the game sees quick taps.
    """
    __slots__ = ("slow", "bounce", "flicker", "stretch", "out", "raw_since", "last_press",
                 "up_since", "press_start", "bounces", "flickers", "stretched", "_raw")

    def __init__(self, slow_ms=0, bounce_ms=0, flicker_ms=0, stretch_ms=0):
        self.slow = slow_ms / 1000.0
        self.bounce = bounce_ms / 1000.0
        self.flicker = flicker_ms / 1000.0
        self.stretch = stretch_ms / 1000.0
        self.out = False
        self._raw = False
        self.raw_since = 0.0
        self.last_press = -1e9
        self.up_since = None
        self.press_start = 0.0
        self.bounces = self.flickers = self.stretched = 0

    def off(self):
        return not (self.slow or self.bounce or self.flicker or self.stretch)

    def update(self, raw, now):
        if self.off():
            self.out = raw
            return raw
        rising = raw and not self._raw
        if raw != self._raw:
            self._raw = raw
            self.raw_since = now
        if not self.out:
            if raw and now - self.raw_since >= self.slow:
                if now - self.last_press < self.bounce:
                    if rising or self.slow:
                        self.bounces += 1 if rising else 0
                    return False                # chatter: too soon after the last real press
                self.out = True
                self.last_press = self.press_start = now
                self.up_since = None
            return self.out
        # ON
        if raw:
            if self.up_since is not None:
                if now - self.up_since < self.flicker:
                    self.flickers += 1         # it only blinked off: keep it held
                else:
                    self.bounces += 1          # pressed again while the last press was still on: one press
                self.up_since = None
            return True
        if self.up_since is None:
            self.up_since = now
        until = max(self.up_since + self.flicker, self.press_start + self.stretch)
        if now < until:
            return True
        if self.press_start + self.stretch > self.up_since + self.flicker:
            self.stretched += 1                # a quick tap was kept on long enough for the game
        self.out = False
        self.up_since = None
        return False


def _curve(m, shape, strength):
    """m = 0..1 after dead zones. strength 0..1 bends the curve more."""
    k = 1.0 + 2.0 * max(0.0, min(1.0, strength))       # 1..3
    if shape == "gentle":            # slow near the middle: fine aim
        return m ** k
    if shape == "aggressive":        # fast near the middle: quick turns
        return 1.0 - (1.0 - m) ** k
    if shape == "s-curve":           # gentle in the middle, quick at the edge
        if m < 0.5:
            return 0.5 * (2 * m) ** k
        return 1.0 - 0.5 * (2 * (1 - m)) ** k
    return m


class StickShaper:
    """
    One real stick (x, y). Settings (all optional):
      inner 0..0.5   dead zone in the middle (ignore small wobble / drift)
      outer 0.5..1   reach 100% before the stick hits the edge
      curve          straight | gentle | aggressive | s-curve, strength 0..1
      smooth_ms      anti-wobble smoothing (tremor filter), 0 = off
      invert_y       flip up/down
    Drift: watches where the stick rests; if it rests off center, raises the inner dead zone
    quietly (drift_fix) and reports it so the page can show a banner.
    """

    def __init__(self, cfg=None, legacy_deadzone=None):
        cfg = cfg or {}
        self.legacy = legacy_deadzone is not None and not cfg
        self.legacy_dz = legacy_deadzone or 0.0
        self.inner = float(cfg.get("inner", legacy_deadzone if legacy_deadzone is not None else 0.12))
        self.outer = float(cfg.get("outer", 1.0))
        self.curve = cfg.get("curve", "straight")
        self.strength = float(cfg.get("strength", 0.5))
        self.smooth = float(cfg.get("smooth_ms", 0)) / 1000.0
        self.invert_y = bool(cfg.get("invert_y", False))
        self.drift_fix = bool(cfg.get("drift_fix", False))
        self.sx = self.sy = 0.0
        self.last_t = None
        # drift watch
        self.rest_x = self.rest_y = 0.0
        self.rest_since = None
        self.rest_level = 0.0      # how far off center it rests (0..1)
        self.auto_inner = 0.0      # quiet fix amount

    def effective_inner(self):
        return max(self.inner, self.auto_inner)

    def _watch_drift(self, x, y, now):
        if abs(x - self.rest_x) > 0.02 or abs(y - self.rest_y) > 0.02:
            self.rest_x, self.rest_y, self.rest_since = x, y, now
            return
        if self.rest_since is None:
            self.rest_since = now
        if now - self.rest_since >= 2.0:
            m = math.hypot(x, y)
            if m < 0.30:                    # a hand doesn't hold this still: it is the stick resting
                self.rest_level = m
                if self.drift_fix and m + 0.04 > self.inner:
                    self.auto_inner = min(0.30, m + 0.04)

    def shape(self, x, y, now):
        self._watch_drift(x, y, now)
        if self.legacy:
            # v0.1 behavior (per axis dead zone, no rescale) when a profile has no stick settings
            dz = max(self.legacy_dz, self.auto_inner)
            x = 0.0 if abs(x) < dz else x
            y = 0.0 if abs(y) < dz else y
            if self.invert_y:
                y = -y
            return x, y
        m = math.hypot(x, y)
        inner, outer = self.effective_inner(), max(self.effective_inner() + 0.05, self.outer)
        if m <= inner:
            ox = oy = 0.0
        else:
            mm = min(1.0, (m - inner) / (outer - inner))
            mm = _curve(mm, self.curve, self.strength)
            ox, oy = x / m * mm, y / m * mm
        if self.invert_y:
            oy = -oy
        if self.smooth > 0:
            dt = 0.004 if self.last_t is None else max(0.0, now - self.last_t)
            a = 1.0 - math.exp(-dt / self.smooth) if dt > 0 else 1.0
            self.sx += (ox - self.sx) * a
            self.sy += (oy - self.sy) * a
            if ox == 0.0 and oy == 0.0 and abs(self.sx) < 0.02 and abs(self.sy) < 0.02:
                self.sx = self.sy = 0.0
            ox, oy = self.sx, self.sy
        self.last_t = now
        return ox, oy


class TapDoubleHold:
    """One button, three jobs. tap / double / hold = output names (or None).
    window = time to wait for the 2nd tap (default 0.25 s); hold_time = hold this long = hold (0.5 s).
    A tap or double sends a short press (pulse) the game can't miss."""
    PULSE = 0.08

    def __init__(self, tap=None, double=None, hold=None, window=0.25, hold_time=0.5):
        self.tap, self.double, self.hold = tap, double, hold
        self.window, self.hold_time = float(window), float(hold_time)
        self.down_at = None
        self.taps = 0
        self.last_up = None
        self.holding = False
        self.pulses = []           # (output, until)

    def update(self, down, now):
        """Returns set of outputs to hold ON this frame."""
        if down and self.down_at is None:
            self.down_at = now
        if down and not self.holding and self.hold and now - self.down_at >= self.hold_time:
            self.holding = True
            self.taps = 0
        if not down and self.down_at is not None:
            if not self.holding:
                self.taps += 1
                self.last_up = now
                if self.taps >= 2 or not self.double:
                    out = self.double if self.taps >= 2 else self.tap
                    if out:
                        self.pulses.append((out, now + self.PULSE))
                    self.taps = 0
            self.holding = False
            self.down_at = None
        if self.taps == 1 and not down and self.last_up is not None and now - self.last_up > self.window:
            if self.tap:
                self.pulses.append((self.tap, now + self.PULSE))
            self.taps = 0
        on = set()
        if self.holding and self.hold:
            on.add(self.hold)
        self.pulses = [(o, u) for o, u in self.pulses if u > now]
        on.update(o for o, _ in self.pulses)
        return on

    def reset(self):
        self.__init__(self.tap, self.double, self.hold, self.window, self.hold_time)
