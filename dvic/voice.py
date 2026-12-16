"""
DVIC voice commands - offline (feature #4, picks A-G kept 11 Dec 1652)
Credits: Squirrel Hunter XP · Claude AI

  A. LISTENING   push-to-talk (default: hold a button you pick) or wake word "squirrel", mic mute
  B. ENGINE      Vosk small English model, runs on this PC, no internet, nothing saved or sent.
                 Listens ONLY for your command list (small word list = fast + accurate).
  C. COMMANDS    each phrase does a DVIC job: press / hold / toggle a button, move a stick,
                 lock a shift, an action (say, run, keys). Built in: panic, home, mic off.
  D. YOUR VOICE  "say each command 3 times": DVIC learns how the engine hears YOUR voice
                 and adds those as extra ways to say it.
  E. CONFIRM     chime + the word on the live page; "huh?" tone when unsure (nothing happens);
                 spoken echo is off by default so it never talks over the game.
  F. SAFETY      commands marked "confirm" (quit, menu, reset) need the word "confirm" after.
  G. TEST        voice check in the controller test view (hit / miss / time).

If Vosk or the model isn't installed, everything else in DVIC still works; the page says
"Voice: not installed - run Install Voice.bat".
"""
import json
import math
import os
import queue
import struct
import threading
import time
import wave

RATE = 16000
BUILTINS = [
    {"say": "panic", "do": "panic"},
    {"say": "home", "do": "home"},
    {"say": "mic off", "do": "mic_off"},
]


# ---------------------------------------------------------------- sounds (DVIC's own chimes, fix 12)
def make_sounds(folder):
    """Writes DVIC's own short chimes once, so DVIC never sounds like the desktop widget."""
    os.makedirs(folder, exist_ok=True)
    spec = {"dvic-chime.wav": [(988, 0.07), (1319, 0.12)],      # B5 -> E6, bright 2-note
            "dvic-huh.wav": [(330, 0.12), (262, 0.18)],         # low falling = "huh?"
            "dvic-listen.wav": [(660, 0.05)],                   # short tick when push-to-talk opens
            "dvic-alert.wav": [(880, 0.1), (0, 0.05), (880, 0.1)]}
    for name, notes in spec.items():
        p = os.path.join(folder, name)
        if os.path.exists(p):
            continue
        frames = bytearray()
        for f, d in notes:
            n = int(RATE * d)
            for i in range(n):
                env = min(1.0, i / 200) * min(1.0, (n - i) / 400)
                v = 0.0 if f == 0 else math.sin(2 * math.pi * f * i / RATE) * 0.35 * env
                frames += struct.pack("<h", int(v * 32767))
        with wave.open(p, "wb") as w:
            w.setnchannels(1)
            w.setsampwidth(2)
            w.setframerate(RATE)
            w.writeframes(bytes(frames))
    return folder


def play(folder, name):
    p = os.path.join(folder, name)
    try:
        import winsound
        winsound.PlaySound(p, winsound.SND_FILENAME | winsound.SND_ASYNC | winsound.SND_NODEFAULT)
    except Exception:
        pass            # not Windows / no sound: the word still shows on the page


# ---------------------------------------------------------------- matching (pure, tested in the sims)
def normalize(t):
    return " ".join("".join(c if c.isalnum() or c == " " else " " for c in t.lower()).split())


class CommandBook:
    """The command list + learned ways of saying each one (alias lists from training)."""

    def __init__(self, cfg, learned=None):
        self.cfg = cfg or {}
        self.wake = normalize(self.cfg.get("wake", "squirrel"))
        self.cmds = []
        seen = set()
        for c in list(self.cfg.get("commands", [])) + BUILTINS:
            k = normalize(c["say"])
            if k and k not in seen:
                seen.add(k)
                self.cmds.append(dict(c, say=k))
        self.learned = learned or {}       # phrase -> [how the engine heard it]

    def phrases(self):
        out = set()
        for c in self.cmds:
            out.add(c["say"])
            out.update(normalize(a) for a in self.learned.get(c["say"], []))
        out.update(["confirm", "cancel", self.wake])
        return sorted(p for p in out if p)

    def match(self, text):
        """text -> command or None. Exact phrase, a learned alias, or the phrase inside the text."""
        t = normalize(text)
        if not t:
            return None
        if self.wake and t.startswith(self.wake + " "):
            t = t[len(self.wake) + 1:]
        for c in self.cmds:
            if t == c["say"] or t in [normalize(a) for a in self.learned.get(c["say"], [])]:
                return c
        best = None
        for c in self.cmds:                 # longest phrase found inside what was heard
            for p in [c["say"]] + [normalize(a) for a in self.learned.get(c["say"], [])]:
                if p and (" " + p + " ") in (" " + t + " "):
                    if best is None or len(p) > len(best[1]):
                        best = (c, p)
        return best[0] if best else None


