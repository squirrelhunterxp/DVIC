"""CLAUDE'S SIMULATION - the normal, straight-line way of using it."""
from harness import Rig, Report, base_profile
from dvic import protocol


def run():
    r = Report("CLAUDE'S SIM (normal use)")
    g = Rig(base_profile())
    g.plug(1); g.plug(2)

    g.press(1, "X"); o = g.step()
    r.check("C1 X on controller 1 comes out as A", o.buttons["A"] and not o.buttons["X"])
    g.release(1, "X"); o = g.step()
    r.check("C2 release -> A off", not o.buttons["A"])

    g.press(2, "A"); o = g.step()
    r.check("C3 A on controller 2 comes out as X", o.buttons["X"] and not o.buttons["A"])
    g.release(2, "A"); g.step()

    g.press(1, "B"); o = g.step()
    r.check("C4 unmapped button passes through", o.buttons["B"])
    g.release(1, "B"); g.step()

    g.press(2, "LB"); g.step()
    g.press(1, "A"); o = g.step()
    r.check("C5 hold SHIFT 1 (ctrl 2 LB): ctrl 1 A becomes Y", o.buttons["Y"] and not o.buttons["A"])
    r.check("C6 shift key itself never reaches the game", not o.buttons["LB"])
    g.release(1, "A"); g.release(2, "LB"); o = g.step()
    g.press(1, "A"); o = g.step()
    r.check("C7 shift released: A is A again", o.buttons["A"] and not o.buttons["Y"])
    g.release(1, "A"); g.step()

    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    r.check("C8 tap lock shift -> SHIFT 2 stays on", "SHIFT 2" in g.eng.active)
    g.press(2, "RB"); g.step(); g.release(2, "RB"); g.step()
    r.check("C9 tap again -> SHIFT 2 off", "SHIFT 2" not in g.eng.active)

    g.move(1, "LX", 0.8); o = g.step()
    r.check("C10 stick passes through", abs(o.axes["LX"] - 0.8) < 1e-6)
    g.move(1, "LX", 0.05); o = g.step()
    r.check("C11 deadzone zeroes small wiggle", o.axes["LX"] == 0.0)
    g.move(1, "LX", 0.0); g.step()

    n0 = len(g.fired)
    g.press(2, "BACK"); g.step(n=20)
    r.check("C12 action fires once while held", len(g.fired) - n0 == 1, f"fired {len(g.fired) - n0}")
    g.release(2, "BACK"); g.step()

    out = g.step()
    pkt = protocol.encode(out)
    r.check("C13 ESP32 packet encodes/decodes", protocol.decode(pkt) is not None)
    return r.show(), g


if __name__ == "__main__":
    run()
