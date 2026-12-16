# DVIC v1.0 — QUICK GUIDE · Squirrel Hunter XP · Claude AI
One page. Print it and keep it by the PC. Not medical advice: XP, not MD.

**START:** double-click **Run DVIC.bat** → the small DVIC window and the live page (http://localhost:8765) open.
**PLUG IN:** any USB port, any order. Each controller keeps its slot number, even after a restart.
**STOP:** close the small DVIC window (everything is let go), then press any key in the black window.
**STUCK BUTTON?** click the red **PANIC** button at the top of the live page, or **hold select (−) + start (+) for 1 second** (HOME: all shifts and toggles off). The watchdog warns at 8 s and lets go at 10 s by itself.

## The live page tabs
| Tab | What it's for |
|---|---|
| LIVE | What the game is getting right now, the banner (TOGGLE ON, shifts, FROZEN) |
| CONTROLLER TEST VIEW | Every controller with its printed button names. Click a name to rename it |
| SETUP | Click to map: press the button you have, then click what the game should get |
| SETTINGS | Problem fixers per controller, stick curves (eye-exam picker), dead zones, drift fix, two-person settings |
| VOICE | Mic on/off, command list, SAY IT 3 TIMES to teach your voice, TRY IT box |
| CHECK-UP TESTS | Chase the Squirrel (sticks) and Double-Tap Test (buttons), with saved results |
| ABOUT | Credits |

## Problem fixers (SETTINGS, per controller)
| Problem | Fixer | Starting setting |
|---|---|---|
| One press counts twice | Double-press fix | 80 ms |
| Button flickers on/off | Flicker fix | 15 ms |
| Quick tap gets missed | Missed-tap fix | 80 ms |
| Resting stick moves with the other thumb | Mirror filter | 20% |
| Stick drifts | Drift fix (quiet) + DRIFT FIX WIZARD | on |
| Stick never reaches the edge | Outer dead zone | 95% |
| Risky buttons (quit, menu) | Hold to confirm | 1 s |

## Two people, one character
- **Last mover** (default): a REAL move takes over. Wobble never steals control.
- **Smooth Assist:** the helper eases in up to 50% over 0.4 s. The player always keeps control.

## Voice commands (after Install Voice.bat, optional)
Say the wake word **"squirrel"** then the command (or switch to push-to-talk: hold **select (−)** and talk; set on the VOICE tab).
Chime = done. Low "huh?" = not sure, nothing happens. **"menu"** and **"quit game"** need **"confirm"** after.
Example commands: reload · jump · crouch · hold fire · menu · quit game. Always there: **panic · home · mic off**.
Nothing you say is saved or sent.

## Output (SETTINGS, or "output" in profiles\default.json)
screen = test only (safe) · xbox = virtual Xbox pad (ViGEmBus) · esp32 = DVIC Pad board · keyboard = keys

## Button names (for the profile file)
A B X Y LB RB BACK START GUIDE LS RS DUP DDOWN DLEFT DRIGHT · sticks/triggers LX LY RX RY LT RT
8BitDo / Nintendo layout printed letters: B bottom, A right, Y left, X top. DVIC shows the printed letters.

Trouble? Look in **DVIC-log.txt** in the DVIC folder.
