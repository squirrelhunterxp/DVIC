"""
Where the ONE combined controller goes. Credits: Squirrel Hunter XP · Claude AI

  esp32    -> ESP32-S3 "DVIC Pad" over USB serial; the board IS the controller
              (no driver to install).
  xbox     -> virtual Xbox 360 pad through the ViGEmBus driver (Windows,
              needs ViGEmBus installed; python package: vgamepad)
  linux    -> virtual gamepad through uinput (Linux, python package: evdev)
  keyboard -> keystrokes instead of a controller (python package: pynput)
  screen   -> nothing sent, just shown in the window (safe test mode)
"""
import subprocess
import time

from .engine import BUTTONS, AXES
from . import protocol


class Output:
    name = "screen"

    def send(self, out):
        pass

    def release_all(self):
        pass

    def close(self):
        self.release_all()


class ScreenOutput(Output):
    name = "screen"


class Esp32Output(Output):
    name = "esp32"

    def __init__(self, port, baud=115200):
        import serial  # pyserial
        self.ser = serial.Serial(port, baud, timeout=0, write_timeout=0.05)
        self.last = None
        self.last_time = 0.0

    def send(self, out):
        pkt = protocol.encode(out)
        now = time.monotonic()
        # resend at least every 100 ms so the pad's safety timer stays happy
        if pkt != self.last or now - self.last_time > 0.1:
            try:
                self.ser.write(pkt)
            except Exception:
                pass
            self.last, self.last_time = pkt, now

    def release_all(self):
        from .engine import OutputState
        try:
            self.ser.write(protocol.encode(OutputState()))
        except Exception:
            pass

    def close(self):
        self.release_all()
        try:
            self.ser.close()
        except Exception:
            pass


class XboxOutput(Output):
    name = "xbox"

    def __init__(self):
        import vgamepad as vg
        self.vg = vg
        self.pad = vg.VX360Gamepad()
        B = vg.XUSB_BUTTON
        self.map = {
            "A": B.XUSB_GAMEPAD_A, "B": B.XUSB_GAMEPAD_B, "X": B.XUSB_GAMEPAD_X,
            "Y": B.XUSB_GAMEPAD_Y, "LB": B.XUSB_GAMEPAD_LEFT_SHOULDER,
            "RB": B.XUSB_GAMEPAD_RIGHT_SHOULDER, "BACK": B.XUSB_GAMEPAD_BACK,
            "START": B.XUSB_GAMEPAD_START, "GUIDE": B.XUSB_GAMEPAD_GUIDE,
            "LS": B.XUSB_GAMEPAD_LEFT_THUMB, "RS": B.XUSB_GAMEPAD_RIGHT_THUMB,
            "DUP": B.XUSB_GAMEPAD_DPAD_UP, "DDOWN": B.XUSB_GAMEPAD_DPAD_DOWN,
            "DLEFT": B.XUSB_GAMEPAD_DPAD_LEFT, "DRIGHT": B.XUSB_GAMEPAD_DPAD_RIGHT,
        }

    def send(self, out):
        for b, code in self.map.items():
            if out.buttons.get(b):
                self.pad.press_button(button=code)
            else:
                self.pad.release_button(button=code)
        a = out.axes
        # pygame/our engine: stick up = negative Y; Xbox: up = positive Y
        self.pad.left_joystick_float(a["LX"], -a["LY"])
        self.pad.right_joystick_float(a["RX"], -a["RY"])
        self.pad.left_trigger_float(a["LT"])
        self.pad.right_trigger_float(a["RT"])
        self.pad.update()

    def release_all(self):
        self.pad.reset()
        self.pad.update()


class LinuxOutput(Output):
    name = "linux"

    def __init__(self):
        from evdev import UInput, ecodes as e, AbsInfo
        self.e = e
        self.keys = {
            "A": e.BTN_SOUTH, "B": e.BTN_EAST, "X": e.BTN_WEST, "Y": e.BTN_NORTH,
            "LB": e.BTN_TL, "RB": e.BTN_TR, "BACK": e.BTN_SELECT,
            "START": e.BTN_START, "GUIDE": e.BTN_MODE, "LS": e.BTN_THUMBL,
            "RS": e.BTN_THUMBR,
        }
        stick = AbsInfo(0, -32767, 32767, 16, 128, 0)
        trig = AbsInfo(0, 0, 255, 0, 0, 0)
        hat = AbsInfo(0, -1, 1, 0, 0, 0)
        caps = {e.EV_KEY: list(self.keys.values()),
                e.EV_ABS: [(e.ABS_X, stick), (e.ABS_Y, stick), (e.ABS_RX, stick),
                           (e.ABS_RY, stick), (e.ABS_Z, trig), (e.ABS_RZ, trig),
                           (e.ABS_HAT0X, hat), (e.ABS_HAT0Y, hat)]}
        self.ui = UInput(caps, name="DVIC Virtual Pad", vendor=0x1209, product=0xD71C)

    def send(self, out):
        e, b, a = self.e, out.buttons, out.axes
        for name, code in self.keys.items():
            self.ui.write(e.EV_KEY, code, 1 if b.get(name) else 0)
        self.ui.write(e.EV_ABS, e.ABS_X, int(a["LX"] * 32767))
        self.ui.write(e.EV_ABS, e.ABS_Y, int(a["LY"] * 32767))
        self.ui.write(e.EV_ABS, e.ABS_RX, int(a["RX"] * 32767))
        self.ui.write(e.EV_ABS, e.ABS_RY, int(a["RY"] * 32767))
        self.ui.write(e.EV_ABS, e.ABS_Z, int(a["LT"] * 255))
        self.ui.write(e.EV_ABS, e.ABS_RZ, int(a["RT"] * 255))
        self.ui.write(e.EV_ABS, e.ABS_HAT0X, int(b["DRIGHT"]) - int(b["DLEFT"]))
        self.ui.write(e.EV_ABS, e.ABS_HAT0Y, int(b["DDOWN"]) - int(b["DUP"]))
        self.ui.syn()

    def release_all(self):
        from .engine import OutputState
        self.send(OutputState())


