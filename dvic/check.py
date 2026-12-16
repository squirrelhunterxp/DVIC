"""
DVIC launch check (v1.0) - Squirrel Hunter XP · Claude AI
Checks every part, then writes a traffic-light board (DVIC-check.html) and opens
it in the browser, plus DVIC-check.txt that Claude can read.
GREEN = good, YELLOW = works but something to know, RED = this is what's broken.
"""
import json
import os
import platform
import sys
import time
import traceback
import webbrowser

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
rows = []   # (light, name, detail)


def add(light, name, detail=""):
    rows.append((light, name, str(detail)))


def try_import(mod, name, needed=True, extra=None):
    try:
        m = __import__(mod)
        ver = getattr(m, "__version__", "") or getattr(getattr(m, "version", None), "ver", "")
        add("GREEN", name, f"loaded {ver}".strip())
        if extra:
            extra(m)
        return m
    except Exception as ex:
        add("RED" if needed else "YELLOW", name, f"{type(ex).__name__}: {ex}")
        return None


def controllers(pg):
    os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")
    os.environ.setdefault("SDL_JOYSTICK_RAWINPUT", "0")
    pg.init()
    pg.joystick.init()
    time.sleep(0.5)
    pg.event.get()
    n = pg.joystick.get_count()
    names = [pg.joystick.Joystick(i).get_name() for i in range(n)]
    if n == 0:
        add("YELLOW", "Controllers found", "0 - plug them in, then they show up in the program window")
    else:
        add("GREEN", "Controllers found", f"{n}: " + " | ".join(names))


def run():
    add("GREEN", "Python", f"{platform.python_version()} at {sys.executable}")
    try_import("tkinter", "Window maker (tkinter)")
    try_import("pygame", "Controller reader (pygame-ce)", extra=controllers)
    try_import("serial", "ESP32 link (pyserial)", needed=False)
    try_import("pynput", "Keyboard output (pynput)", needed=False)
    try_import("pyttsx3", "Talking actions (pyttsx3)", needed=False)
    # v0.2 parts
    try:
        import vosk  # noqa: F401
        import sounddevice  # noqa: F401
        mdir = os.path.join(HERE, "voice-model")
        if os.path.isdir(mdir) and os.listdir(mdir):
            add("GREEN", "Voice commands (offline)", "installed + voice model found")
        else:
            add("YELLOW", "Voice commands (offline)", "voice model missing - run Install Voice.bat (everything else works)")
    except Exception:
        add("YELLOW", "Voice commands (offline)", "not installed yet - run Install Voice.bat when you want voice (everything else works)")
    web = os.path.join(HERE, "dvic", "web")
    if all(os.path.exists(os.path.join(web, f)) for f in ("live.html", "chase.html", "doubletap.html")):
        add("GREEN", "Live page + check-up tests", "live page, Chase the Squirrel, Double-Tap Test")
    else:
        add("RED", "Live page + check-up tests", "files missing in dvic\\web - copy the whole folder again")
    try:
        from dvic import hide
        add("GREEN" if hide.find_cli() else "YELLOW", "Hide real pads (HidHide)",
            "installed" if hide.find_cli() else "not installed - only needed for Xbox mode (games may see 2 pads)")
    except Exception as ex:
        add("YELLOW", "Hide real pads (HidHide)", ex)
    prof = os.path.join(HERE, "profiles", "default.json")
    try:
        with open(prof, encoding="utf-8") as f:
            p = json.load(f)
        add("GREEN", "Profile default.json", f"output = {p.get('output')}, same_press = {p.get('same_press')}")
    except Exception as ex:
        add("RED", "Profile default.json", ex)
    try:
        sys.path.insert(0, HERE)
        from dvic.engine import Engine
        Engine(p)
        add("GREEN", "Engine", "starts with your profile")
    except Exception as ex:
        add("RED", "Engine", ex)


def write():
    reds = [r for r in rows if r[0] == "RED"]
    top = ("RED", "NOT READY - the red line is what's wrong") if reds else ("GREEN", "READY - the program window opens next")
    col = {"GREEN": "#3fbf4f", "YELLOW": "#f2c94c", "RED": "#e5533d"}
    stamp = time.strftime("%Y-%m-%d %H:%M:%S")
    with open(os.path.join(HERE, "DVIC-check.txt"), "w", encoding="utf-8") as f:
        f.write(f"DVIC check {stamp}\nOVERALL: {top[0]} {top[1]}\n")
        for light, name, detail in rows:
            f.write(f"[{light}] {name}: {detail}\n")
    lines = "".join(
        f'<div class="row"><span class="dot" style="background:{col[l]}"></span>'
        f'<b>{n}</b><span class="d">{d.replace("<", "&lt;")}</span></div>' for l, n, d in rows)
    html = f"""<!DOCTYPE html><html><head><meta charset="utf-8"><title>DVIC check</title>
<style>body{{background:#14170f;color:#dfe5d0;font:18px Segoe UI,Arial;margin:30px}}
h1{{color:#e8b04a;margin:0}} .big{{display:flex;align-items:center;gap:18px;margin:22px 0;font-size:30px;font-weight:bold}}
.light{{width:70px;height:70px;border-radius:50%;background:{col[top[0]]};box-shadow:0 0 30px {col[top[0]]}}}
.row{{display:flex;align-items:center;gap:14px;padding:10px 14px;margin:6px 0;background:#20261a;border-radius:10px}}
.dot{{width:24px;height:24px;border-radius:50%;flex:none}} .d{{color:#a9b39a;margin-left:auto;text-align:right}}
.f{{color:#8f9a80;margin-top:20px;font-size:14px}}</style></head><body>
<h1>Disabled Veterans Input Changer v1.0 — Launch Check</h1><div class="f">{stamp} · Squirrel Hunter XP · Claude AI</div>
<div class="big"><div class="light"></div>{top[1]}</div>{lines}
<div class="f">Green = good · Yellow = works, something to know · Red = broken. Tell Claude "check the log".</div></body></html>"""
    path = os.path.join(HERE, "DVIC-check.html")
    with open(path, "w", encoding="utf-8") as f:
        f.write(html)
    return path, not reds


if __name__ == "__main__":
    try:
        run()
    except Exception:
        add("RED", "Check crashed", traceback.format_exc().splitlines()[-1])
    path, ok = write()
    print(open(os.path.join(HERE, "DVIC-check.txt"), encoding="utf-8").read())
    # fix 13: the check page only opens when something is RED (no new tab every launch)
    if "--no-browser" not in sys.argv and not ok:
        webbrowser.open("file:///" + path.replace("\\", "/"))
    sys.exit(0 if ok else 1)
