"""
Disabled Veterans Input Changer - core engine (v0.2)
Credits: Squirrel Hunter XP · Claude AI

The engine is pure logic: it takes what every real device is doing right now
and works out the ONE controller the game should see. No hardware here, so the
simulations can drive it exactly like real controllers.

v0.2 adds (all optional, per device, saved in the profile):
  problem fixers  : double-press fix, flicker fix, missed-tap fix, slow keys, palm rejection,
                    stuck-button watchdog, hold-to-confirm, tap / double tap / hold
  sticks          : dead zones, curves, anti-wobble smoothing, mirror filter, quiet drift fix,
                    bigger trigger dead zone (fix 1)
  two people      : "last mover" now needs a REAL move (fix 10), new SMOOTH ASSIST mode
  home            : can be a 2-button combo held 1 s (fix 9: select + start)
  voice           : inject presses / toggles / shifts from voice commands
"""
import time

from .filters import ButtonFilter, StickShaper, TapDoubleHold

BUTTONS = ["A", "B", "X", "Y", "LB", "RB", "BACK", "START", "GUIDE",
           "LS", "RS", "DUP", "DDOWN", "DLEFT", "DRIGHT"]
STICKS = ["LX", "LY", "RX", "RY"]          # -1.0 .. 1.0
TRIGGERS = ["LT", "RT"]                     # 0.0 .. 1.0
AXES = STICKS + TRIGGERS
MAX_DEVICES = 10
STICK_PAIRS = {"left": ("LX", "LY"), "right": ("RX", "RY")}
# Nintendo-style pads (8BitDo Pro 2): printed letters sit in swapped spots vs Xbox
PRINTED_SWAP = {"A": "B", "B": "A", "X": "Y", "Y": "X"}


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


class DeviceState:
    """What one real device is doing. Slot = the number shown on screen (1-10)."""
    def __init__(self, slot, name="device"):
        self.slot = str(slot)
        self.name = name
        self.buttons = {}   # name -> bool
        self.axes = {}      # name -> float

    def pressed(self, b):
        return bool(self.buttons.get(b, False))


class OutputState:
    def __init__(self):
        self.buttons = {b: False for b in BUTTONS}
        self.axes = {a: 0.0 for a in AXES}

    def copy(self):
        o = OutputState()
        o.buttons = dict(self.buttons)
        o.axes = dict(self.axes)
        return o

    def __repr__(self):
        on = [b for b, v in self.buttons.items() if v]
        ax = {a: round(v, 2) for a, v in self.axes.items() if abs(v) > 0.001}
        return f"<Out {on} {ax}>"


def _keys(v):
    """home / palm keys: ["2","GUIDE"] or [["1","BACK"],["1","START"]] -> list of (slot, btn)."""
    if not v:
        return []
    if isinstance(v[0], (list, tuple)):
        return [(str(a), b) for a, b in v]
    return [(str(v[0]), v[1])]


