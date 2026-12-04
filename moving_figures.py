"""Moving figures for the README and the project page.

    python3 moving_figures.py

1. Peeking. A/A tests at the archive's traffic and click rate (results/summary.json, "power"), checked 10 times, with
   abtests.stats as in run_all.py. Writes results/peeking_curve.csv (share of 20,000 tests already stopped at each look,
   at |z| > 1.96 and at the corrected threshold), results/peeking_paths.csv (the z statistic of 60 of these tests at
   each look) and figures/peeking.gif.
2. Monitoring. Reads results/weekly.csv, which monitor.py writes, and saves figures/monitoring.gif. Nothing is computed.
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib.animation import FuncAnimation, PillowWriter
from matplotlib.patches import Patch

from abtests import stats

BLUE, RED, GRAY, INK, INK2, GRID = "#257de0", "#c44e52", "#a8a8a8", "#191919", "#666666", "#e7e7e7"
plt.rcParams.update({"font.family": "DejaVu Sans", "font.size": 10, "axes.edgecolor": "#c2c2c2", "axes.labelcolor": INK2,
                     "xtick.color": INK2, "ytick.color": INK2, "axes.spines.top": False, "axes.spines.right": False,
                     "axes.titlesize": 10.5, "axes.titleweight": "bold", "axes.titlelocation": "left"})
LOOKS, SIMS, SHOWN, SEED = 10, 20000, 60, 20261203


def peeking_data():
    S = json.load(open("results/summary.json"))
    rate, n_arm = S["power"]["click_rate"], S["power"]["viewers_per_arm"]
    bound = S["peeking"]["boundary_for_10_looks"]
    rng = np.random.default_rng(SEED)
    step = n_arm // LOOKS
    c = rng.binomial(step, rate, size=(SIMS, LOOKS, 2)).cumsum(axis=1)
    n = step * np.arange(1, LOOKS + 1)
    _, z, _ = stats.rate_diff_test(c[:, :, 0], n[None, :], c[:, :, 1], n[None, :])
    z = np.nan_to_num(z)
    curve = pd.DataFrame({"look": np.arange(1, LOOKS + 1), "visitors_per_arm": n,
                          "stopped_at_1.96": np.maximum.accumulate(np.abs(z) > 1.959964, axis=1).mean(axis=0),
                          "stopped_at_boundary": np.maximum.accumulate(np.abs(z) > bound, axis=1).mean(axis=0)})
    curve.to_csv("results/peeking_curve.csv", index=False, float_format="%.4f")
    paths = pd.DataFrame(z[:SHOWN], columns=[f"look_{k}" for k in range(1, LOOKS + 1)])
    paths.insert(0, "test", np.arange(1, SHOWN + 1))
    paths.to_csv("results/peeking_paths.csv", index=False, float_format="%.3f")
    return curve, z[:SHOWN], bound


def peeking_gif():
    curve, z, bound = peeking_data()
    hit = np.abs(z) > 1.959964
    first = np.where(hit.any(axis=1), hit.argmax(axis=1), LOOKS)          # look (0-based) of the first crossing
    fig, (a, b) = plt.subplots(1, 2, figsize=(9.2, 4.0), gridspec_kw={"width_ratios": [1.5, 1]})
    fig.subplots_adjust(left=0.065, right=0.985, top=0.78, bottom=0.14, wspace=0.2)
    fig.text(0.065, 0.93, "Checking a test early turns a 5% false positive rate into 19%", fontsize=12.5, color=INK, weight="bold")
    sub = fig.text(0.065, 0.87, "", fontsize=9.5, color=INK2)
    a.set_title(f"{SHOWN} A/A tests: two identical headlines")
    a.set_xlim(0.8, LOOKS + 0.2); a.set_ylim(-3.6, 3.6); a.set_xticks(range(1, LOOKS + 1))
    a.set_xlabel("look"); a.set_ylabel("z statistic"); a.yaxis.grid(True, color=GRID); a.set_axisbelow(True)
    for s in (1, -1):
        a.axhline(s * 1.96, color=RED, lw=1.2, ls=(0, (4, 3)))
    a.text(LOOKS + 0.15, 2.05, "p < 0.05", color=RED, fontsize=8.5, ha="right", va="bottom")
    lines = [a.plot([], [], color=GRAY, lw=0.9, alpha=0.8)[0] for _ in range(SHOWN)]
    marks = a.scatter([], [], s=26, color=RED, zorder=4, edgecolor="white", linewidth=0.6)
    b.set_title("Stopped so far, share of 20,000 tests")
    b.set_xlim(0.4, LOOKS + 0.6); b.set_ylim(0, 0.235); b.set_yticks([0, 0.05, 0.10, 0.15, 0.20]); b.set_xticks(range(1, LOOKS + 1)); b.set_xlabel("look")
    b.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f}%"); b.yaxis.grid(True, color=GRID); b.set_axisbelow(True)
    b.axhline(0.05, color=INK2, lw=1, ls=(0, (2, 2)), label="5%, the rate that was promised")
    bars = b.bar(curve["look"], np.zeros(LOOKS), color=RED, width=0.62)
    dots, = b.plot([], [], color=BLUE, lw=2, marker="o", ms=5, mec="white", mew=1)
    blab = b.text(0, 0, "", color=INK, fontsize=10, weight="bold", ha="center", va="bottom")
    b.plot([], [], color=RED, lw=6, label="stop at the first p < 0.05"); b.plot([], [], color=BLUE, lw=2, marker="o", ms=5, label=f"stop only at |z| > {bound:.2f}")
    b.legend(frameon=False, fontsize=8.5, loc="upper left")
    SUB = 5
    frames = [k / SUB for k in range(SUB, LOOKS * SUB + 1)] + [float(LOOKS)] * 26

    def draw(t):
        k = int(np.floor(t + 1e-9))                       # looks completed
        xs = np.arange(1, LOOKS + 1)
        px, py = [], []
        for i, ln in enumerate(lines):
            stop = min(first[i] + 1, LOOKS)               # the test stops at its first crossing
            upto = min(t, stop)
            kk = int(np.floor(upto + 1e-9))
            x, y = list(xs[:kk]), list(z[i, :kk])
            if upto > kk and kk < LOOKS:
                x.append(upto); y.append(z[i, kk - 1] + (upto - kk) * (z[i, kk] - z[i, kk - 1]))
            ln.set_data(x, y)
            crossed = first[i] < LOOKS and t >= first[i] + 1
            ln.set_color(RED if crossed else GRAY); ln.set_alpha(0.95 if crossed else 0.7); ln.set_zorder(3 if crossed else 2)
            if crossed:
                px.append(first[i] + 1); py.append(z[i, first[i]])
        marks.set_offsets(np.column_stack([px, py]) if px else np.empty((0, 2)))
        for j, bar in enumerate(bars):
            bar.set_height(curve["stopped_at_1.96"].iloc[j] if j < k else 0)
        dots.set_data(xs[:k], curve["stopped_at_boundary"].iloc[:k])
        blab.set_position((k, curve["stopped_at_1.96"].iloc[k - 1] + 0.004)); blab.set_text(f"{100 * curve['stopped_at_1.96'].iloc[k - 1]:.0f}%")
        sub.set_text(f"There is no true difference, so every stop is a mistake. After look {k}: {len(px)} of the {SHOWN} tests shown have stopped.")
        return []

    FuncAnimation(fig, draw, frames=frames, blit=False).save("figures/peeking.gif", writer=PillowWriter(fps=9), dpi=100)
    plt.close(fig)


def monitoring_gif():
    w = pd.read_csv("results/weekly.csv", parse_dates=["week"])
    bad = w[w["reported_faulty"]]
    fig, a = plt.subplots(figsize=(9.2, 3.8))
    fig.subplots_adjust(left=0.075, right=0.985, top=0.76, bottom=0.12)
    fig.text(0.075, 0.925, "A weekly sample ratio alarm finds the broken period without being told the dates", fontsize=12.5, color=INK, weight="bold")
    sub = fig.text(0.075, 0.86, "", fontsize=9.5, color=INK2)
    a.set_xlim(w["week"].iloc[0] - pd.Timedelta(days=7), w["week"].iloc[-1] + pd.Timedelta(days=7)); a.set_ylim(0, 1.02)
    a.yaxis.set_major_formatter(lambda v, _: f"{100 * v:.0f}%"); a.set_ylabel("share of tests that fail")
    a.yaxis.grid(True, color=GRID); a.set_axisbelow(True)
    a.axvspan(bad["week"].min() - pd.Timedelta(days=3.5), bad["week"].max() + pd.Timedelta(days=3.5), color="#f1f1f1", lw=0)
    a.text(bad["week"].min() + pd.Timedelta(days=4), 0.95, "period the archive's authors report as faulty", fontsize=8.5, color=INK2)
    bars = a.bar(w["week"], np.zeros(len(w)), width=5.6, color=[RED if x else GRAY for x in w["srm_alarm"]])
    a.legend(handles=[Patch(color=RED, label="week with an alarm"), Patch(color=GRAY, label="week without")], frameon=False, fontsize=8.5, loc="upper right")
    frames = list(range(1, len(w) + 1)) + [len(w)] * 22

    def draw(k):
        for j, bar in enumerate(bars):
            bar.set_height(w["srm_fail_share"].iloc[j] if j < k else 0)
        s = w.iloc[:k]
        sub.set_text(f"Week of {w['week'].iloc[k - 1]:%d %B %Y}. Alarms so far: {int((s.srm_alarm & s.reported_faulty).sum())} in {int(s.reported_faulty.sum())} "
                     f"faulty weeks, {int((s.srm_alarm & ~s.reported_faulty).sum())} in {int((~s.reported_faulty).sum())} other weeks.")
        return []

    FuncAnimation(fig, draw, frames=frames, blit=False).save("figures/monitoring.gif", writer=PillowWriter(fps=14), dpi=100)
    plt.close(fig)


if __name__ == "__main__":
    peeking_gif()
    monitoring_gif()
    print("wrote figures/peeking.gif, figures/monitoring.gif, results/peeking_curve.csv, results/peeking_paths.csv")
