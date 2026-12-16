"""Simulation harness: fake clock + fake controllers driving the real engine."""
import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from dvic.engine import Engine, DeviceState


class Clock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class Rig:
    """A table with controllers on it. press/release/move/unplug/plug, then step()."""

    def __init__(self, profile):
        self.clock = Clock()
        self.eng = Engine(profile, clock=self.clock)
        self.devs = {}
        self.trace = []          # (t, out) for charts
        self.fired = []

    def plug(self, slot):
        self.devs[str(slot)] = DeviceState(slot)

    def unplug(self, slot):
        self.devs.pop(str(slot), None)

    def press(self, slot, b):
        self.devs[str(slot)].buttons[b] = True

    def release(self, slot, b):
        self.devs[str(slot)].buttons[b] = False

    def move(self, slot, axis, v):
        self.devs[str(slot)].axes[axis] = v

    def step(self, dt=0.004, n=1):
        out = None
        for _ in range(n):
            self.clock.t += dt
            out = self.eng.update(self.devs)
            self.fired += self.eng.actions
            self.trace.append((self.clock.t, out.copy(), list(self.eng.active)))
        return out


class Report:
    def __init__(self, title):
        self.title = title
        self.rows = []

    def check(self, name, ok, detail=""):
        self.rows.append((name, bool(ok), detail))

    def show(self):
        print(f"\n===== {self.title} =====")
        bad = 0
        for name, ok, detail in self.rows:
            print(f"  [{'PASS' if ok else 'FAIL'}] {name}" + (f"   -> {detail}" if not ok and detail else ""))
            bad += 0 if ok else 1
        print(f"  {len(self.rows) - bad}/{len(self.rows)} passed")
        return bad


def base_profile(**kw):
    p = {
        "same_press": "last_wins", "deadzone": 0.12, "passthrough": True,
        "home": ["2", "GUIDE"],
        "shifts": [
            {"name": "SHIFT 1", "keys": [["2", "LB"]], "mode": "hold"},
            {"name": "SHIFT 2", "keys": [["2", "RB"]], "mode": "lock"},
            {"name": "COMBO", "keys": [["3", "LB"], ["3", "RB"]], "mode": "hold"},
        ],
        "layers": {
            "base": [
                {"from": ["1", "X"], "to": "A"},
                {"from": ["2", "A"], "to": "X"},
                {"from": ["2", "BACK"], "action": {"type": "say", "text": "ready"}},
            ],
            "SHIFT 1": [
                {"from": ["1", "A"], "to": "Y"},
                {"from": ["1", "B"], "to": "RB", "mode": "turbo", "hz": 8},
                {"from": ["1", "LX"], "to": "RX"},
            ],
            "SHIFT 2": [
                {"from": ["1", "Y"], "to": "LB", "mode": "toggle"},
                {"from": ["1", "START"], "action": {"type": "run", "command": "notepad"}},
            ],
            "COMBO": [
                {"from": ["1", "A"], "to": "B"},
            ],
        },
    }
    p.update(kw)
    return p
