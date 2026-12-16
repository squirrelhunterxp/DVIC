"""
Disabled Veterans Input Changer - v1.0 (first public release, built as v0.2)
Credits: Squirrel Hunter XP · Claude AI

Run:  python -m dvic.main                 (uses profiles/default.json)
      python -m dvic.main myprofile.json
      python -m dvic.main --headless      (no window, prints changes)
"""
import json
import os
import shutil
import sys
import time
import webbrowser

from .engine import Engine
from .outputs import make_output, ActionRunner, ScreenOutput
from . import webview
from . import voice as voicemod

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TICK_MS = 4            # 250 updates a second
VERSION = "1.0"


def load_profile(path):
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def open_live():
    """Open the live page in CHROME (the controller tests need Chrome/Edge; his browser is Chrome),
    falling back to the default browser."""
    url = f"http://localhost:{webview.PORT}"
    for p in (os.path.expandvars(r"%ProgramFiles%\Google\Chrome\Application\chrome.exe"),
              os.path.expandvars(r"%ProgramFiles(x86)%\Google\Chrome\Application\chrome.exe"),
              os.path.expandvars(r"%LocalAppData%\Google\Chrome\Application\chrome.exe")):
        if os.path.exists(p):
            try:
                import subprocess
                subprocess.Popen([p, url])
                return
            except Exception:
                pass
    webbrowser.open(url)