# ---------------------------------------------------------------- the listener
class Voice:
    """
    Runs on its own thread. Talks to the app through two queues:
      self.commands : commands to run  (dict from the profile)
      self.events   : lines for the live page {"t": time, "heard": text, "result": ...}
    The app tells it the push-to-talk state with set_ptt(bool) every frame.
    """

    def __init__(self, cfg, folder):
        self.cfg = cfg or {}
        self.folder = folder
        self.enabled = bool(self.cfg.get("enabled", True))
        self.mode = self.cfg.get("mode", "ptt")               # ptt | wake | always
        self.min_conf = float(self.cfg.get("min_confidence", 0.6))
        self.learn_path = os.path.join(folder, "voice-learned.json")
        self.learned = self._load_learned()
        self.book = CommandBook(self.cfg, self.learned)
        self.sounds = make_sounds(os.path.join(folder, "sounds"))
        self.commands = queue.Queue()
        self.events = []
        self.status = "starting"
        self.muted = False
        self.ptt = False
        self.awake_until = 0.0
        self.pending_confirm = None        # (command, until)
        self.training = None               # {"phrase", "heard": [], "left": 3}
        self.model = None
        self._lock = threading.Lock()
        self._stop = False
        if self.enabled:
            threading.Thread(target=self._run, daemon=True).start()
        else:
            self.status = "off in this profile"

    # ---------- page / app hooks
    def set_ptt(self, down):
        if down and not self.ptt and not self.muted and self.status == "ready":
            play(self.sounds, "dvic-listen.wav")
        self.ptt = bool(down)

    def mute(self, on=True):
        self.muted = bool(on)
        self._event("", "MIC OFF" if on else "MIC ON")

    def train(self, phrase):
        """Say each command 3 times (D). The next 3 things heard are stored as ways to say it."""
        p = normalize(phrase)
        if not p:
            return False
        self.training = {"phrase": p, "heard": [], "left": 3}
        self._event("", f"TRAINING: say \"{p}\" 3 times")
        return True

    def info(self):
        with self._lock:
            ev = list(self.events[-12:])
        return {"status": self.status, "mode": self.mode, "muted": self.muted, "listening": self._listening(),
                "commands": [c["say"] for c in self.book.cmds], "learned": self.learned,
                "training": self.training, "events": ev,
                "confirm": self.pending_confirm[0]["say"] if self.pending_confirm else None}

    # ---------- internals
    def _event(self, heard, result):
        with self._lock:
            self.events.append({"t": time.strftime("%H:%M:%S"), "heard": heard, "result": result})
            self.events = self.events[-50:]

    def _load_learned(self):
        try:
            with open(self.learn_path, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            return {}

    def _save_learned(self):
        try:
            with open(self.learn_path, "w", encoding="utf-8") as f:
                json.dump(self.learned, f, indent=1)
        except Exception as ex:
            print("voice-learned.json could not be saved:", ex, flush=True)

    def _listening(self):
        if self.muted or self.status != "ready":
            return False
        if self.training:
            return True
        if self.mode == "always":
            return True
        if self.mode == "ptt":
            return self.ptt
        return True            # wake mode listens for the wake word all the time

    def _find_model(self):
        for p in (os.path.join(self.folder, "voice-model"), os.path.join(self.folder, "voice-model", "vosk-model-small-en-us-0.15")):
            if os.path.isdir(os.path.join(p, "am")) or os.path.exists(os.path.join(p, "conf", "model.conf")):
                return p
        base = os.path.join(self.folder, "voice-model")
        if os.path.isdir(base):
            for d in os.listdir(base):
                p = os.path.join(base, d)
                if os.path.isdir(os.path.join(p, "am")):
                    return p
        return None

    def _recognizer(self, free=False):
        from vosk import KaldiRecognizer
        if free:
            r = KaldiRecognizer(self.model, RATE)
        else:
            r = KaldiRecognizer(self.model, RATE, json.dumps(self.book.phrases() + ["[unk]"]))
        r.SetWords(True)
        return r

    def _run(self):
        try:
            import vosk
            import sounddevice as sd
            vosk.SetLogLevel(-1)
        except Exception:
            self.status = "not installed - run Install Voice.bat"
            return
        mp = self._find_model()
        if not mp:
            self.status = "voice model missing - run Install Voice.bat"
            return
        try:
            self.model = vosk.Model(mp)
        except Exception as ex:
            self.status = f"voice model could not load: {ex}"
            return
        audio = queue.Queue()

        def cb(indata, frames, t, st):
            audio.put(bytes(indata))
        dev = self.cfg.get("mic")          # None = Windows default mic; or a name like "Oculus"
        if dev:
            try:
                for i, d in enumerate(sd.query_devices()):
                    if dev.lower() in d["name"].lower() and d["max_input_channels"] > 0:
                        dev = i
                        break
            except Exception:
                dev = None
        try:
            stream = sd.RawInputStream(samplerate=RATE, blocksize=4000, dtype="int16", channels=1,
                                       callback=cb, device=dev if isinstance(dev, int) else None)
            stream.start()
        except Exception as ex:
            self.status = f"mic could not open: {ex}"
            return
        self.status = "ready"
        rec, free = self._recognizer(), None
        was_listening = False
        while not self._stop:
            try:
                data = audio.get(timeout=0.5)
            except queue.Empty:
                continue
            listening = self._listening()
            if not listening:
                if was_listening:                  # push-to-talk let go: finish what was said
                    self._handle(json.loads(rec.FinalResult()))
                    rec = self._recognizer()
                was_listening = False
                continue
            was_listening = True
            if self.training:
                free = free or self._recognizer(free=True)
                if free.AcceptWaveform(data):
                    txt = normalize(json.loads(free.Result()).get("text", ""))
                    if txt:
                        tr = self.training
                        tr["heard"].append(txt)
                        tr["left"] -= 1
                        self._event(txt, f"training {3 - tr['left']} of 3")
                        play(self.sounds, "dvic-chime.wav")
                        if tr["left"] <= 0:
                            extra = [h for h in tr["heard"] if h != tr["phrase"]]
                            if extra:
                                lst = self.learned.setdefault(tr["phrase"], [])
                                lst += [h for h in extra if h not in lst]
                                self._save_learned()
                            self.book = CommandBook(self.cfg, self.learned)
                            self._event("", f"LEARNED \"{tr['phrase']}\" ({len(extra)} new way(s) to say it)")
                            self.training = None
                            free = None
                            rec = self._recognizer()
                continue
            if rec.AcceptWaveform(data):
                self._handle(json.loads(rec.Result()))

    def _handle(self, res):
        words = res.get("result", [])
        text = normalize(res.get("text", ""))
        if not text or text == "[unk]":
            return
        conf = sum(w.get("conf", 1.0) for w in words) / len(words) if words else 1.0
        self.heard(text, conf)

    def heard(self, text, conf=1.0, now=None):
        """One finished phrase. Public so the sims can drive it without a mic."""
        now = time.monotonic() if now is None else now
        text = normalize(text)
        book = self.book
        if self.mode == "wake" and not text.startswith(book.wake) and now > self.awake_until:
            return None
        if text == book.wake:
            self.awake_until = now + 4.0
            play(self.sounds, "dvic-listen.wav")
            self._event(text, "listening...")
            return None
        if self.pending_confirm:
            cmd, until = self.pending_confirm
            if now <= until and text in ("confirm", book.wake + " confirm"):
                self.pending_confirm = None
                return self._fire(cmd, text)
            self.pending_confirm = None
            if text in ("cancel", "confirm"):
                self._event(text, "cancelled")
                return None
        cmd = book.match(text)
        if cmd is None or conf < self.min_conf:
            play(self.sounds, "dvic-huh.wav")
            self._event(text, f"huh? (not sure{'' if cmd is None else f', {int(conf * 100)}%'}) - nothing done")
            return None
        if cmd.get("confirm"):
            self.pending_confirm = (cmd, now + 4.0)
            play(self.sounds, "dvic-alert.wav")
            self._event(text, f"say CONFIRM to {cmd['say']}")
            return None
        return self._fire(cmd, text)

    def _fire(self, cmd, text):
        if cmd.get("do") == "mic_off":
            self.mute(True)
        play(self.sounds, "dvic-chime.wav")
        self._event(text, cmd["say"].upper())
        self.commands.put(cmd)
        return cmd


def run_command(cmd, engine, actions, panic):
    """What a voice command does in DVIC (C). Shared by the app and the sims."""
    do = cmd.get("do")
    if do == "panic":
        panic()
    elif do == "home":
        engine.go_home()
    elif do == "mic_off":
        pass
    elif isinstance(do, dict):
        if "press" in do:
            engine.inject(do["press"], float(do.get("secs", 0.15)))
        if "hold" in do:
            engine.inject(do["hold"], float(do.get("secs", 2.0)))
        if "toggle" in do:
            engine.voice_toggle(do["toggle"])
        if "stick" in do:
            engine.inject_axis(do["stick"], float(do.get("value", 1.0)), float(do.get("secs", 0.5)))
        if "shift" in do:
            engine.lock_shift(do["shift"], do.get("on"))
        if "action" in do:
            actions.run(do["action"])
    if cmd.get("echo"):
        actions.run({"type": "say", "text": cmd["say"]})
