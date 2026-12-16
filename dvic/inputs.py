"""
Reads every real controller with pygame (SDL2): Xbox, PlayStation, Switch,
generic USB pads, ESP32 button boxes, flight sticks. Works on Windows, Linux, Mac.
Credits: Squirrel Hunter XP · Claude AI

v0.2: slots remembered in slots.json (fix 4), mode switch keeps its slot (fix 3),
your own controller names + printed letters in names.json (fix 14 / NEED #17).
"""
import os
os.environ.setdefault("PYGAME_HIDE_SUPPORT_PROMPT", "1")
os.environ.setdefault("SDL_JOYSTICK_ALLOW_BACKGROUND_EVENTS", "1")  # keep reading while the game has focus
# Two "Xbox 360 Controller" pads can get mixed up by SDL's Windows RAWINPUT driver
# (both read into one slot - found in his test 2026-12-11). Plain XInput keeps them apart.
os.environ.setdefault("SDL_JOYSTICK_RAWINPUT", "0")

import json
import time
import pygame

from .engine import DeviceState, MAX_DEVICES
from .slots import SlotManager

# SDL GameController button order -> our names
GC_BUTTONS = {
    pygame.CONTROLLER_BUTTON_A: "A", pygame.CONTROLLER_BUTTON_B: "B",
    pygame.CONTROLLER_BUTTON_X: "X", pygame.CONTROLLER_BUTTON_Y: "Y",
    pygame.CONTROLLER_BUTTON_BACK: "BACK", pygame.CONTROLLER_BUTTON_GUIDE: "GUIDE",
    pygame.CONTROLLER_BUTTON_START: "START", pygame.CONTROLLER_BUTTON_LEFTSTICK: "LS",
    pygame.CONTROLLER_BUTTON_RIGHTSTICK: "RS",
    pygame.CONTROLLER_BUTTON_LEFTSHOULDER: "LB",
    pygame.CONTROLLER_BUTTON_RIGHTSHOULDER: "RB",
    pygame.CONTROLLER_BUTTON_DPAD_UP: "DUP", pygame.CONTROLLER_BUTTON_DPAD_DOWN: "DDOWN",
    pygame.CONTROLLER_BUTTON_DPAD_LEFT: "DLEFT", pygame.CONTROLLER_BUTTON_DPAD_RIGHT: "DRIGHT",
}
GC_AXES = {
    pygame.CONTROLLER_AXIS_LEFTX: "LX", pygame.CONTROLLER_AXIS_LEFTY: "LY",
    pygame.CONTROLLER_AXIS_RIGHTX: "RX", pygame.CONTROLLER_AXIS_RIGHTY: "RY",
    pygame.CONTROLLER_AXIS_TRIGGERLEFT: "LT", pygame.CONTROLLER_AXIS_TRIGGERRIGHT: "RT",
}
# plain joysticks (button boxes, flight sticks): button 0.. -> extra names
RAW_BUTTON_NAMES = ["A", "B", "X", "Y", "LB", "RB", "BACK", "START", "GUIDE", "LS", "RS",
                    "DUP", "DDOWN", "DLEFT", "DRIGHT"]
RAW_AXIS_NAMES = ["LX", "LY", "RX", "RY", "LT", "RT"]

# names of OUR virtual pads, so we never read our own output back in (feedback loop)
OWN_NAMES = ("DVIC", "ViGEm", "Virtual X360")