def load_json(path, default):
    try:
        with open(path, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return default


class App:
    def __init__(self, profile_path, headless=False):
        self.profile_path = profile_path
        self.profile = load_profile(profile_path)
        self.backed_up = False
        self.engine = Engine(self.profile)
        from .inputs import InputReader
        self.reader = InputReader(skip_names=self.profile.get("skip_devices", []), folder=HERE)
        self.reader.poll()                       # pick up the real pads first
        try:
            if self.profile.get("output") == "xbox":
                self.reader.ignore_xbox_until = time.monotonic() + 3.0
            self.output = make_output(self.profile)
        except Exception as ex:
            print("Output", self.profile.get("output"), "could not start:", ex)
            print("Falling back to SCREEN mode (nothing is sent to games).")
            self.output = ScreenOutput()
        self.hide_msg = ""
        if self.output.name == "xbox" and self.profile.get("hide_real_pads", True):
            from . import hide
            ok, self.hide_msg = hide.hide_real_pads()
            print(self.hide_msg, flush=True)
        self.actions = ActionRunner()
        sounds = voicemod.make_sounds(os.path.join(HERE, "sounds"))
        ActionRunner.chime = os.path.join(sounds, "dvic-chime.wav")
        ActionRunner.voice_name = self.profile.get("dvic_voice")
        self.voice = voicemod.Voice(self.profile.get("voice", {}), HERE)
        self._ptt_key()
        self.settings_path = os.path.join(HERE, "settings.json")
        self.settings = load_json(self.settings_path, {})
        self.headless = headless
        self.last_print = ""
        self.running = True
        self.last_pub = 0.0
        self.last_hist = time.monotonic()
        self.hist_dir = os.path.join(HERE, "history")
        self.raw_devs = {}
        self.msg = ""
        webview.results_dir = os.path.join(HERE, "Test results")
        webview.start()

    def _ptt_key(self):
        v = self.profile.get("voice", {})
        k = v.get("ptt")
        self.ptt_key = (str(k[0]), k[1]) if k and v.get("mode", "ptt") == "ptt" and v.get("enabled", True) else None
        if self.ptt_key:
            try:
                __import__("vosk")              # voice not installed: the button stays a normal button
            except Exception:
                self.ptt_key = None
        if self.ptt_key:
            self.engine.reserved.add(self.ptt_key)   # the talk button never reaches the game

    # -------------------------------------------------- one loop step
    def step(self):
        for name, data in webview.take_actions():
            try:
                self.page_action(name, data)
            except Exception as ex:
                print("page action failed:", name, repr(ex), flush=True)
                self.msg = f"That didn't work: {ex}"
        devs = self.reader.poll()
        self.raw_devs = devs
        if self.ptt_key:
            d = devs.get(self.ptt_key[0])
            self.voice.set_ptt(bool(d and d.pressed(self.ptt_key[1])))
        while not self.voice.commands.empty():
            voicemod.run_command(self.voice.commands.get(), self.engine, self.actions, self.panic)
        out = self.engine.update(devs)
        self.publish(devs, out)
        for act in self.engine.actions:
            self.actions.run(act)
        try:
            self.output.send(out)
        except Exception as ex:
            print("send failed:", ex)
        self.history()
        return devs, out

    def history(self):
        """#21: every minute, keep a small record of how the controls are doing (on this PC only)."""
        now = time.monotonic()
        if now - self.last_hist < 60:
            return
        self.last_hist = now
        try:
            os.makedirs(self.hist_dir, exist_ok=True)
            rec = {"time": time.strftime("%Y-%m-%d %H:%M"), "health": self.engine.health(),
                   "drift": self.engine.drift(), "names": self.reader.names()}
            with open(os.path.join(self.hist_dir, time.strftime("%Y-%m-%d") + ".jsonl"), "a", encoding="utf-8") as f:
                f.write(json.dumps(rec) + "\n")
        except Exception as ex:
            print("history not saved:", ex, flush=True)

    def publish(self, devs, out):
        now = time.monotonic()
        if now - self.last_pub < 0.033:          # about 30 updates a second for the page
            return
        self.last_pub = now
        info = self.reader.info()
        e = self.engine
        webview.publish({
            "version": VERSION,
            "profile": os.path.basename(self.profile_path),
            "output": self.output.name.upper(),
            "hide": self.hide_msg,
            "same_press": e.same_press,
            "time": time.strftime("%H:%M:%S"),
            "beat": round(time.time(), 2),
            "layers": list(e.active),
            "toggles": e.toggles_on(),
            "warnings": e.warnings,
            "confirming": e.confirming,
            "health": e.health(),
            "drift": e.drift(),
            "msg": self.msg,
            "out": {"buttons": out.buttons, "axes": out.axes},
            "devices": [{"slot": s, "name": info.get(s, {}).get("name", d.name),
                         "windows_name": info.get(s, {}).get("windows_name", d.name),
                         "printed": info.get(s, {}).get("printed", "xbox"),
                         "buttons": {b: bool(v) for b, v in d.buttons.items()},
                         "axes": {a: round(float(v), 4) for a, v in d.axes.items()}}
                        for s, d in sorted(devs.items(), key=lambda kv: int(kv[0]))],
            "voice": self.voice.info(),
            "settings": self.settings,
            "prof": {k: self.profile.get(k) for k in ("same_press", "takeover", "trigger_deadzone", "smooth_assist",
                                                      "devices", "palm", "watchdog", "home", "layers", "shifts", "voice",
                                                      "output", "deadzone")},
        })

    # -------------------------------------------------- page buttons
    def save_profile(self):
        if not self.backed_up:
            try:
                shutil.copyfile(self.profile_path, self.profile_path + ".backup")
            except Exception:
                pass
            self.backed_up = True
        tmp = self.profile_path + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(self.profile, f, indent=2)
        os.replace(tmp, self.profile_path)
        self.engine.load(self.profile)
        self._ptt_key()

    def page_action(self, name, d):
        p = self.profile
        if name == "panic":
            self.panic()
        elif name == "name":
            self.reader.set_custom(d["slot"], name=d.get("name", ""))
        elif name == "printed":
            self.reader.set_custom(d["slot"], printed=d["printed"])
        elif name == "swap-slots":
            self.reader.slots.swap(d["a"], d["b"])
            self.msg = f"Slots {d['a']} and {d['b']} swapped. Unplug and plug both back in to see it."
        elif name == "map":
            rule = d["rule"]
            layer = d.get("layer", "base")
            rules = p.setdefault("layers", {}).setdefault(layer, [])
            rules[:] = [r for r in rules if [str(r["from"][0]), r["from"][1]] != [str(rule["from"][0]), rule["from"][1]]]
            rules.append(rule)
            self.save_profile()
            self.msg = "Saved."
        elif name == "unmap":
            layer = d.get("layer", "base")
            rules = p.get("layers", {}).get(layer, [])
            rules[:] = [r for r in rules if [str(r["from"][0]), r["from"][1]] != [str(d["from"][0]), d["from"][1]]]
            self.save_profile()
        elif name == "device-settings":
            dev = p.setdefault("devices", {}).setdefault(str(d["slot"]), {})
            for k, v in d["set"].items():
                if v is None:
                    dev.pop(k, None)
                elif isinstance(v, dict) and isinstance(dev.get(k), dict):
                    dev[k].update(v)
                else:
                    dev[k] = v
            self.save_profile()
        elif name == "global-settings":
            for k, v in d["set"].items():
                if k in ("same_press", "takeover", "trigger_deadzone", "smooth_assist", "watchdog", "home", "palm"):
                    p[k] = v
            self.save_profile()
        elif name == "voice-settings":
            v = p.setdefault("voice", {})
            v.update(d["set"])
            self.save_profile()
            self.voice.cfg = v
            self.voice.mode = v.get("mode", "ptt")
            self.voice.book = voicemod.CommandBook(v, self.voice.learned)
        elif name == "voice-mute":
            self.voice.mute(bool(d.get("on")))
        elif name == "voice-train":
            self.voice.train(d["phrase"])
        elif name == "voice-try":                      # typed test from the page (no mic needed)
            self.voice.heard(d.get("text", ""))
        elif name == "settings":
            self.settings.update(d["set"])
            with open(self.settings_path, "w", encoding="utf-8") as f:
                json.dump(self.settings, f, indent=1)
        elif name == "drift-fix":
            dev = p.setdefault("devices", {}).setdefault(str(d["slot"]), {})
            st = dev.setdefault(d["side"], {})
            st.update({k: d[k] for k in ("inner", "outer") if k in d})
            st["drift_fix"] = True
            self.save_profile()
            self.msg = "Drift fix saved."
        elif name == "clear-msg":
            self.msg = ""

    def panic(self):
        self.engine.reset()
        self.engine.go_home()
        self.output.release_all()

    # -------------------------------------------------- headless
    def run_headless(self):
        print("DVIC running. Ctrl+C to stop.")
        try:
            while True:
                devs, out = self.step()
                s = f"{sorted(devs)} {self.engine.active} {out}"
                if s != self.last_print:
                    print(s)
                    self.last_print = s
                time.sleep(TICK_MS / 1000)
        except KeyboardInterrupt:
            pass
        finally:
            self.close()

    def close(self):
        self.output.close()
        if self.output.name == "xbox":
            from . import hide
            hide.unhide_all()

    # -------------------------------------------------- window (small, fits the screen, panic on top: fix 8)
    def run_window(self):
        import tkinter as tk
        self.root = tk.Tk()
        self.root.title(f"DVIC v{VERSION} — Squirrel Hunter XP · Claude AI")
        self.root.configure(bg="#1b1f16")
        self.root.minsize(420, 300)
        norm = ("Segoe UI", 11)
        top = tk.Frame(self.root, bg="#1b1f16")
        top.pack(fill="x", padx=8, pady=6)
        tk.Button(top, text="RELEASE EVERYTHING (panic)", font=("Segoe UI", 13, "bold"), bg="#8b2e2e", fg="white",
                  command=self.panic).pack(side="left")
        tk.Button(top, text="OPEN LIVE PAGE", font=("Segoe UI", 11, "bold"), bg="#4b5d23", fg="white",
                  command=open_live).pack(side="left", padx=8)
        tk.Label(self.root, text="DISABLED VETERANS INPUT CHANGER", font=("Segoe UI", 15, "bold"),
                 fg="#e8b04a", bg="#1b1f16").pack()
        self.sub_lbl = tk.Label(self.root, font=norm, fg="#c9d1b8", bg="#1b1f16")
        self.sub_lbl.pack()
        self.layer_lbl = tk.Label(self.root, font=("Segoe UI", 16, "bold"), fg="#1b1f16", bg="#6b8e23")
        self.layer_lbl.pack(fill="x", padx=8, pady=4)
        self.dev_lbl = tk.Label(self.root, font=norm, fg="#c9d1b8", bg="#1b1f16", justify="left", anchor="w")
        self.dev_lbl.pack(fill="x", padx=12)
        self.warn_lbl = tk.Label(self.root, font=("Segoe UI", 11, "bold"), fg="#ffd54a", bg="#1b1f16", justify="left",
                                 anchor="w", wraplength=520)
        self.warn_lbl.pack(fill="x", padx=12, pady=(4, 8))
        tk.Label(self.root, text="Everything else (settings, setup, voice, tests) is on the live page.",
                 font=("Segoe UI", 9), fg="#8f9a80", bg="#1b1f16").pack(pady=(0, 6))
        self.root.protocol("WM_DELETE_WINDOW", self.quit)
        self.root.after(TICK_MS, self.tick)
        self.root.mainloop()

    def quit(self):
        self.running = False
        self.close()
        self.root.destroy()

    def tick(self):
        if not self.running:
            return
        try:
            devs, out = self.step()
            try:
                self.draw(devs, out)
            except Exception as ex:          # a drawing hiccup must never stop the controller loop
                print("window draw error (loop keeps running):", repr(ex), flush=True)
        except Exception:
            import traceback
            print("LOOP ERROR (loop keeps running):", flush=True)
            traceback.print_exc()
            sys.stdout.flush()
        finally:
            if self.running:
                self.root.after(TICK_MS, self.tick)

    def draw(self, devs, out):
        now = time.monotonic()
        if now - getattr(self, "_last_draw", 0) < 0.1:
            return
        self._last_draw = now
        names = self.reader.names()
        lines = [f"Slot {s}: {names.get(s, '?')}" for s in sorted(devs, key=int)] or ["No controllers yet — plug one in"]
        self.dev_lbl.config(text="\n".join(lines))
        self.sub_lbl.config(text=f"Profile: {os.path.basename(self.profile_path)} · Output: {self.output.name.upper()} · "
                                 f"Voice: {self.voice.status}")
        act, tog = self.engine.active, self.engine.toggles_on()
        if tog:
            txt, bg = "TOGGLE ON: " + ", ".join(tog), "#e8b04a"
        elif act:
            txt, bg = "  +  ".join(act) + " ON", "#e8b04a"
        else:
            txt, bg = "NORMAL LAYER", "#6b8e23"
        self.layer_lbl.config(text=txt, bg=bg)
        self.warn_lbl.config(text="\n".join(self.engine.warnings + ([self.hide_msg] if self.hide_msg else [])))


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    path = args[0] if args else os.path.join(HERE, "profiles", "default.json")
    app = App(path, headless="--headless" in sys.argv)
    # fix 13: reuse the live page if it's already open (it keeps asking for /state); else open it once
    if "--no-browser" not in sys.argv:
        t0 = time.monotonic()
        while time.monotonic() - t0 < 2.5 and time.monotonic() - webview.last_poll > 1.0:
            time.sleep(0.1)
        if time.monotonic() - webview.last_poll > 1.0:
            open_live()
    if app.headless:
        app.run_headless()
        return
    try:
        __import__("tkinter")
    except Exception:
        print("The window part of Python (tkinter) is missing - running in text mode instead.")
        app.run_headless()
        return
    app.run_window()


if __name__ == "__main__":
    main()

