"""
Tiny serial packet sent from the PC program to the ESP32-S3 "DVIC Pad".
Must match esp32/DVIC_Pad/DVIC_Pad.ino exactly.

  byte 0     0xA5 (start)
  bytes 1-6  LX, LY, RX, RY, LT, RT  as signed 8-bit (-127..127)
  byte 7     hat (0 = centered, 1..8 = up, up-right, right, ... up-left)
  bytes 8-11 buttons, 32 bits, little-endian
  byte 12    XOR of bytes 1..11
"""
import struct


START = 0xA5
PACKET_LEN = 13
# button bit numbers on the pad (D-pad goes to the hat, not buttons)
PAD_BUTTONS = ["A", "B", "X", "Y", "LB", "RB", "BACK", "START", "GUIDE", "LS", "RS"]


def to_i8(v):
    return max(-127, min(127, int(round(v * 127))))


def hat_from(b):
    u, d, l, r = b["DUP"], b["DDOWN"], b["DLEFT"], b["DRIGHT"]
    if u and d:
        u = d = False
    if l and r:
        l = r = False
    table = {(1, 0, 0, 0): 1, (1, 0, 0, 1): 2, (0, 0, 0, 1): 3, (0, 1, 0, 1): 4,
             (0, 1, 0, 0): 5, (0, 1, 1, 0): 6, (0, 0, 1, 0): 7, (1, 0, 1, 0): 8}
    return table.get((int(u), int(d), int(l), int(r)), 0)


def encode(out):
    a = out.axes
    # triggers 0..1 go out as -127..127 so the full range is used
    vals = [to_i8(a["LX"]), to_i8(a["LY"]), to_i8(a["RX"]), to_i8(a["RY"]),
            to_i8(a["LT"] * 2 - 1), to_i8(a["RT"] * 2 - 1)]
    bits = 0
    for i, name in enumerate(PAD_BUTTONS):
        if out.buttons.get(name):
            bits |= 1 << i
    body = struct.pack("<6bBI", *vals, hat_from(out.buttons), bits)
    x = 0
    for c in body:
        x ^= c
    return bytes([START]) + body + bytes([x])


def decode(pkt):
    """Mirror of what the ESP32 does - used by the simulations."""
    if len(pkt) != PACKET_LEN or pkt[0] != START:
        return None
    body = pkt[1:12]
    x = 0
    for c in body:
        x ^= c
    if x != pkt[12]:
        return None
    lx, ly, rx, ry, lt, rt, hat, bits = struct.unpack("<6bBI", body)
    return {"LX": lx, "LY": ly, "RX": rx, "RY": ry, "LT": lt, "RT": rt,
            "hat": hat, "buttons": bits}
