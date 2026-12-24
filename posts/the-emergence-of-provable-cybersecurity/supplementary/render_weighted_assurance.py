"""Reproduce the hypothetical weighted coverage figure in Part VI."""
from pathlib import Path
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Patch
import numpy as np
import seaborn as sns

OUTPUT = Path(__file__).resolve().parents[1] / "figures" / "weighted-assurance.png"
navy, teal, amber, slate, pale = "#172D46", "#218A85", "#C38B28", "#64748B", "#D6DFE7"
routine = np.array([90, 60])
critical = np.array([0, 10])
total = routine + critical
weighted = (routine + 10 * critical) / 190 * 100
y = [1, 0]

with plt.rc_context():
    sns.set_theme(style="white", font="DejaVu Sans")
    fig, (a, b) = plt.subplots(1, 2, figsize=(11.8, 5.2))
    fig.subplots_adjust(left=.16, right=.95, top=.69, bottom=.26, wspace=.37)
    fig.text(.055, .94, "MEASURING ASSURANCE  /  ILLUSTRATIVE MODEL", fontsize=10, color=teal, weight="bold")
    fig.text(.055, .87, "Obligation counts can conceal missing critical coverage", fontsize=19, color=navy, weight="bold")
    fig.text(.055, .81, "Two hypothetical projects, each with 90 routine and 10 critical obligations", fontsize=10.6, color=slate)

    for ax in (a, b):
        ax.spines[["top", "right", "left"]].set_visible(False)
        ax.spines["bottom"].set_color(pale)
        ax.tick_params(axis="both", length=0, labelsize=9)
        ax.set_axisbelow(True)
        ax.grid(axis="x", color="#E5EBF0", linewidth=.8)
        ax.set(xlim=(0, 100), ylim=(-.55, 1.5), xticks=[0, 20, 40, 60, 80, 100])

    a.set_title("A  |  Obligation coverage", loc="left", fontsize=11, weight="bold", color=navy, pad=12)
    a.barh(y, routine, height=.35, color=teal)
    a.barh(y, critical, height=.35, left=routine, color=amber)
    a.barh(y, 100-total, height=.35, left=total, color=pale)
    a.set_yticks(y, ["Project A", "Project B"])
    a.set_xlabel("Share of the 100 obligations (%)", fontsize=9.6, color=navy)

    b.set_title("B  |  Priority-weighted coverage", loc="left", fontsize=11, weight="bold", color=navy, pad=12)
    b.barh(y, weighted, height=.35, color=[slate, teal])
    b.barh(y, 100-weighted, height=.35, left=weighted, color=pale)
    b.set_yticks([])
    b.set_xlabel("Share of the 190 priority points (%)", fontsize=9.6, color=navy)

    for i, yy in enumerate(y):
        a.text(routine[i]/2, yy, str(routine[i]), ha="center", va="center", color="white", weight="bold", fontsize=10)
        if critical[i]:
            a.text(routine[i]+critical[i]/2, yy, str(critical[i]), ha="center", va="center", color=navy, weight="bold", fontsize=10)
        a.text(total[i]+(100-total[i])/2, yy, str(100-total[i]), ha="center", va="center", color=navy, weight="bold", fontsize=10)
        a.text(0, yy-.25, f"{total[i]}% complete  ·  Critical {critical[i]}/10", va="top", fontsize=9.1, weight="bold", color=navy)
        b.text(weighted[i]/2, yy, f"{weighted[i]:.1f}%", ha="center", va="center", color="white", weight="bold", fontsize=10)
        b.text(0, yy-.25, ["Critical gate blocked", "Critical gate satisfied"][i], va="top", fontsize=9.1, weight="bold", color=navy)
    fig.legend(handles=[Patch(facecolor=teal,label="Routine verified (A)"), Patch(facecolor=amber,label="Critical verified (A)"), Patch(facecolor=pale,label="Outstanding")], loc="lower left", bbox_to_anchor=(.05,.10), frameon=False, ncol=3, fontsize=9)
    fig.text(.055,.027,"Source: illustrative calculation. Routine weight = 1 and critical weight = 10.\nCoverage measures obligations or priority points under the example policy.",fontsize=8.5,color=slate)
    fig.savefig(OUTPUT, dpi=180, facecolor="white", bbox_inches="tight")
    plt.close(fig)

