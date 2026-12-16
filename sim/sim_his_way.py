"""
HIS SIMULATION - the Squirrel Hunter XP way: odd orders, unplugging mid-press,
letting go in the wrong order, two people mashing, random chaos.
"""
import random
from harness import Rig, Report, base_profile
from dvic.slots import SlotManager
from dvic import protocol
from dvic.engine import OutputState, BUTTONS, AXES


def neutral(o):
    return not any(o.buttons.values()) and all(abs(v) < 1e-9 for v in o.axes.values())


class FakePadFirmware:
    """Line-for-line Python copy of DVIC_Pad.ino's packet reader + failsafe."""
    def __init__(self):
        self.buf, self.have = [], 0
        self.state = None
        self.last_good = 0
        self.released = True

    def feed(self, data, now_ms):
        for c in data:
            if self.have == 0 and c != protocol.START:
                continue
            self.buf.append(c); self.have += 1
            if self.have == protocol.PACKET_LEN:
                p = bytes(self.buf)
                if protocol.decode(p) is not None:
                    self.state = protocol.decode(p); self.released = False
                    self.last_good = now_ms
                    self.buf, self.have = [], 0
                else:
                    nxt = next((i for i in range(1, protocol.PACKET_LEN) if self.buf[i] == protocol.START), -1)
                    if nxt < 0:
                        self.buf, self.have = [], 0
                    else:
                        self.buf = self.buf[nxt:]; self.have = len(self.buf)

    def tick(self, now_ms):
        if not self.released and now_ms - self.last_good > 500:
            self.state = "RELEASED"; self.released = True