class Engine:
    """
    Profile keys (see profiles/default.json and README):
      same_press : "last_wins" | "assist" | "smooth" | "override:<slot>"
      deadzone   : stick dead zone for devices with no stick settings (0-1)
      trigger_deadzone : ignore trigger values below this (fix 1)
      takeover   : how far a stick must REALLY move to take over in last_wins (fix 10)
      smooth_assist : {"player": "1", "strength": 0.5, "ease_in": 0.4, "ease_out": 0.4}
      passthrough: true = any input with no rule goes out as the same name
      shifts     : [{"name", "keys": [[slot, button], ...], "mode": "hold"|"lock"}]
      home       : [slot, button]  or  [[slot, button], [slot, button]] (combo, held home_hold s)
      devices    : {"<slot>": {"left": {stick settings}, "right": {...}, "mirror": 0.2,
                    "bounce_ms": 80, "flicker_ms": 15, "stretch_ms": 80, "slow_ms": {"A": 150},
                    "printed": "nin"}}
      palm       : [{"ignore": [slot, btn], "while": [slot, btn]}]
      watchdog   : {"warn": 8, "release": 10, "hold_ok": ["RB"]}
      layers     : {"base": [rules], "<shift name>": [rules]}
    Rule:
      {"from": [slot, input], "to": "A"}                      button/axis swap
      {"from": [slot, input], "to": "LX", "invert": true, "scale": 1.0}
      {"from": [slot, input], "to": "A", "mode": "toggle"|"turbo", "hz": 10}
      {"from": [slot, input], "to": "A", "confirm": 1.0}      hold 1 s before the game sees it
      {"from": [slot, input], "tap": "A", "double": "Y", "hold": "X"}   one button, 3 jobs
      {"from": [slot, input], "action": {"type": "key"|"run"|"say", ...}}
      {"from": [slot, input], "to": "none"}                   block it
    """

    def __init__(self, profile, clock=time.monotonic):
        self.clock = clock
        self.load(profile)

    # ------------------------------------------------------------ setup
    def load(self, profile):
        self.profile = profile
        self.same_press = profile.get("same_press", "last_wins")
        self.deadzone = float(profile.get("deadzone", 0.12))
        self.trigger_dz = float(profile.get("trigger_deadzone", 0.05))
        self.takeover = float(profile.get("takeover", 0.02))
        sa = profile.get("smooth_assist", {})
        self.sa_player = str(sa.get("player", "1"))
        self.sa_strength = float(sa.get("strength", 0.5))
        self.sa_in = max(0.01, float(sa.get("ease_in", 0.4)))
        self.sa_out = max(0.01, float(sa.get("ease_out", 0.4)))
        self.passthrough = bool(profile.get("passthrough", True))
        self.shifts = profile.get("shifts", [])
        self.home_keys = _keys(profile.get("home"))
        self.home_hold = float(profile.get("home_hold", 1.0 if len(self.home_keys) > 1 else 0.0))
        self.devcfg = {str(k): v for k, v in profile.get("devices", {}).items()}
        self.palm = [(_keys(p["ignore"])[0], _keys(p["while"])[0]) for p in profile.get("palm", [])]
        wd = profile.get("watchdog", {})
        self.wd_warn = float(wd.get("warn", 0) or 0)
        self.wd_release = float(wd.get("release", 0) or 0)
        self.wd_ok = set(wd.get("hold_ok", []))
        self.layers = {}
        for layer, rules in profile.get("layers", {}).items():
            table = {}
            for r in rules:
                key = (str(r["from"][0]), r["from"][1])
                table[key] = r
            self.layers[layer] = table
        # keys that are shift keys (or a one-key home) never reach the game
        self.reserved = set()
        for s in self.shifts:
            for k in s["keys"]:
                self.reserved.add((str(k[0]), k[1]))
        if len(self.home_keys) == 1:
            self.reserved.add(self.home_keys[0])
        self.reset()

    def reset(self):
        self.prev = {}            # (slot, input) -> last value (after fixers)
        self.latched = {}         # (slot, button) -> rule chosen at press-down
        self.locked = set()       # names of locked shifts that are ON
        self.toggled = {}         # (slot, input, layer) -> bool
        self.turbo_start = {}     # (slot, input) -> time pressed
        self.axis_time = {}       # (slot, input) -> last time it REALLY moved
        self.axis_anchor = {}     # (slot, input) -> value at that moment
        self.combo_was = {}       # shift name -> keys all down last frame
        self.actions = []         # actions fired this frame
        self.last_out = OutputState()
        self.active = []
        self.bfilt = {}           # (slot, button) -> ButtonFilter
        self.sticks = {}          # (slot, "left"/"right") -> StickShaper
        self.tdh = {}             # (slot, button, layer) -> TapDoubleHold
        self.confirm_since = {}   # (slot, button) -> time pressed (hold-to-confirm)
        self.confirming = {}      # "slot:button" -> 0..1 progress (for the page ring)
        self.home_since = None
        self.home_was = False
        self.injected = []        # (button, until) from voice
        self.inj_axes = []        # (axis, value, until)
        self.wd_since = {}        # output button -> time it turned on
        self.wd_blocked = set()   # output buttons the watchdog let go of
        self.warnings = []        # text lines for the page
        self.sa_w = {}            # axis -> smooth assist weight now
        self.last_t = None
        self._cf = set()          # hold-to-confirm keys already fired

    # ------------------------------------------------------------ per device fixers
    def _filter(self, slot, b):
        k = (slot, b)
        f = self.bfilt.get(k)
        if f is None:
            c = self.devcfg.get(slot, {})
            slow = c.get("slow_ms", {})
            f = ButtonFilter(slow_ms=float(slow.get(b, 0)) if isinstance(slow, dict) else float(slow or 0),
                             bounce_ms=float(c.get("bounce_ms", 0)), flicker_ms=float(c.get("flicker_ms", 0)),
                             stretch_ms=float(c.get("stretch_ms", 0)))
            self.bfilt[k] = f
        return f

    def _shaper(self, slot, side):
        k = (slot, side)
        s = self.sticks.get(k)
        if s is None:
            c = self.devcfg.get(slot, {}).get(side)
            s = StickShaper(c, legacy_deadzone=None if c else self.deadzone)
            self.sticks[k] = s
        return s

    def _fix_device(self, slot, d, now):
        """Returns a new DeviceState with every problem fixer applied."""
        out = DeviceState(slot, d.name)
        c = self.devcfg.get(slot, {})
        swap = PRINTED_SWAP if c.get("printed_to_game") else {}
        for b in set(BUTTONS) | set(d.buttons):
            raw = d.pressed(swap.get(b, b))         # fix 2: printed B on a Nintendo-style pad = game B
            out.buttons[b] = self._filter(slot, b).update(raw, now)
        # sticks
        moving = {}
        for side, (ax, ay) in STICK_PAIRS.items():
            x, y = float(d.axes.get(ax, 0.0)), float(d.axes.get(ay, 0.0))
            out.axes[ax], out.axes[ay] = self._shaper(slot, side).shape(x, y, now)
            moving[side] = (x * x + y * y) ** 0.5
        # mirror filter: while one stick is really working, small moves of the other are ignored
        mirror = float(c.get("mirror", 0) or 0)
        if mirror > 0:
            for side, other in (("left", "right"), ("right", "left")):
                if moving[other] > 0.3 and moving[side] < mirror:
                    ax, ay = STICK_PAIRS[side]
                    out.axes[ax] = out.axes[ay] = 0.0
        for t in TRIGGERS:
            v = float(d.axes.get(t, 0.0))
            out.axes[t] = 0.0 if v < self.trigger_dz else v
        return out

    # ------------------------------------------------------------ shifts
    def _combo_down(self, shift, devs):
        for slot, btn in shift["keys"]:
            d = devs.get(str(slot))
            if d is None or not d.pressed(btn):
                return False
        return True

    def active_layers(self, devs):
        """Newest-wins list of active shift layers (last in list = top)."""
        active = []
        for s in self.shifts:
            down = self._combo_down(s, devs)
            was = self.combo_was.get(s["name"], False)
            if s.get("mode", "hold") == "lock":
                if down and not was:                     # tap = flip
                    if s["name"] in self.locked:
                        self.locked.discard(s["name"])
                    else:
                        self.locked.add(s["name"])
                if s["name"] in self.locked:
                    active.append(s["name"])
            else:
                if down:
                    active.append(s["name"])
            self.combo_was[s["name"]] = down
        for name in self.locked:                         # voice-locked shifts
            if name not in active and not any(s["name"] == name for s in self.shifts):
                active.append(name)
        return active

    def find_rule(self, key, layers):
        for name in reversed(layers):
            r = self.layers.get(name, {}).get(key)
            if r is not None:
                return r, name
        r = self.layers.get("base", {}).get(key)
        if r is not None:
            return r, "base"
        return None, "base"

    # ------------------------------------------------------------ voice / page hooks
    def inject(self, button, secs=0.15):
        """Voice 'press X': the game sees X for secs."""
        if button in BUTTONS:
            self.injected.append((button, self.clock() + secs))
        elif button in AXES:
            pass

    def inject_axis(self, axis, value, secs=0.3):
        if axis in AXES:
            self.inj_axes.append((axis, float(value), self.clock() + secs))

    def voice_toggle(self, button):
        k = ("voice", button, "base")
        self.toggled[k] = not self.toggled.get(k, False)
        return self.toggled[k]

    def lock_shift(self, name, on=None):
        if on is None:
            on = name not in self.locked
        (self.locked.add if on else self.locked.discard)(name)

    def go_home(self):
        """Back to normal: locked shifts off, toggled buttons off, voice holds off."""
        self.locked.clear()
        self.toggled.clear()
        self.injected.clear()
        self.inj_axes.clear()

    def toggles_on(self):
        """Readable list of what is toggled / locked ON right now (fix 7 banner)."""
        out = []
        for (slot, inp, layer), on in self.toggled.items():
            if not on:
                continue
            if slot == "voice":
                out.append(f"{inp} (voice)")
            else:
                r = self.layers.get(layer, {}).get((slot, inp), {})
                out.append(f"{r.get('to', inp)} (slot {slot} {inp})")
        out += [f"{n} LOCKED" for n in sorted(self.locked)]
        return out

    def health(self):
        """Per real button: double presses caught, flickers caught, quick taps saved."""
        h = {}
        for (slot, b), f in self.bfilt.items():
            if f.bounces or f.flickers or f.stretched:
                h.setdefault(slot, {})[b] = {"double_presses": f.bounces, "flickers": f.flickers,
                                             "quick_taps": f.stretched}
        return h

    def drift(self):
        """Sticks resting off center: [(slot, side, rest 0..1, auto-fixed inner)]."""
        out = []
        for (slot, side), s in self.sticks.items():
            if s.rest_level >= 0.05:
                out.append((slot, side, round(s.rest_level, 3), round(s.auto_inner, 3)))
        return out

    # ------------------------------------------------------------ main step
    def update(self, devs):
        """devs: dict slot(str) -> DeviceState of every CONNECTED device."""
        now = self.clock()
        self.actions = []
        devs = {str(k): self._fix_device(str(k), v, now) for k, v in devs.items()}

        # forget anything from unplugged devices (no stuck buttons)
        gone = {k for k in list(self.latched) if k[0] not in devs}
        for k in gone:
            self.latched.pop(k, None)
            self.turbo_start.pop(k, None)
        for k in [k for k in self.prev if k[0] not in devs]:
            self.prev.pop(k, None)
            self.axis_time.pop(k, None)
            self.axis_anchor.pop(k, None)
        for k in [k for k in self.tdh if k[0] not in devs]:
            self.tdh[k].reset()
        for k in [k for k in self.confirm_since if k[0] not in devs]:
            self.confirm_since.pop(k, None)
        self._cf = {k for k in self._cf if k[0] in devs}
        # unplugged device: its toggled buttons turn off and stay off when it comes back
        for k in [k for k in self.toggled if k[0] not in devs and k[0] != "voice"]:
            self.toggled.pop(k, None)

        # palm rejection: ignore a button while another one is held
        for (islot, ibtn), (wslot, wbtn) in self.palm:
            dw = devs.get(wslot)
            di = devs.get(islot)
            if dw and di and dw.pressed(wbtn) and not self.prev.get((islot, ibtn), False):
                di.buttons[ibtn] = False

        # home: back to normal - locked shifts off AND toggled buttons off
        if self.home_keys:
            hv = all(devs.get(s) is not None and devs[s].pressed(b) for s, b in self.home_keys)
            if self.home_hold <= 0:
                if hv and not self.home_was:
                    self.go_home()
            else:
                if hv:
                    if self.home_since is None:
                        self.home_since = now
                    elif now - self.home_since >= self.home_hold and self.home_since > 0:
                        self.go_home()
                        self.home_since = -1.0          # once per hold
                else:
                    self.home_since = None
            self.home_was = hv
            if len(self.home_keys) == 1:
                self.prev[self.home_keys[0]] = hv

        layers = self.active_layers(devs)

        btn_out = {b: False for b in BUTTONS}
        contrib = {a: [] for a in AXES}   # axis -> [(slot, value, time)]
        self.confirming = {}

        for slot, d in devs.items():
            # ---------- buttons
            for b in BUTTONS:
                key = (slot, b)
                v = d.pressed(b)
                was = bool(self.prev.get(key, False))
                self.prev[key] = v
                if key in self.reserved:
                    continue
                if v and not was:
                    rule, layer = self.find_rule(key, layers)
                    self.latched[key] = (rule, layer)       # decided at press-down
                    self.turbo_start[key] = now
                    self.confirm_since[key] = now
                    if not (rule and rule.get("confirm")):
                        self._on_press(key, rule, layer)
                rule, layer = self.latched.get(key) or self.find_rule(key, layers)
                # one button, three jobs (works on press AND release, so it runs every frame)
                if rule and ("tap" in rule or "double" in rule or "hold" in rule):
                    t = self.tdh.get((slot, b, layer))
                    if t is None:
                        t = self.tdh[(slot, b, layer)] = TapDoubleHold(
                            rule.get("tap"), rule.get("double"), rule.get("hold"),
                            rule.get("window", 0.25), rule.get("hold_time", 0.5))
                    for o in t.update(v, now):
                        if o in BUTTONS:
                            btn_out[o] = True
                    if not v and was:
                        self.latched.pop(key, None)
                    continue
                if not v:
                    if was:
                        self.latched.pop(key, None)
                        self.turbo_start.pop(key, None)
                        self.confirm_since.pop(key, None)
                        self._cf.discard(key)
                    continue
                # hold-to-confirm (quit / menu buttons): nothing until held long enough
                if rule and rule.get("confirm"):
                    need = float(rule["confirm"])
                    held = now - self.confirm_since.get(key, now)
                    self.confirming[f"{slot}:{b}"] = round(min(1.0, held / need), 2)
                    if held < need:
                        continue
                    if key not in self._cf:             # confirmed: fire its action / toggle once
                        self._cf.add(key)
                        self._on_press(key, rule, layer)
                self._drive_button(key, b, rule, layer, now, btn_out, contrib)

            # ---------- axes
            for a in AXES:
                key = (slot, a)
                v = float(d.axes.get(a, 0.0))
                old = self.prev.get(key, 0.0)
                anc = self.axis_anchor.get(key, 0.0)
                # a REAL move (fix 10): wobble smaller than "takeover" never steals the stick
                if abs(v - anc) > self.takeover or (v != 0.0 and old == 0.0 and abs(v) > self.takeover):
                    self.axis_time[key] = now
                    self.axis_anchor[key] = v
                if v == 0.0:
                    self.axis_anchor[key] = 0.0
                self.prev[key] = v
                if key in self.reserved:
                    continue
                rule, _ = self.find_rule(key, layers)
                target, val = self._axis_target(a, v, rule)
                if target is None:
                    continue
                if target in AXES:
                    contrib[target].append((slot, val, self.axis_time.get(key, 0.0)))
                elif target in BUTTONS:
                    if abs(val) >= 0.5:
                        btn_out[target] = True

        # toggled buttons
        for (slot, inp, layer), on in self.toggled.items():
            if not on:
                continue
            if slot == "voice":
                if inp in BUTTONS:
                    btn_out[inp] = True
                continue
            if slot in devs:
                rule = self.layers.get(layer, {}).get((slot, inp))
                if rule and rule.get("to") in BUTTONS:
                    btn_out[rule["to"]] = True

        # voice presses
        self.injected = [(b, u) for b, u in self.injected if u > now]
        for b, _ in self.injected:
            btn_out[b] = True
        self.inj_axes = [(a, v, u) for a, v, u in self.inj_axes if u > now]
        for a, v, _ in self.inj_axes:
            contrib[a].append(("voice", v, now))

        # stuck-button watchdog: warn, then let go for the game (off for buttons meant to be held)
        self.warnings = []
        if self.wd_warn or self.wd_release:
            held_by_toggle = {b for (s, i, l), on in self.toggled.items() if on for b in [i]}
            for b in BUTTONS:
                if not btn_out[b]:
                    self.wd_since.pop(b, None)
                    self.wd_blocked.discard(b)
                    continue
                if b in self.wd_ok or b in held_by_toggle:
                    continue
                since = self.wd_since.setdefault(b, now)
                held = now - since
                if self.wd_release and held >= self.wd_release:
                    self.wd_blocked.add(b)
                elif self.wd_warn and held >= self.wd_warn:
                    self.warnings.append(f"STUCK? {b} held {int(held)} s — lets go at {int(self.wd_release)} s")
                if b in self.wd_blocked:
                    btn_out[b] = False
                    self.warnings.append(f"{b} was held {int(self.wd_release)} s: DVIC let go of it for the game. Let go of the button to reset.")

        out = OutputState()
        out.buttons = btn_out
        dt = 0.0 if self.last_t is None else max(0.0, now - self.last_t)
        self.last_t = now
        for a in AXES:
            out.axes[a] = self._combine(a, contrib[a], dt)
        self.last_out = out
        self.active = layers
        return out

    # ------------------------------------------------------------ helpers
    def _on_press(self, key, rule, layer):
        if rule is None:
            return
        if "action" in rule:
            self.actions.append(rule["action"])
        if rule.get("mode") == "toggle":
            tk = (key[0], key[1], layer)
            self.toggled[tk] = not self.toggled.get(tk, False)

    def _drive_button(self, key, b, rule, layer, now, btn_out, contrib):
        if rule is None:
            if self.passthrough:
                btn_out[b] = True
            return
        if "action" in rule and "to" not in rule:
            return
        to = rule.get("to", b)
        if to == "none" or rule.get("mode") == "toggle":
            return
        if rule.get("mode") == "turbo":
            hz = float(rule.get("hz", 10))
            t = now - self.turbo_start.get(key, now)
            on = int(t * hz * 2) % 2 == 0
            if not on:
                return
        if to in BUTTONS:
            btn_out[to] = True
        elif to in AXES:
            val = float(rule.get("value", 1.0))
            contrib[to].append((key[0], val, now))

    def _axis_target(self, a, v, rule):
        if rule is None:
            return (a if self.passthrough else None), v
        to = rule.get("to", a)
        if to == "none":
            return None, 0.0
        if rule.get("invert"):
            v = -v
        v = v * float(rule.get("scale", 1.0))
        if to in TRIGGERS and a in STICKS:
            v = abs(v)
        return to, v

    def _combine(self, a, items, dt=0.0):
        lo = 0.0 if a in TRIGGERS else -1.0
        live = [it for it in items if it[1] != 0.0]
        mode = self.same_press
        if mode == "smooth":
            # SMOOTH ASSIST: the helper adds a gradual pull that eases in / out; the player
            # always keeps (1 - strength) of the control. Nobody "takes over".
            player = [it[1] for it in items if it[0] == self.sa_player]
            helpers = [it[1] for it in items if it[0] != self.sa_player]
            p = player[-1] if player else 0.0
            h = max(helpers, key=abs) if helpers else 0.0
            w = self.sa_w.get(a, 0.0)
            if abs(h) > 0.15:
                w = min(self.sa_strength, w + self.sa_strength * dt / self.sa_in)
            else:
                w = max(0.0, w - self.sa_strength * dt / self.sa_out)
            self.sa_w[a] = w
            if w <= 0.0:
                return clamp(p, lo, 1.0)
            return clamp(p * (1.0 - w) + h * w, lo, 1.0)
        if not live:
            return 0.0
        if mode == "assist":
            return clamp(sum(v for _, v, _ in live), lo, 1.0)
        if mode.startswith("override:"):
            helper = mode.split(":", 1)[1]
            h = [it for it in live if it[0] == helper]
            if h:
                return clamp(h[-1][1], lo, 1.0)
        # last_wins (also the fallback for override when helper is hands-off)
        best = max(live, key=lambda it: it[2])
        return clamp(best[1], lo, 1.0)
