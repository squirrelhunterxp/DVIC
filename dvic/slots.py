"""
Keeps every real device on the SAME slot number (1-10) even when it is
unplugged and plugged back in, in any order - and now (v0.2) even after a
restart (fix 4: remembered in slots.json) and when a switch on the controller
makes it show up as a "new" controller (fix 3: arcade stick mode switch).
Credits: Squirrel Hunter XP · Claude AI
"""
import json
import os
import time

from .engine import MAX_DEVICES

SWAP_GRACE = 6.0      # seconds: a brand-new pad that appears this soon after one left takes its slot


class SlotManager:
    def __init__(self, max_devices=MAX_DEVICES, path=None, clock=time.monotonic):
        self.max = max_devices
        self.by_id = {}        # device id -> slot
        self.connected = {}    # slot -> device id
        self.path = path
        self.clock = clock
        self.freed = {}        # slot -> time it was freed
        if path and os.path.exists(path):
            try:
                with open(path, encoding="utf-8") as f:
                    data = json.load(f)
                self.by_id = {str(k): str(v) for k, v in data.get("by_id", {}).items()}
            except Exception as ex:
                print("slots.json could not be read (starting fresh):", ex, flush=True)

    def _save(self):
        if not self.path:
            return
        try:
            tmp = self.path + ".tmp"
            with open(tmp, "w", encoding="utf-8") as f:
                json.dump({"by_id": self.by_id, "note": "DVIC remembers which controller is on which slot"}, f, indent=1)
            os.replace(tmp, self.path)
        except Exception as ex:
            print("slots.json could not be saved:", ex, flush=True)

    def connect(self, dev_id):
        """Returns the slot (str) for this device, or None if all 10 are full."""
        if dev_id in self.by_id:
            slot = self.by_id[dev_id]
            owner = self.connected.get(slot)
            if owner is None or owner == dev_id:
                self.connected[slot] = dev_id
                self.freed.pop(slot, None)
                return slot
            # its old slot is being used by someone else now -> find a new one
        else:
            # fix 3: a "new" controller right after one left = the same controller after a mode switch
            now = self.clock()
            recent = [s for s, t in self.freed.items() if now - t <= SWAP_GRACE and s not in self.connected]
            if recent:
                slot = max(recent, key=lambda s: self.freed[s])
                self.by_id[dev_id] = slot
                self.connected[slot] = dev_id
                self.freed.pop(slot, None)
                self._save()
                return slot
        for n in range(1, self.max + 1):
            s = str(n)
            if s in self.connected:
                continue
            # prefer slots that no other known device "owns"
            if s in self.by_id.values() and self.by_id.get(dev_id) != s:
                continue
            self.by_id[dev_id] = s
            self.connected[s] = dev_id
            self._save()
            return s
        for n in range(1, self.max + 1):        # all owned: take any free one
            s = str(n)
            if s not in self.connected:
                self.by_id[dev_id] = s
                self.connected[s] = dev_id
                self._save()
                return s
        return None

    def disconnect(self, dev_id):
        slot = self.by_id.get(dev_id)
        if slot and self.connected.get(slot) == dev_id:
            del self.connected[slot]
            self.freed[slot] = self.clock()
        return slot

    def swap(self, a, b):
        """Swap two slot numbers (the SWAP SLOTS button)."""
        a, b = str(a), str(b)
        for dev, s in list(self.by_id.items()):
            if s == a:
                self.by_id[dev] = b
            elif s == b:
                self.by_id[dev] = a
        ca, cb = self.connected.pop(a, None), self.connected.pop(b, None)
        if ca:
            self.connected[b] = ca
        if cb:
            self.connected[a] = cb
        self._save()