def run():
    r = Report("HIS SIM (Squirrel Hunter XP way)")

    # H1 hold A, THEN shift -> must stay A (no surprise swap mid-press)
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(1, "A"); g.step(); g.press(2, "LB"); o = g.step()
    r.check("H1 holding A then pressing shift keeps A (no flip to Y)", o.buttons["A"] and not o.buttons["Y"], repr(o))

    # H2 shift + A -> Y, let go of SHIFT first, A still held
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "LB"); g.step(); g.press(1, "A"); g.step(); g.release(2, "LB"); o = g.step()
    r.check("H2 let go of shift first: still Y, no A flash", o.buttons["Y"] and not o.buttons["A"], repr(o))
    g.release(1, "A"); o = g.step()
    r.check("H2b then let go of A: nothing stuck", neutral(o), repr(o))

    # H3 unplug controller while holding a button
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(1, "X"); g.step(); g.unplug(1); o = g.step()
    r.check("H3 unplug mid-press releases it", neutral(o), repr(o))

    # H4 unplug the controller that is HOLDING the shift
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "LB"); g.step(); g.unplug(2); g.step()
    g.press(1, "A"); o = g.step()
    r.check("H4 unplug shift owner -> shift ends", o.buttons["A"] and "SHIFT 1" not in g.eng.active, repr(o))

    # H4b plug it back in STILL holding LB (button stuck down on reconnect)
    g.release(1, "A"); g.step()
    g.plug(2); g.press(2, "LB"); o = g.step()
    r.check("H4b replug with shift held: no ghost LB to the game", not o.buttons["LB"], repr(o))

    # H5 slots stay the same when replugged in reverse order
    sm = SlotManager()
    a = sm.connect("padA#0"); b = sm.connect("padB#0")
    sm.disconnect("padA#0"); sm.disconnect("padB#0")
    b2 = sm.connect("padB#0"); a2 = sm.connect("padA#0")
    r.check("H5 replug in reverse order keeps slot numbers", a == a2 and b == b2, f"{a},{b} -> {a2},{b2}")
    clk = [100.0]; sm.clock = lambda: clk[0]
    sm.disconnect("padA#0"); clk[0] += 7.0; c = sm.connect("padC#0")
    a3 = sm.connect("padA#0")
    r.check("H5b new pad (plugged in later) grabs a free slot, old pad gets its own back", a3 == a, f"A was {a}, now {a3}, C got {c}")
    # H5c (fix 3) arcade stick mode switch: it leaves and comes back as a 'new' pad 1 s later -> same slot
    sm2 = SlotManager(); clk2 = [0.0]; sm2.clock = lambda: clk2[0]
    s1 = sm2.connect("arcadeX#0"); sm2.connect("pro2#0"); sm2.disconnect("arcadeX#0"); clk2[0] += 1.0
    s2 = sm2.connect("arcadeSwitch#0")
    r.check("H5c mode switch = 'new' controller keeps its slot (fix 3)", s1 == s2, f"{s1} -> {s2}")
    # H5d (fix 4) slots remembered after a restart (slots.json)
    import tempfile, os
    tf = os.path.join(tempfile.mkdtemp(), "slots.json")
    sm3 = SlotManager(path=tf); sm3.connect("x#0"); sm3.connect("y#0")
    sm4 = SlotManager(path=tf); y2 = sm4.connect("y#0"); x2 = sm4.connect("x#0")
    r.check("H5d restart: plugged in the other order, slots stay the same (fix 4)", (x2, y2) == ("1", "2"), f"{x2},{y2}")

    # H6 two people push the same stick opposite ways (last mover wins, then hand-back)
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.move(1, "LX", 1.0); g.step(n=5)
    g.move(2, "LX", -1.0); o = g.step()
    r.check("H6 last mover wins", o.axes["LX"] == -1.0, repr(o))
    g.move(1, "LX", 0.6); o = g.step()
    r.check("H6b first person moves again -> takes it back", abs(o.axes["LX"] - 0.6) < 1e-6, repr(o))
    g.move(2, "LX", 0.0); g.move(1, "LX", 0.0); o = g.step()
    r.check("H6c both let go -> centered", o.axes["LX"] == 0.0, repr(o))

    # H6d helper holds stick still while player wiggles; helper lets go
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.move(2, "LX", -1.0); g.step(n=3); g.move(1, "LX", 0.5); g.step(n=3)
    g.move(1, "LX", 0.0); o = g.step()
    r.check("H6d player lets go -> helper's held stick shows again", o.axes["LX"] == -1.0, repr(o))

    # H7 assist mode adds and clamps
    g = Rig(base_profile(same_press="assist")); g.plug(1); g.plug(2)
    g.move(1, "LX", 0.7); g.move(2, "LX", 0.7); o = g.step()
    r.check("H7 assist adds and clamps to 1.0", o.axes["LX"] == 1.0, repr(o))

    # H8 override: helper (slot 2) wins while touching, gives back when hands off
    g = Rig(base_profile(same_press="override:2")); g.plug(1); g.plug(2)
    g.move(1, "LX", 0.5); g.step(n=3); g.move(2, "LX", -0.9); o = g.step()
    r.check("H8 helper override wins", abs(o.axes["LX"] + 0.9) < 1e-6, repr(o))
    g.move(2, "LX", 0.0); o = g.step()
    r.check("H8b helper hands off -> player in control instantly", abs(o.axes["LX"] - 0.5) < 1e-6, repr(o))

    # H9/H10 lock shift + toggle, then leave layer / home
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    g.press(1, "Y"); g.step(); g.release(1, "Y"); o = g.step()
    r.check("H9 toggle in lock layer turns LB on", o.buttons["LB"], repr(o))
    g.press(2, "GUIDE"); g.step(); g.release(2, "GUIDE"); o = g.step()
    r.check("H9b HOME turns lock shift off", "SHIFT 2" not in g.eng.active)
    r.check("H10 HOME also lets go of toggled buttons (no stuck LB)", not o.buttons["LB"], repr(o))

    # H10b unplug while a toggle is on -> must not stay held forever
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    g.press(1, "Y"); g.step(); g.release(1, "Y"); g.step()
    g.unplug(1); o = g.step()
    r.check("H10b unplug toggle owner -> toggle off", not o.buttons["LB"], repr(o))
    g.plug(1); o = g.step()
    r.check("H10c replug -> toggle does NOT come back on by itself", not o.buttons["LB"], repr(o))

    # H11 turbo, shift released mid-turbo, then button released
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "LB"); g.step(); g.press(1, "B"); g.step()
    g.release(2, "LB")
    flips, last = 0, None
    for _ in range(250):
        o = g.step(); v = o.buttons["RB"]
        if last is not None and v != last:
            flips += 1
        last = v
    r.check("H11 turbo keeps pulsing after shift let go (latched)", flips >= 10, f"flips={flips}")
    g.release(1, "B"); o = g.step()
    r.check("H11b release -> RB off, no B leak", neutral(o), repr(o))

    # H12/H13 combo shift, keys in reverse order, and one key alone
    g = Rig(base_profile()); g.plug(1); g.plug(3)
    g.press(3, "RB"); g.step(); g.press(3, "LB"); g.step()
    g.press(1, "A"); o = g.step()
    r.check("H13 combo shift works pressed in reverse order", o.buttons["B"] and not o.buttons["A"], repr(o))
    g.release(1, "A"); g.release(3, "LB"); g.release(3, "RB"); g.step()
    g.press(3, "LB"); o = g.step()
    r.check("H12 one combo key alone: shift NOT on", "COMBO" not in g.eng.active)

    # H15 two people hold the same button; one lets go
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(1, "B"); g.press(2, "B"); g.step(); g.release(1, "B"); o = g.step()
    r.check("H15 other person still holding -> B stays on", o.buttons["B"], repr(o))

    # H16 stick held while shift moves it from LX to RX
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.move(1, "LX", 0.9); g.step(); g.press(2, "LB"); o = g.step()
    r.check("H16 shift moves stick to RX, LX drops to 0 (not stuck)", o.axes["LX"] == 0.0 and abs(o.axes["RX"] - 0.9) < 1e-6, repr(o))
    g.release(2, "LB"); o = g.step()
    r.check("H16b shift off -> back on LX, RX released", abs(o.axes["LX"] - 0.9) < 1e-6 and o.axes["RX"] == 0.0, repr(o))

    # H17 eleventh device
    sm = SlotManager()
    got = [sm.connect(f"p{i}") for i in range(11)]
    r.check("H17 11th device refused, first 10 get 1-10", got[10] is None and got[:10] == [str(i) for i in range(1, 11)], str(got))

    # H18 action while toggling lock layer on and off with START held
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    n0 = len(g.fired)
    g.press(1, "START"); g.step(n=5)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step(n=5)
    r.check("H18 program launches once, not again when layer flips", len(g.fired) - n0 == 1, f"fired {len(g.fired) - n0}")
    g.release(1, "START"); o = g.step()
    r.check("H18b START never leaked to the game while it was an action", not any(t[1].buttons["START"] for t in g.trace[-12:]))

    # H19 chaos fuzz x 300 runs: random presses/moves/unplugs, then everyone lets go + HOME
    stuck = 0
    for seed in range(300):
        rnd = random.Random(seed)
        g = Rig(base_profile(same_press=rnd.choice(["last_wins", "assist", "override:2"])))
        for s in (1, 2, 3):
            g.plug(s)
        for _ in range(400):
            s = str(rnd.choice([1, 2, 3]))
            k = rnd.random()
            if k < 0.05:
                if s in g.devs: g.unplug(s)
                else: g.plug(s)
            elif s in g.devs:
                if k < 0.6:
                    b = rnd.choice(BUTTONS)
                    g.devs[s].buttons[b] = not g.devs[s].buttons.get(b, False)
                else:
                    a = rnd.choice(AXES)
                    g.devs[s].axes[a] = rnd.uniform(-1, 1) if a not in ("LT", "RT") else rnd.random()
            g.step()
        for s in (1, 2, 3):
            if str(s) not in g.devs: g.plug(s)
            g.devs[str(s)].buttons.clear(); g.devs[str(s)].axes.clear()
        g.step(n=3)
        g.press(2, "GUIDE"); g.step(); g.release(2, "GUIDE"); o = g.step(n=3)
        if not neutral(o):
            stuck += 1
    r.check("H19 300 chaos runs: everything lets go at the end", stuck == 0, f"{stuck} runs left something stuck")

    # H20 ESP32 firmware reader: garbage, split packets, 0xA5 inside, bad checksum, PC goes quiet
    fw = FakePadFirmware()
    o = OutputState(); o.buttons["A"] = True; o.axes["LX"] = -0.36   # -0.36*127 = -46 ~ includes odd bytes
    good = protocol.encode(o)
    fw.feed(b"\x00\xff\xa5\x13garbage", 0)
    fw.feed(good[:5], 1); fw.feed(good[5:], 2)
    r.check("H20 split packet after garbage still read", isinstance(fw.state, dict) and fw.state["buttons"] & 1, str(fw.state))
    # make a packet whose body contains 0xA5
    o2 = OutputState(); o2.axes["LX"] = 0.0; o2.axes["RX"] = -91 / 127   # int8 -91 == 0xA5
    p2 = protocol.encode(o2)
    bad = bytearray(protocol.encode(o)); bad[12] ^= 0xFF
    fw2 = FakePadFirmware(); fw2.feed(bytes(bad) + p2, 10)
    r.check("H20b packet with 0xA5 inside, after a corrupt one, still read", isinstance(fw2.state, dict) and fw2.state["RX"] == -91, str(fw2.state))
    fw2.tick(400)
    r.check("H20c PC quiet 0.39 s: pad keeps state", isinstance(fw2.state, dict))
    fw2.tick(520)
    r.check("H20d PC quiet >0.5 s (crash/unplug): pad lets go of everything", fw2.state == "RELEASED")

    # ---------------- round 3 extra (his way) ----------------
    # H21 sloppy profile: slots typed as numbers, empty shift layer, rule for a pad that is not plugged in
    p = base_profile()
    p["layers"]["base"].append({"from": [1, "B"], "to": "Y"})
    p["layers"]["base"].append({"from": ["9", "A"], "to": "B"})
    p["shifts"].append({"name": "EMPTY", "keys": [[1, "RS"]], "mode": "hold"})
    try:
        g = Rig(p); g.plug(1); g.plug(2)
        g.press(1, "B"); o = g.step()
        ok = o.buttons["Y"]
        g.press(1, "RS"); o = g.step(); g.release(1, "RS"); g.release(1, "B"); o = g.step()
        ok = ok and neutral(o)
        r.check("H21 sloppy profile (numbers for slots, empty layer, missing pad) works", ok, repr(o))
    except Exception as ex:
        r.check("H21 sloppy profile (numbers for slots, empty layer, missing pad) works", False, repr(ex))

    # H22 button -> stick and trigger -> button
    p = base_profile()
    p["layers"]["base"] += [{"from": ["1", "DLEFT"], "to": "LX", "value": -1.0},
                            {"from": ["1", "LT"], "to": "A"}]
    g = Rig(p); g.plug(1)
    g.press(1, "DLEFT"); o = g.step()
    r.check("H22 D-pad left drives the stick full left", o.axes["LX"] == -1.0 and not o.buttons["DLEFT"], repr(o))
    g.release(1, "DLEFT"); g.move(1, "LT", 0.8); o = g.step()
    r.check("H22b trigger squeezed acts as A", o.buttons["A"] and o.axes["LT"] == 0.0, repr(o))
    g.move(1, "LT", 0.0); o = g.step()
    r.check("H22c let go of both -> nothing stuck", neutral(o), repr(o))

    # H23 10 pads, unplug all, replug in random order x 200
    badslots = 0
    for seed in range(200):
        rnd = random.Random(1000 + seed); sm = SlotManager()
        first = {f"pad{i}": sm.connect(f"pad{i}") for i in range(10)}
        for k in first: sm.disconnect(k)
        order = list(first); rnd.shuffle(order)
        again = {k: sm.connect(k) for k in order}
        if again != first: badslots += 1
    r.check("H23 10 pads replugged in random order keep their slots (200 tries)", badslots == 0, f"{badslots} bad")

    # H24 keyboard output, chaos, then let go: no key left held down on the PC
    import sys, types
    held = set()
    class FakeCtl:
        def press(self, k): held.add(k)
        def release(self, k): held.discard(k)
    class FakeKey:
        space = "SPACE"
    fake = types.ModuleType("pynput"); fake.keyboard = types.ModuleType("pynput.keyboard")
    fake.keyboard.Controller = FakeCtl; fake.keyboard.Key = FakeKey
    sys.modules["pynput"] = fake; sys.modules["pynput.keyboard"] = fake.keyboard
    from dvic.outputs import KeyboardOutput
    ko = KeyboardOutput({"A": "space", "B": "e", "X": "r", "LX+": "d", "LX-": "a", "LY-": "w", "LY+": "s"})
    rnd = random.Random(7); g = Rig(base_profile()); g.plug(1); g.plug(2)
    for _ in range(3000):
        s = rnd.choice(["1", "2"])
        if rnd.random() < 0.5:
            b = rnd.choice(["A", "B", "X", "LB"]); g.devs[s].buttons[b] = not g.devs[s].buttons.get(b, False)
        else:
            g.devs[s].axes[rnd.choice(["LX", "LY"])] = rnd.uniform(-1, 1)
        ko.send(g.step())
    for s in ("1", "2"):
        g.devs[s].buttons.clear(); g.devs[s].axes.clear()
    ko.send(g.step(n=2))
    r.check("H24 keyboard mode chaos: every key released at the end", not held, str(held))
    ko.send(g.step()); ko.release_all()
    r.check("H24b panic button releases all keys", not held, str(held))

    # H25 turbo held for 10 minutes keeps a steady beat (no drift / no freeze)
    g = Rig(base_profile()); g.plug(1); g.plug(2)
    g.press(2, "LB"); g.step(); g.press(1, "B"); g.step()
    ups = 0; last = False
    for _ in range(int(600 / 0.004)):
        g.clock.t += 0.004
        o = g.eng.update(g.devs); v = o.buttons["RB"]
        if v and not last: ups += 1
        last = v
    r.check("H25 turbo 8/sec for 10 min = about 4800 presses", 4750 <= ups <= 4850, f"{ups}")

    # H26 action key combo text with spaces/caps never crashes
    from dvic.outputs import ActionRunner
    ar = ActionRunner.__new__(ActionRunner); ar.kb = None; ar.tts = None
    try:
        ar._run_now({"type": "key", "keys": " ctrl + shift + s "}); ar._run_now({"type": "nope"})
        ar._run_now({"type": "key", "keys": ""})
        r.check("H26 messy action text never crashes", True)
    except Exception as ex:
        r.check("H26 messy action text never crashes", False, repr(ex))

    return r.show(), g


if __name__ == "__main__":
    run()