class InputReader:
    def __init__(self, skip_names=(), folder=None):
        self.folder = folder
        pygame.init()
        pygame.joystick.init()
        from pygame._sdl2 import controller
        controller.init()
        self.controller = controller
        self.slots = SlotManager(MAX_DEVICES, path=os.path.join(folder, "slots.json") if folder else None)
        self.names_path = os.path.join(folder, "names.json") if folder else None
        self.custom = self._load_names()
        self.open = {}          # instance id -> (kind, handle, dev_id, slot, name)
        self.skip = tuple(OWN_NAMES) + tuple(skip_names)
        self.ignore_xbox_until = 0.0     # set when our own virtual Xbox pad is being created
        self.ignored = set()

    def _dev_id(self, joy):
        # GUID + name + count of same model, so two identical pads stay apart
        guid = joy.get_guid() if hasattr(joy, "get_guid") else joy.get_name()
        same = sum(1 for v in self.open.values() if v[2].startswith(guid))
        return f"{guid}#{same}"

    def _add(self, index):
        joy = pygame.joystick.Joystick(index)
        name = joy.get_name()
        if any(s.lower() in name.lower() for s in self.skip):
            return
        iid = joy.get_instance_id()
        if iid in self.open or iid in self.ignored:
            return
        # our own virtual Xbox pad looks exactly like a real Xbox 360 pad, so the
        # first 360 pad that shows up right after we create ours is ours: never read it
        if time.monotonic() < self.ignore_xbox_until and "360" in name:
            self.ignored.add(iid)
            self.ignore_xbox_until = 0.0
            print("Ignoring our own virtual pad:", name)
            return
        dev_id = self._dev_id(joy)
        slot = self.slots.connect(dev_id)
        if slot is None:
            print("All 10 slots full, ignoring", name)
            return
        handle, kind = joy, "raw"
        if self.controller.is_controller(index):
            try:
                handle, kind = self.controller.Controller(index), "gc"
            except Exception:
                pass
        self.open[iid] = (kind, handle, dev_id, slot, name)
        print(f"Slot {slot}: {name}   (id {iid}, {kind}, guid {dev_id})", flush=True)

    def _remove(self, iid):
        v = self.open.pop(iid, None)
        if v:
            self.slots.disconnect(v[2])
            print(f"Slot {v[3]} unplugged: {v[4]}", flush=True)

    def poll(self):
        """Returns dict slot -> DeviceState for every connected device."""
        for ev in pygame.event.get():
            if ev.type == pygame.JOYDEVICEADDED:
                self._add(ev.device_index)
            elif ev.type == pygame.JOYDEVICEREMOVED:
                self.ignored.discard(ev.instance_id)
                self._remove(ev.instance_id)
        devs = {}
        for iid, (kind, h, dev_id, slot, name) in self.open.items():
            d = DeviceState(slot, name)
            try:
                if kind == "gc":
                    for code, bn in GC_BUTTONS.items():
                        d.buttons[bn] = bool(h.get_button(code))
                    for code, an in GC_AXES.items():
                        d.axes[an] = h.get_axis(code) / 32767.0
                else:
                    for i in range(min(h.get_numbuttons(), len(RAW_BUTTON_NAMES))):
                        d.buttons[RAW_BUTTON_NAMES[i]] = bool(h.get_button(i))
                    for i in range(min(h.get_numaxes(), len(RAW_AXIS_NAMES))):
                        v = h.get_axis(i)
                        an = RAW_AXIS_NAMES[i]
                        d.axes[an] = (v + 1) / 2 if an in ("LT", "RT") else v
                    if h.get_numhats() > 0:
                        hx, hy = h.get_hat(0)
                        d.buttons["DLEFT"], d.buttons["DRIGHT"] = hx < 0, hx > 0
                        d.buttons["DDOWN"], d.buttons["DUP"] = hy < 0, hy > 0
            except Exception:
                continue        # device vanished mid-read; the remove event will follow
            devs[slot] = d
        return devs

    def names(self):
        """slot -> the name to show: YOUR name for it if you gave one (fix 14), else what Windows calls it."""
        return {v[3]: self.custom.get(v[2], {}).get("name") or v[4] for v in self.open.values()}

    def info(self):
        """slot -> {name, windows_name, id, printed} for the live page."""
        out = {}
        for v in self.open.values():
            c = self.custom.get(v[2], {})
            out[v[3]] = {"name": c.get("name") or v[4], "windows_name": v[4], "id": v[2],
                         "printed": c.get("printed") or guess_printed(v[4])}
        return out

    # ---------- your names (saved by controller id, so they survive unplug + restart)
    def _load_names(self):
        if self.names_path and os.path.exists(self.names_path):
            try:
                with open(self.names_path, encoding="utf-8") as f:
                    return json.load(f).get("controllers", {})
            except Exception as ex:
                print("names.json could not be read:", ex, flush=True)
        return {}

    def set_custom(self, slot, name=None, printed=None):
        for v in self.open.values():
            if v[3] == str(slot):
                c = self.custom.setdefault(v[2], {})
                if name is not None:
                    c["name"] = name.strip()[:40] or None
                if printed is not None:
                    c["printed"] = printed
                self._save_names()
                return True
        return False

    def _save_names(self):
        if not self.names_path:
            return
        try:
            with open(self.names_path, "w", encoding="utf-8") as f:
                json.dump({"controllers": self.custom, "note": "Your names for your controllers (DVIC)"}, f, indent=1)
        except Exception as ex:
            print("names.json could not be saved:", ex, flush=True)


def guess_printed(name):
    """Best first guess of the letters printed on a pad, from what Windows calls it."""
    n = name.lower()
    if any(k in n for k in ("8bitdo", "nintendo", "switch", "pro controller", "joy-con")):
        return "nin"
    if any(k in n for k in ("ps4", "ps5", "dualsense", "dualshock", "wireless controller", "playstation")):
        return "ps"
    return "xbox"
