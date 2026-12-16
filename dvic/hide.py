"""
Hide the real controllers from games while DVIC is in Xbox mode (yellow item, kept 11 Dec 1655).
Uses HidHide (free, by the ViGEm team). DVIC itself is put on HidHide's allow list so it can
still read them; the game only sees DVIC's one virtual pad. Nothing here installs anything:
if HidHide isn't installed, DVIC says so and keeps working (the game may see 2 pads).
Credits: Squirrel Hunter XP · Claude AI
"""
import json
import os
import subprocess
import sys

CLI_PATHS = [r"C:\Program Files\Nefarius Software Solutions\HidHide\x64\HidHideCLI.exe",
             r"C:\Program Files\Nefarius Software Solutions e.U\HidHide\x64\HidHideCLI.exe"]


def find_cli():
    for p in CLI_PATHS:
        if os.path.exists(p):
            return p
    return None


def _run(cli, *args):
    r = subprocess.run([cli, *args], capture_output=True, text=True, timeout=10)
    return r.returncode, (r.stdout or "") + (r.stderr or "")


def hide_real_pads():
    """Returns (ok, text for the page)."""
    cli = find_cli()
    if not cli:
        return False, "HidHide is not installed, so the game may see your real pads too. (Install is your click: see README.)"
    try:
        _run(cli, "--app-reg", sys.executable)           # DVIC (this Python) can still read them
        code, out = _run(cli, "--dev-gaming")
        devs = json.loads(out) if out.strip().startswith("[") else []
        hidden = 0
        for group in devs:
            for d in group.get("devices", [group]):
                path = d.get("deviceInstancePath")
                name = (d.get("friendlyName") or "") + " " + (group.get("friendlyName") or "")
                if not path or "virtual" in name.lower() or "vigem" in name.lower():
                    continue
                _run(cli, "--dev-hide", path)
                hidden += 1
        _run(cli, "--cloak-on")
        return True, f"Real pads hidden from games ({hidden} device entries). DVIC still reads them."
    except Exception as ex:
        return False, f"HidHide error: {ex}"


def unhide_all():
    cli = find_cli()
    if not cli:
        return
    try:
        _run(cli, "--cloak-off")
    except Exception:
        pass
