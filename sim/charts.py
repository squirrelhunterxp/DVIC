"""Test charts (Squirrel Hunter XP rule: every test comes with charts)."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from harness import Rig, base_profile

OLIVE, GOLD, RED, BG, TXT = "#6b8e23", "#e8b04a", "#b03a2e", "#1b1f16", "#e6ead8"
plt.rcParams.update({"figure.facecolor": BG, "axes.facecolor": "#262b1f", "text.color": TXT,
                     "axes.labelcolor": TXT, "xtick.color": TXT, "ytick.color": TXT,
                     "axes.edgecolor": "#55604a", "font.size": 11})

fig, axs = plt.subplots(3, 1, figsize=(11, 12), gridspec_kw={"height_ratios": [1, 1.2, 1.2]})

# 1. rounds
ax = axs[0]
rounds = ["R1 my sim", "R1 your sim", "R2 my sim", "R2 your sim", "R3 your sim"]
passed = [13, 32, 13, 35, 44]
failed = [0, 3, 0, 0, 0]
ax.bar(rounds, passed, color=OLIVE, label="passed")
ax.bar(rounds, failed, bottom=passed, color=RED, label="failed")
for i, (p, f) in enumerate(zip(passed, failed)):
    ax.text(i, p + f + 0.6, f"{p}/{p+f}", ha="center", color=TXT, fontweight="bold")
ax.set_title("Test rounds — red = bugs your way of testing caught (stuck toggled LB)", color=GOLD)
ax.set_ylim(0, 50); ax.legend(facecolor="#262b1f", labelcolor=TXT)

# 2. two people, one stick (last mover wins)
g = Rig(base_profile()); g.plug(1); g.plug(2)
p1, p2 = [], []
script = [(0.0, 1, 0.0), (0.2, 1, 0.8), (0.6, 2, -1.0), (1.0, 1, 0.4), (1.4, 1, 0.0), (1.8, 2, 0.0)]
t, si = 0.0, 0
xs, outv = [], []
while t < 2.2:
    while si < len(script) and script[si][0] <= t:
        g.move(script[si][1], "LX", script[si][2]); si += 1
    o = g.step(0.01); t += 0.01
    xs.append(t); outv.append(o.axes["LX"])
    p1.append(g.devs["1"].axes.get("LX", 0)); p2.append(g.devs["2"].axes.get("LX", 0))
ax = axs[1]
ax.plot(xs, p1, color="#8fb8de", lw=2, ls="--", label="Person 1 stick (player)")
ax.plot(xs, p2, color="#d98cb3", lw=2, ls="--", label="Person 2 stick (helper)")
ax.plot(xs, outv, color=GOLD, lw=3.5, label="What the game sees")
ax.set_title("Two people, one stick — 'whoever moved last wins'", color=GOLD)
ax.set_xlabel("seconds"); ax.set_ylabel("stick left ← → right"); ax.set_ylim(-1.15, 1.15)
ax.legend(facecolor="#262b1f", labelcolor=TXT, loc="lower left")

# 3. shift: hold A, press shift, let go out of order
g = Rig(base_profile()); g.plug(1); g.plug(2)
events = [(0.2, "press", 1, "A"), (0.5, "press", 2, "LB"), (0.8, "release", 1, "A"),
          (1.1, "press", 1, "A"), (1.4, "release", 2, "LB"), (1.7, "release", 1, "A")]
t, ei = 0.0, 0
xs, A, Y, SH = [], [], [], []
while t < 2.0:
    while ei < len(events) and events[ei][0] <= t:
        e = events[ei]; (g.press if e[1] == "press" else g.release)(e[2], e[3]); ei += 1
    o = g.step(0.01); t += 0.01
    xs.append(t); A.append(1 if o.buttons["A"] else 0); Y.append(1 if o.buttons["Y"] else 0)
    SH.append(1 if "SHIFT 1" in g.eng.active else 0)
ax = axs[2]
ax.fill_between(xs, [s * 3.2 for s in SH], 0, color="#3a4130", step="post", label="SHIFT 1 held (ctrl 2 LB)")
ax.step(xs, [a * 0.8 + 0.1 for a in A], color="#8fb8de", lw=3, where="post", label="game sees A")
ax.step(xs, [y * 0.8 + 1.6 for y in Y], color=GOLD, lw=3, where="post", label="game sees Y")
ax.set_yticks([0.5, 2.0]); ax.set_yticklabels(["A", "Y"])
ax.set_title("Shift in odd order: A held BEFORE shift stays A; shift then A = Y; let go of shift first = still Y", color=GOLD, fontsize=10)
ax.set_xlabel("seconds"); ax.legend(facecolor="#262b1f", labelcolor=TXT, loc="upper right", fontsize=9)

fig.suptitle("Disabled Veterans Input Changer v0.1 — Test Charts   (Squirrel Hunter XP)", color=GOLD, fontsize=14, fontweight="bold")
fig.tight_layout(rect=[0, 0, 1, 0.97])
fig.savefig("../DVIC_v0.1_test_charts.png", dpi=110)
print("saved")
