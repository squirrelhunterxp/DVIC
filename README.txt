DISABLED VETERANS INPUT CHANGER (DVIC) — v1.0
Credits: Squirrel Hunter XP (youtube.com/@SquirrelHunterXP) · Claude AI
Not medical advice. It's XP, not MD.

START HERE
1. Double-click "Run DVIC.bat". A black window opens and stays open (it shows what's happening).
2. DVIC checks every part. If something is RED, a check page opens: tell Claude "check the log".
3. The small DVIC window opens, and the LIVE PAGE opens in Chrome (http://localhost:8765).
   If the live page is already open in a tab, DVIC reuses it (no new tab every time).
4. Everything is on the live page: LIVE · CONTROLLER TEST VIEW · SETUP (click to map) ·
   SETTINGS + FIXERS · VOICE · CHECK-UP TESTS · ABOUT. The red PANIC button is always at the top.
Doesn't matter: which USB port, which order you plug controllers in (each one keeps its slot).

WHAT'S IN v1.0 (built and tested as v0.2)
- Your controllers keep their slot numbers after a restart (slots.json) and after an arcade
  stick mode switch. Your names for them ("8BitDo Pro 2") show everywhere (names.json).
  Click a name in the CONTROLLER TEST VIEW to change it. Printed letters (B on the bottom etc.).
- Problem fixers per controller: double-press fix (80 ms), flicker fix (15 ms), missed-tap fix
  (80 ms), slow keys, palm rejection, stuck-button watchdog (warn 8 s, lets go at 10 s),
  hold-to-confirm 1 s for quit/menu, tap / double tap / hold on one button (0.25 s / 0.5 s).
- Sticks: dead zones, curves (eye-exam picker), anti-wobble smoothing, mirror filter, quiet
  drift fix + DRIFT FIX WIZARD, bigger trigger dead zone.
- Two people: "last mover" needs a REAL move (wobble never steals), and SMOOTH ASSIST
  (the helper eases in to 50% over 0.4 s, the player always keeps control).
- HOME = hold select + start for 1 second (Steam grabs the home button).
- TOGGLE ON banner, health lights, helper view stick radar, history log (history folder).
- Voice commands, offline (see below). DVIC has its own chime, so it never sounds like your
  desktop widget.
- Both check-up tests built in (CHECK-UP TESTS tab); results saved in "Test results".
- Xbox mode can hide your real pads from games (HidHide).

VOICE (optional, one time)
- Double-click "Install Voice.bat" (installs the engine from the wheels\voice folder, then
  downloads the ~40 MB English voice model once). Then start DVIC again.
- Talk: hold SELECT (−) on the Pro 2 and say a command ("reload"). Chime = done. Low "huh?"
  tone = not sure, nothing happens. "menu" and "quit game" need you to say "confirm" after.
- Teach it your voice: VOICE tab → SAY IT 3 TIMES next to a command.
- Built in: "panic", "home", "mic off". Mic: Windows default; in VR set "mic": "Oculus".
- Nothing you say is saved or sent anywhere.

XBOX MODE (later, your click)
- Needs the ViGEmBus driver installed (one-time, your click), then set "output": "xbox" in
  profiles\default.json. To hide the real pads from games, also install HidHide (your click).
- Until then DVIC runs in SCREEN mode (safe: nothing is sent to games).

FILES
- profiles\default.json        your settings (the live page edits it; a .backup is kept)
- profiles\test-v01-2-controllers.json   the 11 Dec test profile (swaps, shifts, turbo)
- slots.json / names.json      which controller is which, and your names for them
- settings.json                answers to the first-run question, ignored banners
- history\                     one small line a minute about how your controls are doing
- Test results\                check-up test logs + charts saved from the CHECK-UP TESTS tab
- DVIC-log.txt                 everything the program said (tell Claude: "check the log")
- sim\                         Claude's simulations (sim_claude.py, sim_his_way.py, sim_v02.py)
