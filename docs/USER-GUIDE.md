# Disabled Veterans Input Changer — User Guide (DRAFT)
Credit: Squirrel Hunter XP · Claude AI. Status: draft, written for v0.1 and still being updated. In v1.0 most of these settings can also be changed on the live page (http://localhost:8765), so you don't need to edit the file by hand.
For veterans, and for anyone who wants to play their way.

## 1. What it is
Plug in up to 10 devices (controllers, foot pedals, button boxes, ESP32 buttons). The program blends them into ONE controller, set up your way. The game only sees that one.

## 2. What you need
- A Windows PC (Linux works too; Mac later)
- Python 3.10 or newer, installed with "Add python.exe to PATH" ticked
- Your controllers
- Optional: an ESP32-S3 board to be the "DVIC Pad" (the controller the game sees, no driver needed)

## 3. First start
1. Unzip the folder anywhere you like.
2. Double-click **Run DVIC.bat**. The first time, it downloads what it needs (needs internet, about a minute).
3. The window opens in **SCREEN mode**: safe, nothing goes to games.
4. Plug in your controllers one at a time. The order sets the slot numbers (Slot 1, Slot 2...). A controller keeps its number when you unplug it and plug it back in, and after a restart.

## 4. The window and the live page
- **Slot list**: which device is which number.
- **Banner**: NORMAL LAYER, or which SHIFT is on.
- **WHAT THE GAME SEES**: lit buttons and stick bars = what the game is getting right now.
- **RELEASE EVERYTHING (panic)**: lets go of every button and stick instantly.

## 5. Changing your layout (profiles\default.json)
The SETUP tab on the live page does this by clicking. By hand, open the file in Notepad:
- Swap a button: `{"from": ["1", "X"], "to": "A"}` = controller 1's X acts as A.
- Block a button: `"to": "none"`.
- Stick to stick: `{"from": ["1", "LX"], "to": "RX"}`; add `"invert": true` to flip it.
- Button to stick: `{"from": ["1", "DLEFT"], "to": "LX", "value": -1.0}`.
- Trigger or stick to button: `{"from": ["1", "LT"], "to": "A"}`.
- Toggle (tap on, tap off): add `"mode": "toggle"`.
- Turbo (auto-repeat while held): add `"mode": "turbo", "hz": 8`.
- Action button: `{"from": ["2", "BACK"], "action": {"type": "say", "text": "ready"}}`. Types: `say`, `run` (opens a program), `key` (for example `"keys": "ctrl+s"`).
Button names: A B X Y LB RB BACK START GUIDE LS RS DUP DDOWN DLEFT DRIGHT. Stick/trigger names: LX LY RX RY LT RT.

## 6. Shift buttons
In `"shifts"`: `{"name": "SHIFT 1", "keys": [["2", "LB"]], "mode": "hold"}`
- **hold** = on while held. **lock** = tap on, tap off.
- Two-button shift: `"keys": [["3", "LB"], ["3", "RB"]]`.
- Put the shifted buttons in `"layers"` under the shift's name.
- A button you're already holding keeps doing what it did when you pressed it, even if a shift turns on or off.
- **HOME** turns every lock shift and every toggle off (v1.0 default: hold select + start for 1 second).

## 7. Two people, one character (`"same_press"`)
- `last_wins`: whoever moved the stick last is in control (default). A real move is needed; wobble never steals control.
- `assist`: both count, added together.
- `override:2`: slot 2 (the helper) wins whenever they touch it, and hands control straight back when they let go.
- `smooth`: Smooth Assist. The helper eases in, and the player always keeps control.
Buttons: if either person presses it, it's pressed.

## 8. Output modes (`"output"`)
- `screen`: test only.
- `esp32`: the DVIC Pad board is the controller. Set `"esp32_port"` (for example "COM9"). If the program stops, the pad lets go of everything within half a second.
- `xbox`: fake Xbox pad through the ViGEmBus driver (has to be installed). HidHide can hide the real pads from games.
- `keyboard`: sends keys from `"key_map"`.

## 9. Setting up the ESP32 DVIC Pad
1. Open esp32\DVIC_Pad\DVIC_Pad.ino in the Arduino IDE.
2. Tools: your ESP32-S3 board, **USB Mode = USB-OTG (TinyUSB)**, USB CDC On Boot = Enabled.
3. Upload. "DVIC Pad" shows up in Windows game controllers.
4. To upload again later: hold BOOT while plugging in.

## 10. Troubleshooting
- "python is not recognized": reinstall Python and tick "Add python.exe to PATH".
- The game sees two controllers / double inputs: the real pads are still visible to the game. Use Xbox mode with HidHide, or in Steam turn off Steam Input for the real pads in that game.
- The game ignores the ESP32 pad: it accepts Xbox controllers only. Add the game to Steam and let Steam Input convert it, or use `xbox` mode.
- A button seems stuck: press HOME, or click PANIC / RELEASE EVERYTHING.
- Output mode won't start: the window falls back to SCREEN mode and says why in the black console window and DVIC-log.txt.

## 11. Controller Check-up: "Chase the Squirrel" (for players, helpers, and doctors / therapists)
Not medical advice and not a medical test. It's a game that measures how a person uses a controller, so their controls can be set up to fit them. XP, not MD.

### What the player does
Chestnut (grey squirrel, the player's stick) chases Hazelnut (red squirrel) around a ring, holds still on spots, runs straight lines, and reacts when Hazelnut pops up. Left stick, right stick, and both at once; slow, medium and fast; both directions. A practice round comes first and doesn't count.

### THE HIDDEN PART — the stick that isn't being used (read this if you're a doctor or therapist)
This is on purpose, and it's one of the most important parts of the test.
- **At the very start, the player is told ONE time:** "Keep both thumbs on both sticks the whole test. Keep the other stick still."
- **After that, it never says it again, and it never says the other stick is being watched.**
- **During every one-stick round, the test quietly records the stick that is NOT being used, start to finish:** does it stay still, drift, twitch, or move along with the working thumb?
- **Why:** many people move both thumbs together without knowing it. It's natural to them, and with some conditions it's stronger. If we told them over and over, they'd concentrate on it and hide what really happens in play. Telling them once and then watching shows what the other thumb does on its own.
- **"But this person can use one finger / one hand"**: that's fine, and it's part of the test. If they can't or don't keep a thumb on the other stick, that itself is a result. The setup is then built around how they really play (one-hand layouts, moving jobs to other buttons, pedals, switches).
- **Thumb check (between rounds):** the player is told "Flick both sticks out to the edge." A stick only flies past the edge fast if a thumb pushed it, so this proves both thumbs are on. If one stick doesn't move, the game says "Put your thumb back on the right stick" (or left) and waits. It never says why it's checking. Failing the check a lot is a result too.

### What it measures
- Time on target, how far the stick is pushed compared to the ring (drifting out vs cutting in), and timing (ahead of or behind).
- Which direction around each stick is easier ("good way" vs "hard way") for each thumb.
- Steadiness while holding in 8 directions, half and full push; straight-line accuracy and reach in 8 directions.
- Reaction time (includes the move itself).
- The resting stick: where it sits, how far and how often it moves, and whether it moves when the working thumb works hard (mirror movement).
- Fatigue: early rounds vs late rounds.

### What it is NOT
- Not a diagnosis, not a validated medical test. Results can come from the controller itself (worn sticks rest a few percent off center, so the report checks the gear first).

### What you get at the end
- A full report with charts, in plain words.
- A **check-up log + AI prompt** to save or copy. The player can paste it into their own AI, which acts as "Doc XP" (a pretend doctor, XP not MD) and explains the results and recommends controller settings. Marked clearly: not medical advice, just a recommendation.
- Doctors and therapists can use the same log as a conversation starter about how the person actually plays.

## 12. Double-Tap Test (buttons)
Hazelnut drops an acorn: tap once, then tap twice, on every face button, bumper, trigger and the d-pad. Part 2: tap with a beat, hold until "LET GO!", and mash. Practice round first, one clear instruction per round by voice and on screen. The results show double presses, missed taps, hold length and rhythm, and recommend the problem-fixer settings.

## 13. Coming later
Practice yard, chord buttons, one-hand finger keyboards, body sensors (arm or shoulder as a collective), desktop mode, true Xbox identity on the ESP32, flight-sim joystick output, VR, Linux and Mac versions.

---
Credits: Squirrel Hunter XP (youtube.com/@SquirrelHunterXP) · Claude AI
