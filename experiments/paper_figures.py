"""Build the paper's charts and tables from results/. Nothing is typed by hand.

    python experiments/paper_figures.py
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import matplotlib  # noqa: E402

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.patheffects import withStroke  # noqa: E402

from experiments.report import COLOR, GRID, INK, MUTED  # noqa: E402

plt.rcParams.update({"font.family": "STIXGeneral", "mathtext.fontset": "stix", "font.size": 8,
                     "pdf.fonttype": 42, "axes.edgecolor": GRID, "text.color": INK,
                     "axes.labelcolor": INK, "xtick.color": MUTED, "ytick.color": MUTED})
HALO = [withStroke(linewidth=2.5, foreground="white")]
MARK = {"A2": "s", "A3": "D", "A4": "o", "A4 + SCC": "o", "A7 + SCC": "^"}
FIG, TAB = ROOT / "paper/figures", ROOT / "paper/tables"


def read(name, stage):
    return json.loads((ROOT / "results" / name / f"{stage}.json").read_text())


HI = {s: read("HI-Small", s) for s in ("tune", "accuracy", "scaling", "control", "ablation",
                                       "row_order")}
LI = {s: read("LI-Small", s) for s in ("accuracy", "control")}


def axes(w, h, **kw):
    fig, ax = plt.subplots(figsize=(w, h), **kw)
    for a in np.atleast_1d(ax):
        a.grid(color=GRID, lw=0.5)
        a.set_axisbelow(True)
        a.tick_params(length=0)
        for s in a.spines.values():
            s.set_visible(False)
    return fig, ax


def write(fig, name):
    fig.savefig(FIG / f"{name}.pdf", bbox_inches="tight", pad_inches=0.02)
    plt.close(fig)


def scaling():
    fig, ax = axes(3.45, 1.95)
    rows = HI["scaling"]["rows"]
    # label position: (x factor, y factor)
    place = {"A2": ("A2 (DNF at 5M)", .62, 1.55, "right"), "A3": ("A3", 1.18, .9, "left"),
             "A4": ("A4 (DNF at 5M)", .93, 2.1, "right"), "A4 + SCC": ("A4+SCC", 1.18, 1.1, "left"),
             "A7 + SCC": ("A7+SCC", 1.18, 1, "left")}
    for m, (text, fx, fy, ha) in place.items():
        p = [(r["m"], r["seconds"]) for r in sorted(rows, key=lambda r: r["m"])
             if r["method"] == m and r["finished"]]
        ax.plot(*zip(*p), "--" if m == "A4 + SCC" else "-", marker=MARK[m], ms=3.5, lw=1.4,
                color=COLOR[m], mec="white", mew=.4)
        ax.text(p[-1][0] * fx, p[-1][1] * fy, text, ha=ha, va="center", fontsize=7.5,
                path_effects=HALO)
    ax.set(xscale="log", yscale="log", xlabel="Transfers", ylabel="Median time (s)",
           xlim=(8e3, 2.2e7), ylim=(2e-3, 40))
    ax.minorticks_off()
    write(fig, "scaling")


def control():
    fig, axs = axes(3.45, 1.35, ncols=2, sharey=True)
    for ax, (name, c) in zip(axs, (("HI-Small", HI), ("LI-Small", LI))):
        for y, (m, text) in enumerate((("A3", "A3: no time"), ("A3w", "A3w: window"),
                                       ("A4", "A4: window + order"))):
            v = 100 * c["control"]["all_days"][m]["precision"]
            ax.barh(y, v, .62, color=COLOR[m], alpha=.55 if m == "A3w" else 1, lw=0)
            ax.text(v + .2, y, f"{v:.1f}%", va="center", fontsize=7.5)
        ax.set_yticks(range(3), ["A3: no time", "A3w: window", "A4: window + order"], color=INK)
        ax.set_title(name, fontsize=8)
        ax.set_xlim(0, 12)
        ax.set_xlabel("Precision (%)")
        ax.grid(axis="y", visible=False)
    axs[0].invert_yaxis()
    fig.tight_layout(w_pad=.8)
    write(fig, "control")


def precision_recall():
    fig, ax = axes(3.45, 2.0)
    t, c = HI["tune"], HI["control"]["all_days"]
    sets = [("A5 fans", COLOR["A5"], "s", t["a5"], False),
            ("A5 joins", COLOR["A5"], "s", [r["joins"] for r in t["a5"]], True),
            ("A4", COLOR["A4"], "o", t["a4"], False), ("A3w", COLOR["A3"], "D", [c["A3w"]], True),
            ("A3", COLOR["A3"], "D", [c["A3"]], False)]
    for text, color, mk, pts, hollow in sets:
        pts = [p for p in pts if p["precision"]]
        ax.scatter([100 * p["recall"] for p in pts], [100 * p["precision"] for p in pts], s=17,
                   marker=mk, facecolor="white" if hollow else color,
                   edgecolor=color if hollow else "white", lw=.9 if hollow else .4, label=text)
    ax.set(yscale="log", xlabel="Recall (%)", ylabel="Precision (%)", xlim=(-1, 90))
    ax.set_yticks([.1, 1, 10, 100], ["0.1", "1", "10", "100"])
    ax.minorticks_off()
    ax.legend(frameon=False, fontsize=7.5, handletextpad=.2, borderpad=0, loc="upper right")
    write(fig, "precision_recall")


def catch():
    m = HI["accuracy"]["methods"]
    cols = [("A3", "A3"), ("A4", "A4 / A7"), ("A5", "A5 fans"), ("A5 joins only", "A5 joins"),
            ("A4 + A5 joins only", "A4 +\njoins")]
    kinds = ["CYCLE", "SCATTER-GATHER", "GATHER-SCATTER", "FAN-OUT", "FAN-IN", "BIPARTITE",
             "RANDOM", "STACK"]
    v = np.array([[m[c]["attempts"][k][0] / m[c]["attempts"][k][1] for c, _ in cols]
                  for k in kinds])
    fig, ax = axes(3.45, 1.95)
    ax.grid(False)
    blues = matplotlib.colors.LinearSegmentedColormap.from_list(
        "b", ["#f4f8fe", "#84b9f3", "#257de0", "#0e3d7e"])
    ax.pcolormesh(v, cmap=blues, vmin=0, vmax=1, edgecolor="white", lw=1.5)
    for i, k in enumerate(kinds):
        for j, (c, _) in enumerate(cols):
            ax.text(j + .5, i + .5, "{}/{}".format(*m[c]["attempts"][k]), ha="center",
                    va="center", fontsize=7.5, color="white" if v[i, j] > .45 else INK)
    ax.set_xticks(np.arange(len(cols)) + .5, [t for _, t in cols], color=INK)
    ax.set_yticks(np.arange(len(kinds)) + .5, [k.capitalize() for k in kinds], color=INK)
    ax.xaxis.tick_top()
    ax.invert_yaxis()
    write(fig, "catch")


def tex(name, spec, head, rows):
    body = " \\\\\n".join(" & ".join(r) for r in rows)
    (TAB / f"{name}.tex").write_text(
        f"\\begin{{tabular}}{{{spec}}}\n\\toprule\n{head} \\\\\n\\midrule\n{body} \\\\\n"
        "\\bottomrule\n\\end{tabular}\n", encoding="utf-8")


def tables():
    p = lambda x: f"{100 * x:.2f}"
    names = [("A3", "A3 Structural"), ("A3w", "A3w Window only"), ("A4", "A4/A7 Temporal"),
             ("A5", "A5 Fans"), ("A5 joins only", "A5 Joins"),
             ("A4 + A5 joins only", "A4 + A5 joins")]

    def score(c, k):
        a = c["accuracy"]["methods"].get(k, {})
        return a if "f1" in a else c["control"]["all_days"][k]

    best = {(i, x): max(score(c, k)[x] for k, _ in names)
            for i, c in enumerate((HI, LI)) for x in ("precision", "f1")}
    rows = []
    for k, text in names:
        row = [text]
        for i, c in enumerate((HI, LI)):
            s = score(c, k)
            cells = [p(s["precision"]), p(s["recall"]), f"{s['f1']:.3f}"]
            for j, x in ((0, "precision"), (2, "f1")):
                if s[x] == best[i, x]:
                    cells[j] = f"\\textbf{{{cells[j]}}}"
            row += cells
        rows.append(row)
    tex("accuracy", "lrrrrrr", "& \\multicolumn{3}{c}{HI-Small (tuned)} & "
        "\\multicolumn{3}{c}{LI-Small (held out)} \\\\\n\\cmidrule(lr){2-4}\\cmidrule(lr){5-7}\n"
        "Method & P (\\%) & R (\\%) & F1 & P (\\%) & R (\\%) & F1", rows)

    ms = ["A2", "A3", "A4", "A4 + SCC", "A7 + SCC"]
    at = {(r["m"], r["method"]): r for r in HI["scaling"]["rows"]}

    def cell(r):
        if not r["finished"]:
            return "DNF"
        s = r["seconds"]
        return f"{s:.3f}" if s < .1 else f"{s:.2f}"

    tex("scaling", "rrrrrr", "Transfers & A2 & A3 & A4 & A4+SCC & A7+SCC",
        [[f"{m:,}".replace(",", "{,}")] + [cell(at[m, k]) for k in ms]
         for m in sorted({m for m, _ in at})])

    n = lambda x: f"{x:,}".replace(",", "{,}")
    r = HI["row_order"]
    tex("row_order", "lrrrr", "Block order & Whole attempts & TP & FP & P (\\%)",
        [[t, f"{r[k]['attempts_in_one_block']}/{r['attempts']}",
          n(r[k]["A4"]["true_positives"]),
          n(r[k]["A4"]["flagged"] - r[k]["A4"]["true_positives"]), p(r[k]["A4"]["precision"])]
         for k, t in (("file", "As in the file"), ("time", "Sorted by time"))])


if __name__ == "__main__":
    for d in (FIG, TAB):
        d.mkdir(parents=True, exist_ok=True)
    for f in (scaling, control, precision_recall, catch, tables):
        f()
    print("wrote paper/figures and paper/tables")
    for t in sorted(TAB.glob("*.tex")):
        print(t.name, t.read_text(), sep="\n")
