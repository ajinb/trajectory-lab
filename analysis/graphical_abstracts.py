"""Graphical abstracts for papers 2 and 5. Every value is read from paper/tables_p2345.md.

Usage: python analysis/graphical_abstracts.py <output dir>   (needs matplotlib)
"""
import pathlib, re, sys
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt

ROOT = pathlib.Path(__file__).resolve().parent.parent
TABLES = (ROOT / "paper" / "tables_p2345.md").read_text()
INK, MUTED, AXIS, BLUE, ORANGE, GRAY = "#191919", "#666666", "#d9d9d9", "#257de0", "#f47230", "#9c9c9c"
plt.rcParams.update({"font.family": ["Helvetica", "Arial", "DejaVu Sans"], "font.size": 12, "text.color": INK})


def rows(key):
    block = re.search(rf"### {key}\n\n(.*?)(?:\n\n|\Z)", TABLES, re.S).group(1).splitlines()[2:]
    return [[c.strip() for c in r.strip("|").split("|")] for r in block]


def pct(cell):
    return float(re.search(r"([\d.]+)%", cell).group(1))


def frame(title, sub, foot, xlabel, xmax, n):
    fig, ax = plt.subplots(figsize=(12, 6.75), dpi=100)
    fig.subplots_adjust(left=0.29, right=0.95, top=0.74, bottom=0.16)
    fig.text(0.03, 0.955, title, fontsize=19, weight="bold", va="top")
    fig.text(0.03, 0.875, sub, fontsize=13, color=MUTED, va="top")
    fig.text(0.03, 0.03, foot, fontsize=11, color=MUTED)
    ax.set_xlim(0, xmax); ax.set_ylim(n - 0.5, -0.5)
    ax.set_xlabel(xlabel, color=MUTED, labelpad=8)
    ax.xaxis.set_major_formatter(lambda v, _: f"{v:.0f}%")
    ax.tick_params(axis="x", colors=MUTED, length=0); ax.tick_params(axis="y", length=0, labelsize=13)
    ax.grid(axis="x", color=AXIS, lw=1); ax.set_axisbelow(True)
    for s in ("top", "right", "bottom"):
        ax.spines[s].set_visible(False)
    ax.spines["left"].set_color(AXIS)
    return fig, ax


def bar(ax, y, v, h, color):
    ax.barh(y, v, height=h, color=color)
    ax.annotate(f"{v:.1f}%", (v, y), xytext=(6, 0), textcoords="offset points", va="center", fontsize=12.5)


def sandbox(out):
    cl = {(r[0], r[1]): pct(r[4]) for r in rows("p5_cleanup")}
    pr = {(r[0], r[1]): pct(r[4]) for r in rows("p5_t5")}
    items = [("Deny every delete", cl, "Deny any delete"),
             ("Deny deletes, setting\nend-of-run cleanup aside", cl, "Deny any delete, cleanup set aside"),
             ("Deny every package install", pr, "Deny any install"),
             ("Deny installs, except the\nrepository itself", pr, "Deny installs except the repository itself")]
    fig, ax = frame("Delete bans mostly block end-of-run cleanup; install bans do not",
                    "Share of solvable tasks left with no successful run that complies with the policy",
                    "Offline replay over 147,110 recorded coding-agent runs", "Solvable tasks lost", 23, len(items))
    for i, (_, t, k) in enumerate(items):
        bar(ax, i - 0.17, t[("OpenHands", k)], 0.31, BLUE)
        bar(ax, i + 0.17, t[("SWE-agent", k)], 0.31, ORANGE)
    ax.set_yticks(range(len(items)), [x[0] for x in items])
    ax.legend(handles=[plt.Rectangle((0, 0), 1, 1, color=c) for c in (BLUE, ORANGE)], labels=["OpenHands", "SWE-agent"],
              loc="lower right", bbox_to_anchor=(1, 1.0), ncol=2, frameon=False, fontsize=12.5, handlelength=1, handleheight=1)
    fig.savefig(out / "sandbox-replay.png"); plt.close(fig)


def eviction(out):
    t4 = {r[0]: pct(r[1]) for r in rows("p2_t4")}
    b = {(r[0], r[1]): pct(r[2]) for r in rows("p2_batched")}
    items = [("Keep the last 10 observations", t4["Last-10 observations (masking)"]),
             ("LRU, compacting to half", b[("32k", "LRU, compact to 50% of budget")]),
             ("FIFO", t4["FIFO"]), ("LRU", t4["LRU"]),
             ("LRU, outputs over 8,000\ncharacters not kept", t4["LRU, >8k chars transient"]),
             ("Clairvoyant reference\n(evicts furthest next use)", t4["Clairvoyant (furthest next use)"])]
    fig, ax = frame("At a tight budget, dropping large outputs beats recency alone",
                    "Distant references lost by each context-eviction policy (OpenHands, 32,000-character budget)",
                    "Replay of 67,074 recorded OpenHands runs. At 128,000 characters, dropping large outputs does worse than plain LRU.",
                    "Distant references lost", 60, len(items))
    for i, (_, v) in enumerate(items):
        bar(ax, i, v, 0.42, GRAY if i == len(items) - 1 else BLUE)
    ax.set_yticks(range(len(items)), [x[0] for x in items])
    fig.savefig(out / "context-reuse-eviction.png"); plt.close(fig)


if __name__ == "__main__":
    o = pathlib.Path(sys.argv[1]); o.mkdir(parents=True, exist_ok=True)
    sandbox(o); eviction(o)
