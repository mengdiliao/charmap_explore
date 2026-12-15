"""Thesis figures. Every plotted score comes from one of the four report tables."""
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.colors import LinearSegmentedColormap, TwoSlopeNorm
from matplotlib.patches import Rectangle
from matplotlib.ticker import PercentFormatter

from .protocol import ANCHOR, LEVELS, REFERENCE, WORKLOADS

INK = "#162e44"
MUTED = "#435e70"
TEAL = "#006f67"
ORANGE = "#ae471b"
LIGHT = "#e6f0f7"
GRID = "#dae4ea"
PAPER = "#f8fafc"


def canvas(title, subtitle, height):
    fig = plt.figure(figsize=(11.2, height), facecolor="white")
    fig.text(.035, 1 - .41/height, title, size=17, weight="bold", color=INK)
    fig.text(.035, 1 - .72/height, subtitle, size=10.6, color=MUTED)
    return fig


def clean(ax):
    for spine in ax.spines.values():
        spine.set_visible(False)
    ax.tick_params(length=0, pad=6, colors=MUTED, labelsize=10)


def sensitivity(rows):
    fig = canvas("Reference Joint CM vs. optimized Bloom filter",
                 "Difference in pruning rate (percentage points)     /     Joint CM minus Bloom filter     /     First two and last two characters", 5.2)
    partitions = sorted({r["partition_size"] for r in rows})
    delta = {(r["workload"], r["partition_size"], r["nominal_bpk"]): float(r["delta_bloom_pp"])
             for r in rows if r["primary_grid"]}
    cmap = LinearSegmentedColormap.from_list("delta", ["#853711", "#f7f8f6", "#006e64"])
    scale = TwoSlopeNorm(0, vmin=-85, vmax=85)
    for i, w in enumerate(WORKLOADS):
        ax = fig.add_axes([.12 + .45*i, .215, .38, .535])
        clean(ax)
        values = [[delta[w, p, k] for k in LEVELS] for p in partitions]
        ax.imshow(values, cmap=cmap, norm=scale, aspect="auto")
        ax.set_title(w.title(), color=INK, fontsize=12, weight="bold", pad=10)
        ax.set_xticks(range(len(LEVELS)), [f"{k:.3f}" for k in LEVELS])
        ax.set_xlabel("Nominal bits per key", color=MUTED, labelpad=6)
        ax.set_yticks(range(len(partitions)), [f"{p:,}" for p in partitions] if not i else [])
        if not i:
            ax.set_ylabel("Rows per partition", color=MUTED, labelpad=7)
        for y, p in enumerate(partitions):
            for x, k in enumerate(LEVELS):
                v = values[y][x]
                ax.add_patch(Rectangle((x-.5, y-.5), 1, 1, fill=False, lw=2, edgecolor="white"))
                if (p, round(k*p/8)) == ANCHOR:
                    ax.add_patch(Rectangle((x-.47, y-.46), .94, .92, fill=False, lw=2, edgecolor=INK))
                color = "white" if abs(v) > 48 else TEAL if v > 0 else INK
                ax.text(x, y, f"{v:+.2f}".replace("-", "−"), ha="center", va="center",
                        color=color, size=11.8, weight="bold" if v > 0 else "normal")
    fig.text(.035, .043, "Positive values favor Joint CM. Outlined cells mark the reference setting. The separate 256-byte sweep is in the CSV.",
             size=9.6, color=MUTED)
    return fig


