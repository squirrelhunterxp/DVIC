# Disabled Veterans Input Changer (DVIC) · v1.0

**Play your way.** DVIC blends up to 10 input devices (controllers, arcade sticks, adaptive controllers, foot pedals, ESP32 buttons) into **one controller**, set up for the way *you* play. The game only sees that one.

Made for disabled veterans, and for anyone who needs their controls to fit them.

**It's not just for disabled players. Anyone can use it.** Want two people to share one character, put a foot pedal next to your controller, or use an arcade stick and a gamepad together? DVIC makes the game think it's just **one controller**, so any game that only takes one player's input works.

> Not medical advice. It's XP, not MD. The check-up tests are games that measure how someone uses a controller so it can be set up to fit them. They are not a medical test.

Credits: **Squirrel Hunter XP** ([YouTube @SquirrelHunterXP](https://www.youtube.com/@SquirrelHunterXP)) · **Claude AI**

---

![DVIC live page](docs/images/live-page.png)
*The live page: what the game sees, each controller, the drift fix at work, and the red PANIC button on top.*

## What it does

| Part | What you get |
|---|---|
| **Merge** | Up to 10 devices become one controller. Each keeps its slot number, even after a restart or an arcade-stick mode switch. |
| **Remap** | Click-to-map setup: swap buttons, block buttons, button → stick, stick → button, toggles, turbo, shift layers, HOME reset. |
| **Problem fixers** (per controller) | Double-press fix, flicker fix, missed-tap fix, slow keys, palm rejection, stuck-button watchdog, hold-to-confirm for quit/menu, tap / double tap / hold on one button. |
| **Sticks** | Dead zones, curves (picked eye-exam style), anti-wobble smoothing, mirror-movement filter, drift fix + drift wizard, trigger dead zone. |
| **Two people, one character** | "Last mover" (a real move takes over, wobble never steals) and **Smooth Assist** (a helper eases in, the player always keeps control). |
| **Voice commands** (optional, offline) | Hold a button and say "reload". Own chime, "confirm" for risky commands, train it to your voice. Nothing you say is saved or sent. |
| **Live page** | Everything in the browser at `http://localhost:8765`: LIVE · CONTROLLER TEST VIEW · SETUP · SETTINGS · VOICE · CHECK-UP TESTS · ABOUT, with a red **PANIC** button always on top. |
| **Check-up tests** | **Chase the Squirrel** (sticks) and **Double-Tap Test** (buttons), with charts, a log, and an AI prompt for recommended settings. |

## Quick start (Windows)

1. Install **Python 3.10 or newer** from python.org and tick **"Add python.exe to PATH"**.
2. Download this repository (green **Code** button → **Download ZIP**) and unzip it anywhere.
3. Double-click **`Run DVIC.bat`**. The first start downloads the parts it needs (needs internet, about a minute).
4. The small DVIC window opens, and the live page opens in your browser.
5. DVIC starts in **SCREEN mode**: safe, nothing is sent to games until you choose an output.

**Voice (optional):** double-click **`Install Voice.bat`** once. It installs the offline Vosk engine and downloads the small English voice model (about 40 MB). Then start DVIC again.

## Output modes

| Mode | What the game sees | Needs |
|---|---|---|
| `screen` | Nothing (test only) | – |
| `xbox` | A virtual Xbox controller | ViGEmBus driver. HidHide optional, to hide your real pads from games |
| `esp32` | The **DVIC Pad**, a real USB controller made from an ESP32-S3 board | `esp32/DVIC_Pad/DVIC_Pad.ino` uploaded with the Arduino IDE (USB Mode = USB-OTG (TinyUSB)) |
| `keyboard` | Keyboard keys | – |

Set it in `profiles/default.json` (`"output": "screen"`), or on the live page.

## Manuals

- **[User Guide](docs/USER-GUIDE.md)**: the full manual (draft, updated as testing goes).
- **[Quick Guide](docs/QUICK-GUIDE.md)**: one page to print and keep by the PC.

## Results (coming)

Squirrel Hunter XP is running the full official check-ups himself. His results go in the `results/` folder, with charts, including how the numbers change when he plays different ways (one stick vs both, regular controller vs two-handed setup, with and without the DVIC fixers).

## Screenshots

| | |
|---|---|
| ![Controller test view](docs/images/controller-test-view.png) | ![Settings and problem fixers](docs/images/settings-fixers.png) |
| **Controller test view**: every controller with its own printed button names | **Settings + fixers**: double-press, flicker and missed-tap fixes, curves, dead zones, mirror filter, drift fix |
| ![Chase the Squirrel](docs/images/chase-the-squirrel.png) | ![Double-Tap Test](docs/images/double-tap-test.png) |
| **Chase the Squirrel**: keep your pink dot on Hazelnut's yellow dot, dot on dot | **Double-Tap Test**: tap when Hazelnut's acorn drops on the button |

**Sample results** (from a robot test run, not a real person) — what you get at the end of each test, with recommended settings:

| | |
|---|---|
| ![Sample Chase the Squirrel results](docs/images/sample-chase-results.png) | ![Sample Double-Tap results](docs/images/sample-double-tap-results.png) |

## Check-up tests without installing anything

The two tests also run on their own in **Chrome**: open `dvic/web/chase.html` or `dvic/web/doubletap.html` straight from the folder, plug in a controller and press any button. Charts, a CSV and a log are saved at the end.

(They have to be opened as local files or through DVIC. Pages inside sandboxed sites can't read controllers.)

## Folders

```
dvic/            the program (Python)
dvic/web/        live page + the two check-up tests (HTML)
esp32/DVIC_Pad/  firmware for the ESP32-S3 "DVIC Pad"
profiles/        settings (default.json = the creator's everyday setup, as an example)
sim/             automated tests: sim_claude.py, sim_his_way.py, sim_v02.py
docs/            USER-GUIDE.md (full manual) · QUICK-GUIDE.md (one page to print)
results/         the creator's own test results (coming)
```

Made while you use it (not part of the repo): `slots.json`, `names.json`, `settings.json`, `history/`, `Test results/`, `DVIC-log.txt`, `voice-model/`.

## Tests

```
cd sim
python sim_claude.py     # 13 checks
python sim_his_way.py    # 46 checks: the creator's real button mashing, doubles, odd orders
python sim_v02.py        # 54 checks: every fixer, voice, 150 chaos runs with PANIC
```

All 113 pass on v1.0.

## Status

**v1.0 is the first public release (a working beta, built and tested as v0.2).** Tested on real hardware on Windows 11 with an 8BitDo Pro 2, plus an Xbox Adaptive Controller and an arcade stick in earlier builds. Updates will count up from here.
Not tested on hardware yet: Xbox mode with HidHide, and the voice commands with a real microphone in a game.

Coming later: practice yard, chord buttons, body sensors, one-hand finger keyboards, desktop mode, VR, Linux and Mac versions.

## For the VA, recreation therapists and veteran groups

DVIC was made by a retired Army veteran for disabled veterans. The goal is to get it into the hands of the people who set up gaming for veterans:

- **VA recreation therapists, occupational therapists and assistive-technology teams** already use adaptive controllers (like the Xbox Adaptive Controller) in rehab. DVIC lets one veteran use several of those devices at once, fixes problem buttons and sticks, and lets a therapist or helper share control.
- **The Chase the Squirrel and Double-Tap check-up tests** give a therapist a plain-words picture of how a veteran actually uses a controller, with charts and a log, to start the conversation about the right setup. (Not a medical test. XP, not MD.)
- **Free and open (MIT license).** Any VA facility, therapist, nonprofit or developer can use it, test it, and improve it at no cost.

**If you work with veterans and want to try it, test it, or help it grow,** open an [Issue](../../issues) on this page, or reach Squirrel Hunter XP through [YouTube @SquirrelHunterXP](https://www.youtube.com/@SquirrelHunterXP).

**Goes with [Keyboard Recon](https://github.com/squirrelhunterxp/keyboard-recon)**, a free typing school and typing game with Disabled Veteran Access built in (play it at [keyboard-recon.netlify.app](https://keyboard-recon.netlify.app)). DVIC fits the controller to the veteran; Keyboard Recon fits the keyboard and the typing lessons.

Wanted: VA staff and therapists to try it with veterans, veteran gaming nonprofits, and developers to help with Xbox mode, Linux and Mac.

## Privacy

DVIC runs entirely on your PC. The live page is only on `localhost`. Voice recognition is offline, and nothing you say is saved or sent. Test results stay in your folder unless you share them.

## License

MIT — see [LICENSE](LICENSE). Free to use, change and share. Keep the credit line.