class KeyboardOutput(Output):
    """Each output button/axis-direction becomes a key, from the profile's key_map."""
    name = "keyboard"

    def __init__(self, key_map):
        from pynput.keyboard import Controller, Key
        self.kb = Controller()
        self.Key = Key
        self.key_map = key_map          # e.g. {"A": "space", "LX+": "d", "LX-": "a"}
        self.down = set()

    def _key(self, name):
        k = self.key_map.get(name)
        if not k:
            return None
        return getattr(self.Key, k, None) if len(k) > 1 else k

    def send(self, out):
        want = {b for b in BUTTONS if out.buttons.get(b)}
        for a in AXES:
            v = out.axes[a]
            if v > 0.5:
                want.add(a + "+")
            elif v < -0.5:
                want.add(a + "-")
        for name in want - self.down:
            k = self._key(name)
            if k is not None:
                self.kb.press(k)
        for name in self.down - want:
            k = self._key(name)
            if k is not None:
                self.kb.release(k)
        self.down = want

    def release_all(self):
        for name in list(self.down):
            k = self._key(name)
            if k is not None:
                self.kb.release(k)
        self.down = set()


def make_output(cfg):
    kind = cfg.get("output", "screen")
    if kind == "esp32":
        return Esp32Output(cfg.get("esp32_port", "COM3"))
    if kind == "xbox":
        return XboxOutput()
    if kind == "linux":
        return LinuxOutput()
    if kind == "keyboard":
        return KeyboardOutput(cfg.get("key_map", {}))
    return ScreenOutput()


# ---------------------------------------------------------------- actions
class ActionRunner:
    """Runs action buttons: keys, programs, spoken phrases."""

    def __init__(self):
        import queue
        import threading
        self.kb = None
        self.tts = None
        self.q = queue.Queue()
        # actions run on their own thread so a long spoken line never freezes the pad
        threading.Thread(target=self._worker, daemon=True).start()

    def run(self, act):
        self.q.put(act)

    def _worker(self):
        while True:
            self._run_now(self.q.get())

    def _run_now(self, act):
        t = act.get("type")
        try:
            if t == "run":
                subprocess.Popen(act["command"], shell=True)
            elif t == "say":
                self._say(act.get("text", ""))
            elif t == "key":
                self._keys(act.get("keys", ""))
        except Exception as ex:          # an action must never crash the pad
            print("action failed:", act, ex)

    voice_name = None          # set from the profile ("dvic_voice"); None = pick one that isn't the PC's default
    chime = None               # path of DVIC's own chime (fix 12: DVIC never sounds like the desktop widget)

    def _say(self, text):
        if self.tts is None:
            import pyttsx3
            self.tts = pyttsx3.init()
            try:
                voices = self.tts.getProperty("voices")
                default = self.tts.getProperty("voice")
                pick = None
                if self.voice_name:
                    pick = next((v for v in voices if self.voice_name.lower() in v.name.lower()), None)
                if pick is None:
                    pick = next((v for v in voices if v.id != default and "en" in (str(v.languages) + v.id).lower()), None)
                if pick is not None:
                    self.tts.setProperty("voice", pick.id)
                self.tts.setProperty("rate", 175)
            except Exception as ex:
                print("voice pick failed (using the default voice):", ex, flush=True)
        if self.chime:
            try:
                import winsound
                winsound.PlaySound(self.chime, winsound.SND_FILENAME | winsound.SND_NODEFAULT)
            except Exception:
                pass
        self.tts.say(text)
        self.tts.runAndWait()

    def _keys(self, combo):
        from pynput.keyboard import Controller, Key
        if self.kb is None:
            self.kb = Controller()
        parts = [p.strip() for p in combo.split("+") if p.strip()]
        keys = [getattr(Key, p, None) if len(p) > 1 else p for p in parts]
        keys = [k for k in keys if k is not None]
        for k in keys:
            self.kb.press(k)
        for k in reversed(keys):
            self.kb.release(k)