def losses(rows):
    fig = canvas("Where does the reference map lose pruning power?",
                 "8,000 rows per partition     /     512 bytes per summary     /     First two and last two characters", 5.55)
    ax = fig.add_axes([.145, .49, .81, .305])
    clean(ax)
    ax.set(xlim=(0, 100), ylim=(-.55, 1.55))
    ax.set_yticks([1, 0], [r["workload"].title() for r in rows], weight="bold")
    ax.xaxis.set_major_formatter(PercentFormatter(100))
    ax.set_axisbelow(True)
    ax.grid(axis="x", color=GRID)
    segments = [("actual_joint_pct", "Actual pruning", TEAL),
                ("hashing_loss_pp", "Hashing loss", "#edab54"),
                ("projection_loss_pp", "Projection loss", "#d7e4f0")]
    for y, r in zip([1, 0], rows):
        start = 0
        for key, label, color in segments:
            width = float(r[key])
            ax.barh(y, width, left=start, color=color, height=.56, label=label if y else None)
            if key == "projection_loss_pp":
                ax.text(start+width/2, y, f"Projection loss   {width:.2f} pp", ha="center",
                        va="center", size=10.7, color=INK, weight="bold")
            start += width
        ax.plot([start, start], [y-.28, y+.28], color=INK, lw=1.5)
    ax.legend(loc="lower center", bbox_to_anchor=(.5, 1), frameon=False, ncol=3, labelcolor=INK)
    columns = [("Oracle", "oracle_pct"), ("Exact joint", "exact_joint_pct"),
               ("Actual joint", "actual_joint_pct"), ("Bloom filter", "bloom_pct"),
               ("Projection loss", "projection_loss_pp"), ("Hashing loss", "hashing_loss_pp")]
    for i, (name, key) in enumerate(columns):
        x = .205 + i*.136
        fig.text(x, .322, name, ha="center", size=9.8, color=MUTED)
        for y, r in zip([.239, .161], rows):
            unit = " pp" if key.endswith("_pp") else "%"
            if i == 0:
                fig.text(.035, y, r["workload"].title(), color=INK, size=10.4, weight="bold")
            fig.text(x, y, f"{r[key]:.2f}"+unit, ha="center", color=TEAL if i == 2 else INK, size=10.6)
    fig.text(.035, .049, "The bar ends at the full-key oracle. Actual pruning plus hashing loss gives the exact tuple ceiling. Bloom is a separate baseline.",
             size=9.3, color=MUTED)
    return fig


def positions(rows):
    fig = canvas("Pruning with four character positions",
                 "Shalla     /     8,000 rows per partition     /     512 bytes per summary     /     0.512 nominal bits per key", 6.1)
    fig.text(.035, .77, "Positions", size=12, weight="bold", color=INK)
    fig.text(.035, .727, "First two and last two, then 8 random sets", size=9.1, color=MUTED)
    for j, w in enumerate(WORKLOADS):
        x0 = [.315, .656][j]
        ax = fig.add_axes([x0, .185, .302, .52])
        subset = [r for r in rows if r["workload"] == w]
        bloom = float(subset[0]["bloom_pct"])
        values = [float(r["actual_joint_pct"]) for r in subset]
        fig.text(x0, .77, w.title(), weight="bold", color=INK, size=12)
        fig.text(x0, .727, f"Optimized Bloom filter  {bloom:.2f}%", size=10, color=ORANGE)
        clean(ax)
        ax.set(ylim=(len(subset)-.5, -.5), xlim=(0, 26), yticks=[], facecolor=PAPER)
        ax.set_xlabel("Actual pruning rate (%)", fontsize=10.3, labelpad=7, color=INK)
        ax.grid(axis="x", lw=.8, color=GRID)
        ax.axvline(bloom, color=ORANGE, lw=1.5, ls=(0, (3, 2)))
        ax.axhspan(-.5, .5, color=LIGHT, zorder=-1)
        for i, (r, v) in enumerate(zip(subset, values)):
            ref = r["design"] == REFERENCE
            color = INK if ref else TEAL
            if not j:
                pos = "[" + r["positions"].replace(";", ", ").replace("-", "−") + "]"
                y = .185 + .52*(1-(i+.5)/len(subset))
                fig.text(.035, y, "Reference" if ref else r["design"], size=9.4, va="center",
                         color=INK if ref else MUTED, weight="bold" if ref else "normal")
                fig.text(.279, y, pos, ha="right", va="center", color=INK, size=10.5,
                         fontfamily="DejaVu Sans Mono", weight="bold" if ref else "normal")
            ax.plot([0, v], [i, i], lw=1.7, color=color, alpha=.27)
            ax.scatter(v, i, s=47, marker="D" if ref else "o", color=color, zorder=4,
                       edgecolors="white", linewidth=.75)
            right = v < bloom or v > 21
            ax.text(v + (-.65 if right else .65), i, f"{v:.2f}", ha="right" if right else "left",
                    va="center", size=9.7, color=color, weight="bold" if v == max(values) or ref else "normal",
                    bbox=dict(facecolor=LIGHT if ref else PAPER, edgecolor="none", pad=.4))
    fig.text(.035, .041, "Positions start at 0 from the left and −1 from the right. Dashed lines show Bloom filter pruning at the same budget.",
             color=MUTED, size=9.25)
    return fig


def render(folder, tables):
    folder.mkdir(exist_ok=True, parents=True)
    with plt.rc_context({"font.family": "DejaVu Sans", "pdf.fonttype": 42}):
        for name, plot in (("01_sensitivity", sensitivity), ("02_losses", losses),
                           ("03b_positions", positions)):
            fig = plot(tables[name])
            fig.savefig(folder / f"{name}.png", dpi=300)
            fig.savefig(folder / f"{name}.pdf", metadata={"CreationDate": None})
            plt.close(fig)
