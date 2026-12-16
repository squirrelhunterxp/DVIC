// DVIC Pad v0.1 - Disabled Veterans Input Changer
// Credit: Squirrel Hunter XP
//
// Turns any ESP32-S3 board with native USB into the ONE controller the game
// sees. The PC program sends the combined controls over the same USB cable.
// No driver to install on the PC.
//
// Arduino IDE  Tools:
//   Board .............. ESP32S3 Dev Module (or your S3 board)
//   USB Mode ........... USB-OTG (TinyUSB)        <-- important
//   USB CDC On Boot .... Enabled
// To re-upload later: hold BOOT, tap RESET (or plug in while holding BOOT).

#include "USB.h"
#include "USBHIDGamepad.h"

USBHIDGamepad Gamepad;

const uint8_t START = 0xA5;
const int PACKET_LEN = 13;
const uint32_t FAILSAFE_MS = 500;   // PC program quiet this long -> let go of everything

uint8_t buf[PACKET_LEN];
int have = 0;
uint32_t lastGood = 0;
bool released = true;

void releaseAll() {
  Gamepad.send(0, 0, 0, 0, -127, -127, HAT_CENTER, 0);
  released = true;
}

bool checksumOk(const uint8_t *p) {
  uint8_t x = 0;
  for (int i = 1; i <= 11; i++) x ^= p[i];
  return x == p[12];
}

void applyPacket(const uint8_t *p) {
  int8_t lx = (int8_t)p[1], ly = (int8_t)p[2], rx = (int8_t)p[3], ry = (int8_t)p[4];
  int8_t lt = (int8_t)p[5], rt = (int8_t)p[6];
  uint8_t hat = p[7];
  if (hat > 8) hat = HAT_CENTER;
  uint32_t buttons = (uint32_t)p[8] | ((uint32_t)p[9] << 8) |
                     ((uint32_t)p[10] << 16) | ((uint32_t)p[11] << 24);
  // x, y, z, rz, rx, ry, hat, buttons  (Windows reads Z/Rz as the right stick)
  Gamepad.send(lx, ly, rx, ry, lt, rt, hat, buttons);
  released = false;
}

void setup() {
  Serial.begin(115200);
  Gamepad.begin();
  USB.productName("DVIC Pad");
  USB.manufacturerName("Squirrel Hunter XP");
  USB.begin();
  lastGood = millis();
}

void loop() {
  while (Serial.available()) {
    uint8_t c = (uint8_t)Serial.read();
    if (have == 0 && c != START) continue;          // wait for a start byte
    buf[have++] = c;
    if (have == PACKET_LEN) {
      if (checksumOk(buf)) {
        applyPacket(buf);
        lastGood = millis();
        have = 0;
      } else {
        // bad packet: slide forward to the next start byte inside it
        int next = -1;
        for (int i = 1; i < PACKET_LEN; i++) if (buf[i] == START) { next = i; break; }
        if (next < 0) { have = 0; }
        else {
          memmove(buf, buf + next, PACKET_LEN - next);
          have = PACKET_LEN - next;
        }
      }
    }
  }
  if (!released && millis() - lastGood > FAILSAFE_MS) releaseAll();
}
