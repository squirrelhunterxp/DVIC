"""
v0.2 SIMULATION - every new fixer, the his-way style: odd orders, chaos, his real test numbers.
Credits: Squirrel Hunter XP · Claude AI
"""
import os
import random
import tempfile
from harness import Rig, Report, base_profile
from dvic.engine import BUTTONS, AXES
from dvic import voice as V

DEV = {"bounce_ms": 80, "flicker_ms": 15, "stretch_ms": 80}


def prof(**kw):
    p = base_profile()
    p.update(kw)
    return p


def presses(trace, b):
    n, last = 0, False
    for _, o, _ in trace:
        v = o.buttons[b]
        if v and not last:
            n += 1
        last = v
    return n


def run():
    r = Report("v0.2 SIM (new fixers + voice)")

    # V1 fix 1: small trigger amounts no longer leak
    g = Rig(prof(trigger_deadzone=0.10)); g.plug(1)
    g.move(1, "RT", 0.06); o = g.step()
    r.check("V1 trigger at 6% stays 0 (fix 1)", o.axes["RT"] == 0.0, repr(o))
    g.move(1, "RT", 0.5); o = g.step()
    r.check("V1b real trigger pull passes", abs(o.axes["RT"] - 0.5) < 1e-6, repr(o))

    # V2 double-press fix: chatter 20 ms after a press is ignored
    g = Rig(prof(devices={"1": DEV})); g.plug(1)
    g.press(1, "B"); g.step(n=10); g.release(1, "B"); g.step(n=5)        # 40 ms press, 20 ms up
    g.press(1, "B"); g.step(n=10); g.release(1, "B"); g.step(n=60)
    r.check("V2 worn-switch chatter (2nd press 60 ms later) = ONE press for the game", presses(g.trace, "B") == 1, f"{presses(g.trace, 'B')}")
    r.check("V2b the chatter is counted for the health lights", g.eng.health()["1"]["B"]["double_presses"] >= 1, str(g.eng.health()))

    # V3 his REAL mash (11 Dec, B: 37 taps, presses ~49 ms, gaps 104-213 ms): every press gets through
    gaps = [122, 134, 213, 132, 120, 136, 104, 128, 112, 143, 104, 132, 145, 115, 121, 143, 117, 128, 132, 141, 127, 133,
            140, 151, 116, 152, 120, 148, 133, 140, 151, 129, 138, 161, 119, 161]
    g = Rig(prof(devices={"1": DEV})); g.plug(1)
    for gap in [0] + gaps:
        if gap:
            g.step(n=int((gap - 48) / 4))
        g.press(1, "B"); g.step(n=12); g.release(1, "B")
    g.step(n=60)
    r.check("V3 his real 5 s mash: all 37 presses reach the game with the fixers ON", presses(g.trace, "B") == 37, f"{presses(g.trace, 'B')}")

    # V3b his real doubles (gaps 136-212 ms) stay doubles
    ok = True
    for gap in (136, 147, 160, 173, 189, 212):
        g = Rig(prof(devices={"1": DEV})); g.plug(1)
        g.press(1, "B"); g.step(n=27); g.release(1, "B"); g.step(n=int((gap - 108) / 4)); g.press(1, "B"); g.step(n=25); g.release(1, "B"); g.step(n=40)
        ok = ok and presses(g.trace, "B") == 2
    r.check("V3b his real double taps (136-212 ms apart) come out as 2 taps", ok)

    # V4 flicker while holding is merged
    g = Rig(prof(devices={"1": DEV})); g.plug(1)
    g.press(1, "A"); g.step(n=100); g.release(1, "A"); g.step(n=2); g.press(1, "A"); g.step(n=100)
    r.check("V4 8 ms flicker during a hold: game sees one steady hold", presses(g.trace, "A") == 1 and g.trace[-1][1].buttons["A"])
    g.release(1, "A"); o = g.step(n=30)
    r.check("V4b real let-go still lets go", not o.buttons["A"], repr(o))

    # V5 missed-tap fix: a 12 ms tap lasts >= 80 ms
    g = Rig(prof(devices={"1": DEV})); g.plug(1)
    g.press(1, "Y"); g.step(n=3); g.release(1, "Y")
    on = sum(1 for _ in range(40) if g.step().buttons["Y"])
    r.check("V5 a 12 ms tap is held about 80 ms so the game sees it", 17 <= on <= 22, f"on {on * 4} ms more")

    # V6 slow keys: a 100 ms bump ignored, a 200 ms press counts
    g = Rig(prof(devices={"1": {"slow_ms": {"DUP": 150}}})); g.plug(1)
    g.press(1, "DUP"); g.step(n=25); g.release(1, "DUP"); g.step(n=10)
    bump = presses(g.trace, "DUP")
    g.press(1, "DUP"); g.step(n=50); g.release(1, "DUP"); g.step(n=10)
    r.check("V6 slow keys: bump ignored, real press counts", bump == 0 and presses(g.trace, "DUP") == 1)

    # V7 palm rejection: arcade B ignored while RT-button (LB here) is held
    g = Rig(prof(palm=[{"ignore": ["1", "B"], "while": ["1", "RB"]}])); g.plug(1)
    g.press(1, "RB"); g.step(); g.press(1, "B"); o = g.step()
    r.check("V7 palm rejection: B ignored while RB held", not o.buttons["B"] and o.buttons["RB"], repr(o))
    g.release(1, "RB"); g.release(1, "B"); g.step(); g.press(1, "B"); o = g.step()
    r.check("V7b B works again once RB is let go", o.buttons["B"], repr(o))

    # V8 stuck-button watchdog
    g = Rig(prof(watchdog={"warn": 8, "release": 10})); g.plug(1)
    g.press(1, "A"); g.step(dt=0.1, n=85)
    warned = any("STUCK?" in w for w in g.eng.warnings)
    g.step(dt=0.1, n=20); o = g.trace[-1][1]
    r.check("V8 held 8.5 s: STUCK? warning", warned)
    r.check("V8b held 10.5 s: DVIC lets go for the game", not o.buttons["A"], repr(o))
    g.release(1, "A"); g.step(); g.press(1, "A"); o = g.step()
    r.check("V8c let go and press again: works normally", o.buttons["A"] and not g.eng.warnings, repr(o))

    # V9 hold-to-confirm 1.0 s (quit button)
    p = prof(); p["layers"]["base"].append({"from": ["1", "START"], "action": {"type": "run", "command": "x"}, "confirm": 1.0})
    g = Rig(p); g.plug(1); g.plug(2)
    g.press(1, "START"); g.step(dt=0.01, n=50)
    early = len(g.fired)
    prog = g.eng.confirming.get("1:START", 0)
    g.step(dt=0.01, n=60)
    r.check("V9 hold-to-confirm: nothing at 0.5 s (ring at ~50%)", early == 0 and 0.4 < prog < 0.6, f"fired {early} ring {prog}")
    r.check("V9b fires once after 1.0 s", len(g.fired) == 1, f"{len(g.fired)}")
    g.release(1, "START"); g.step(); g.press(1, "START"); g.step(dt=0.01, n=30); g.release(1, "START"); g.step()
    r.check("V9c a quick tap never fires it", len(g.fired) == 1)

    # V10 tap / double tap / hold on one button
    p = prof(); p["layers"]["base"].append({"from": ["1", "LS"], "tap": "A", "double": "Y", "hold": "X"})
    g = Rig(p); g.plug(1)
    g.press(1, "LS"); g.step(n=20); g.release(1, "LS"); g.step(n=100)
    tap = (presses(g.trace, "A"), presses(g.trace, "Y"), presses(g.trace, "X"))
    g = Rig(p); g.plug(1)
    g.press(1, "LS"); g.step(n=20); g.release(1, "LS"); g.step(n=25); g.press(1, "LS"); g.step(n=20); g.release(1, "LS"); g.step(n=100)
    dbl = (presses(g.trace, "A"), presses(g.trace, "Y"), presses(g.trace, "X"))
    g = Rig(p); g.plug(1)
    g.press(1, "LS"); g.step(n=200); held = g.trace[-1][1].buttons["X"]; g.release(1, "LS"); o = g.step(n=5)
    hold = (presses(g.trace, "A"), presses(g.trace, "Y"), held, o.buttons["X"])
    r.check("V10 tap = A only", tap == (1, 0, 0), str(tap))
    r.check("V10b double tap = Y only", dbl == (0, 1, 0), str(dbl))
    r.check("V10c hold 0.8 s = X while held, off after", hold == (0, 0, True, False), str(hold))
    r.check("V10d the button itself (LS) never reaches the game", presses(g.trace, "LS") == 0)

    # V11 fix 10: wobble never steals the stick in last mover wins
    g = Rig(prof(takeover=0.18)); g.plug(1); g.plug(2)
    g.move(1, "LX", 0.5); g.step(n=5)                # player holds the stick
    g.move(2, "LX", -1.0); g.step(n=5)               # helper pushes
    stolen = 0
    for i in range(200):                             # player's held stick wobbles +-8% (his Pro 2 in test 8)
        g.move(1, "LX", 0.5 + 0.08 * ((i % 7) / 3.5 - 1)); o = g.step()
        if o.axes["LX"] != -1.0:
            stolen += 1
    r.check("V11 held stick wobbling +-8% never steals from the helper (test 8 fix)", stolen == 0, f"stolen {stolen} times")
    g.move(1, "LX", 0.7); o = g.step()
    r.check("V11b a real move takes over", abs(o.axes["LX"] - 0.7) < 1e-6, repr(o))

    # V12 SMOOTH ASSIST: helper eases in to 50%, never takes over, eases out
    g = Rig(prof(same_press="smooth", smooth_assist={"player": "1", "strength": 0.5, "ease_in": 0.4, "ease_out": 0.4})); g.plug(1); g.plug(2)
    g.move(1, "LX", 0.6); g.step(n=5)
    g.move(2, "LX", -1.0); o1 = g.step(n=25)      # 0.1 s
    o2 = g.step(n=100)                             # 0.5 s total
    r.check("V12 smooth assist eases in (no snap): 0.1 s in, still mostly the player", o1.axes["LX"] > 0.2, repr(o1))
    r.check("V12b after 0.4 s the helper pulls halfway (player keeps 50%)", abs(o2.axes["LX"] - (0.6 * 0.5 - 0.5)) < 0.02, repr(o2))
    g.move(2, "LX", 0.0); o3 = g.step(n=150)
    r.check("V12c helper lets go: eases back to the player", abs(o3.axes["LX"] - 0.6) < 0.02, repr(o3))

    # V13 HOME as a combo held 1 s (fix 9: select + start, Steam can't grab it)
    p = prof(home=[["1", "BACK"], ["1", "START"]], home_hold=1.0)
    g = Rig(p); g.plug(1); g.plug(2)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    g.press(1, "Y"); g.step(); g.release(1, "Y"); g.step()
    g.press(1, "BACK"); g.press(1, "START"); g.step(dt=0.01, n=30); g.release(1, "BACK"); g.release(1, "START"); o = g.step()
    r.check("V13 quick select+start: toggle stays ON (no accident)", o.buttons["LB"], repr(o))
    g.press(1, "BACK"); g.press(1, "START"); g.step(dt=0.01, n=110); g.release(1, "BACK"); g.release(1, "START"); o = g.step()
    r.check("V13b held 1 s: everything back to normal", not o.buttons["LB"] and not g.eng.active, repr(o))

    # V14 sticks: dead zone, curve, mirror filter, drift fix
    g = Rig(prof(devices={"1": {"left": {"inner": 0.12, "outer": 0.95, "curve": "gentle", "strength": 0.5}}})); g.plug(1)
    g.move(1, "LX", 0.10); a = g.step().axes["LX"]
    g.move(1, "LX", 0.5); b = g.step().axes["LX"]
    g.move(1, "LX", 0.97); c = g.step().axes["LX"]
    r.check("V14 dead zone 12%: 0.10 -> 0", a == 0.0, str(a))
    r.check("V14b gentle curve: half push gives less than half (fine aim)", 0.0 < b < 0.4, str(b))
    r.check("V14c full push reaches 100% at 95%", abs(c - 1.0) < 1e-6, str(c))
    g = Rig(prof(devices={"1": {"mirror": 0.2, "left": {"inner": 0.05}, "right": {"inner": 0.05}}})); g.plug(1)
    g.move(1, "RX", 0.8); g.move(1, "LX", 0.15); o = g.step()
    r.check("V14d mirror filter: left thumb moving along (15%) is ignored while the right works", o.axes["LX"] == 0.0 and o.axes["RX"] > 0.7, repr(o))
    g.move(1, "LX", 0.5); o = g.step()
    r.check("V14e a real left move still counts", o.axes["LX"] > 0.3, repr(o))
    g = Rig(prof(devices={"1": {"left": {"inner": 0.06, "drift_fix": True}}})); g.plug(1)
    g.move(1, "LX", 0.09); g.step(n=50)
    before = g.trace[-1][1].axes["LX"]
    g.step(dt=0.01, n=300); after = g.trace[-1][1].axes["LX"]
    r.check("V14f drift: stick resting at 9% -> quietly fixed (reads 0 after 2 s)", before != 0.0 and after == 0.0, f"{before} -> {after}")
    r.check("V14g drift is reported for the banner", bool(g.eng.drift()), str(g.eng.drift()))

    # V15 fix 2: printed letters for the game (Pro 2 printed B is bottom = game A; option swaps)
    g = Rig(prof(devices={"1": {"printed_to_game": True}})); g.plug(1)
    g.press(1, "B"); o = g.step()        # pygame says "B" = the RIGHT button, printed "A" on the Pro 2
    r.check("V15 printed-letters option: printed A (right button) = game A", o.buttons["A"] and not o.buttons["B"], repr(o))

    # V16 voice: matching, confirm, huh, wake, run_command
    book = V.CommandBook({"commands": [{"say": "reload", "do": {"press": "X"}}, {"say": "quit game", "do": "x", "confirm": True}]},
                         {"reload": ["we load"]})
    r.check("V16 voice: exact phrase", book.match("Reload!")["say"] == "reload")
    r.check("V16b voice: learned way of saying it (say it 3 times)", (book.match("we load") or {}).get("say") == "reload")
    r.check("V16c voice: phrase inside a longer line", (book.match("okay reload now") or {}).get("say") == "reload")
    r.check("V16d voice: unknown words = nothing", book.match("banana") is None)
    tmp = tempfile.mkdtemp()
    vo = V.Voice({"enabled": False, "commands": [{"say": "reload", "do": {"press": "X"}},
                                                  {"say": "quit game", "do": {"action": {"type": "key", "keys": "alt+f4"}}, "confirm": True}]}, tmp)
    r.check("V16e unsure (40%) = huh, nothing done", vo.heard("reload", conf=0.4) is None)
    r.check("V16f sure = fires", (vo.heard("reload", conf=0.9) or {}).get("say") == "reload")
    r.check("V16g quit needs CONFIRM: not fired yet", vo.heard("quit game", now=10.0) is None)
    r.check("V16h ...then 'confirm' within 4 s fires it", (vo.heard("confirm", now=12.0) or {}).get("say") == "quit game")
    vo.heard("quit game", now=20.0)
    r.check("V16i confirm too late (6 s) does nothing", vo.heard("confirm", now=26.0) is None)
    vo.mode = "wake"
    r.check("V16j wake mode: no wake word = ignored", vo.heard("reload", now=30.0) is None)
    r.check("V16k wake mode: 'squirrel reload' fires", (vo.heard("squirrel reload", now=31.0) or {}).get("say") == "reload")
    r.check("V16l sounds written (DVIC's own chimes, fix 12)", os.path.exists(os.path.join(tmp, "sounds", "dvic-chime.wav")))
    g = Rig(prof()); g.plug(1)

    class A:
        ran = []

        def run(self, a):
            self.ran.append(a)
    V.run_command({"say": "reload", "do": {"press": "X"}}, g.eng, A(), lambda: None)
    o = g.step()
    r.check("V16m voice 'reload' presses X for the game", o.buttons["X"], repr(o))
    o = g.step(n=50)
    r.check("V16n ...and lets go by itself", not o.buttons["X"], repr(o))
    V.run_command({"say": "t", "do": {"toggle": "LB"}}, g.eng, A(), lambda: None); o = g.step()
    r.check("V16o voice toggle shows in the TOGGLE ON banner", o.buttons["LB"] and any("LB" in t for t in g.eng.toggles_on()), str(g.eng.toggles_on()))
    V.run_command({"say": "home", "do": "home"}, g.eng, A(), lambda: None); o = g.step()
    r.check("V16p voice 'home' clears it", not o.buttons["LB"], repr(o))

    # V17 chaos with EVERY fixer on (his way): then let go -> nothing stuck
    stuck = 0
    for seed in range(150):
        rnd = random.Random(500 + seed)
        dv = {"bounce_ms": 80, "flicker_ms": 15, "stretch_ms": 80, "mirror": 0.2,
              "left": {"inner": 0.12, "curve": rnd.choice(["gentle", "aggressive", "s-curve"]), "smooth_ms": 60, "drift_fix": True},
              "right": {"inner": 0.1, "outer": 0.9}}
        p = prof(devices={"1": dv, "2": dv, "3": dv}, same_press=rnd.choice(["last_wins", "smooth", "assist", "override:2"]),
                 takeover=0.18, trigger_deadzone=0.1, watchdog={"warn": 8, "release": 10},
                 palm=[{"ignore": ["1", "B"], "while": ["1", "RB"]}])
        p["layers"]["base"] += [{"from": ["1", "LS"], "tap": "A", "double": "Y", "hold": "X"},
                                {"from": ["3", "START"], "to": "START", "confirm": 1.0}]
        g = Rig(p)
        for s in (1, 2, 3):
            g.plug(s)
        for _ in range(400):
            s = str(rnd.choice([1, 2, 3])); k = rnd.random()
            if k < 0.04:
                if s in g.devs: g.unplug(s)
                else: g.plug(s)
            elif s in g.devs:
                if k < 0.6:
                    b = rnd.choice(BUTTONS); g.devs[s].buttons[b] = not g.devs[s].buttons.get(b, False)
                else:
                    a = rnd.choice(AXES); g.devs[s].axes[a] = rnd.uniform(-1, 1) if a not in ("LT", "RT") else rnd.random()
            g.step(dt=rnd.choice([0.002, 0.004, 0.02]))
        for s in (1, 2, 3):
            if str(s) not in g.devs: g.plug(s)
            g.devs[str(s)].buttons.clear(); g.devs[str(s)].axes.clear()
        g.step(n=100)
        g.press(2, "GUIDE"); g.step(); g.release(2, "GUIDE"); o = g.step(n=150)
        if any(o.buttons.values()) or any(abs(v) > 1e-6 for v in o.axes.values()):
            stuck += 1
    r.check("V17 150 chaos runs with every fixer ON: everything lets go", stuck == 0, f"{stuck} stuck")
    return r.show(), None


if __name__ == "__main__":
    run()
