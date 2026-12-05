# SPDX-License-Identifier: Apache-2.0
"""Static figures (light and dark SVG) and the interactive explorer page."""

from __future__ import annotations

from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402
from matplotlib.lines import Line2D  # noqa: E402
from matplotlib.transforms import blended_transform_factory  # noqa: E402

from .explorer import write_explorer  # noqa: E402
from .governance import TIERS  # noqa: E402

THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7",
                  axis="#c2c2c2", s1="#257de0", s2="#f47230"),
    "dark": dict(surface="#0d1117", ink="#efefef", ink2="#9c9c9c", grid="#303030",
                 axis="#474747", s1="#338ced", s2="#e76624"),
}
PER_PERSON = {
    "primary_diagnosis [exact]": "Diagnosis, exact",
    "psychosocial_risk [exact]": "Psychosocial risk, exact",
    "primary_diagnosis [bucketed] -> genomic_tier": "Diagnosis has/none → genomic tier",
}


def _setup(t: dict, figsize: tuple[float, float]):
    plt.rcParams.update({
        "font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 9,
        "svg.fonttype": "path",
        "axes.edgecolor": t["axis"],
        "axes.labelcolor": t["ink2"],
        "xtick.color": t["ink2"],
        "ytick.color": t["ink2"],
        "axes.spines.top": False,
        "axes.spines.right": False,
        "axes.linewidth": 1,
        "xtick.major.size": 0,
        "ytick.major.size": 0,
    })
    fig = plt.figure(figsize=figsize, dpi=100, facecolor=t["surface"])
    return fig


def _style_ax(ax, t: dict, grid_axis: str = "y"):
    ax.set_facecolor(t["surface"])
    ax.grid(axis=grid_axis, color=t["grid"], linewidth=1)
    ax.set_axisbelow(True)


def _titles(fig, t: dict, title: str, subtitle: str):
    fig.text(0.02, 0.965, title, color=t["ink"], fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 0.905, subtitle, color=t["ink2"], fontsize=9.5, va="top")


def _limit(thresholds: dict[int, float] | None, tier: int) -> float:
    return (thresholds or {}).get(tier, TIERS[tier - 1].threshold_bits)


# ---------------------------------------------------------------------------
def privacy_utility(sweep: list[dict], t: dict, limit: float):
    fig = _setup(t, (8, 4.6))
    ax = fig.add_axes([0.09, 0.13, 0.86, 0.66])
    _style_ax(ax, t, "both")

    r2 = np.array([r["utility_r2"] for r in sweep])
    bits = np.array([r["g_leakage_heldout_bits"] for r in sweep])
    ax.plot(r2, bits, color=t["s1"], lw=2, solid_joinstyle="round", solid_capstyle="round", zorder=3)
    ax.plot(r2, bits, "o", ms=8, color=t["s1"], mec=t["surface"], mew=2, zorder=4)

    ax.axhline(limit, color=t["ink2"], lw=1, ls=(0, (4, 3)), zorder=2)
    ax.text(0.99, limit + 0.03, f"Tier 3 limit · {limit:g} bits", color=t["ink2"],
            ha="right", va="bottom", fontsize=9, transform=ax.get_yaxis_transform())

    first_ok = next((r for r in sweep if r["g_leakage_heldout_bits"] <= limit), None)
    for r in sweep:
        b = r["noise_scale"]
        if b in (0.0, 0.3, 1.0):
            ax.annotate(f"b = {b:g}", (r["utility_r2"], r["g_leakage_heldout_bits"]),
                        xytext=(9, -15), textcoords="offset points", color=t["ink"], fontsize=9)
    if first_ok:
        ax.annotate(
            f"b = {first_ok['noise_scale']:g}: first point under the limit,\n"
            f"{first_ok['utility_r2']:.0%} of the signal left",
            (first_ok["utility_r2"], first_ok["g_leakage_heldout_bits"]),
            xytext=(0.17, limit * 0.42), textcoords="data", color=t["ink"], fontsize=9, va="center",
            arrowprops=dict(arrowstyle="-", color=t["ink2"], lw=1, shrinkA=2, shrinkB=6),
        )

    ax.set_xlim(-0.02, 1.04)
    ax.set_ylim(0, max(bits.max(), limit) * 1.15)
    ax.set_xlabel("Signal kept: r² between released and true score")
    ax.set_ylabel("Leakage about risk tier (bits)")
    _titles(fig, t, "Making one person's genomic answer safe removes almost all of its signal",
            f"Polygenic score released with Laplace(b) noise · held-out attack on the genomic "
            f"risk tier · n = {5000:,} synthetic twins")
    return fig


# ---------------------------------------------------------------------------
def leakage_by_experiment(results: list[dict], t: dict):
    groups = (
        ("Answer judged against its own tier", [r for r in results if r["group"] == "own"]),
        ("Linkability (§3.2): judged by what it reveals about a more sensitive attribute",
         [r for r in results if r["group"] == "linkability"]),
    )
    slots: list[tuple[int, str, object]] = []
    for caption, rows in groups:
        if rows:
            slots.append((len(slots), "caption", caption))
            base = len(slots)
            slots.extend([(base + i, "row", r) for i, r in enumerate(rows)])
    total = len(slots)

    head, foot = 1.35, 0.6
    fig = _setup(t, (8, 0.34 * total + head + foot))
    H = fig.get_figheight()
    ax = fig.add_axes([0.37, foot / H, 0.47, 1 - (head + foot) / H])
    _style_ax(ax, t, "x")
    to_fig_x = blended_transform_factory(fig.transFigure, ax.transData)

    rows = [(y, r) for y, kind, r in slots if kind == "row"]
    for y, kind, item in slots:
        if kind == "caption":
            if y:
                ax.axhline(y - 0.5, color=t["axis"], lw=1)
            fig.text(0.02, y, item, transform=to_fig_x, color=t["ink2"], fontsize=8.5,
                     fontweight="bold", va="center")
            continue
        r = item
        lo, hi, lim = r["g_leakage_heldout_bits"], r["g_leakage_plugin_bits"], r["threshold_bits"]
        ax.plot([lim, lim], [y - 0.32, y + 0.32], color=t["ink2"], lw=1, zorder=2)
        ax.plot([lo, hi], [y, y], color=t["s1"], lw=2, solid_capstyle="round", zorder=3)
        ax.plot([hi, hi], [y - 0.26, y + 0.26], color=t["s2"], lw=2, solid_capstyle="round", zorder=4)
        ax.plot(lo, y, "o", ms=8, color=t["s1"], mec=t["surface"], mew=2, zorder=5)
        mark = {"PASS": "✓", "FAIL": "✗", "AT RISK": "!"}[r["verdict"]]
        ax.text(1.03, y, f"{mark} {r['verdict']}", color=t["ink"], va="center", fontsize=9,
                transform=ax.get_yaxis_transform())

    ax.set_yticks([y for y, _ in rows],
                  [f"{r['label'].replace(' -> ', ' → ')}  T{r['target_tier']}" for _, r in rows],
                  color=t["ink"])
    ax.set_ylim(total - 0.4, -0.6)
    ax.set_xlim(0, max(max(r["g_leakage_plugin_bits"] for r in results), 2.5) * 1.05)
    ax.spines["left"].set_visible(False)
    ax.set_xlabel("g-leakage about the target (bits)")

    handles = [
        Line2D([], [], color=t["s1"], marker="o", ms=8, mec=t["surface"], mew=2, lw=0,
               label="held-out attack (lower bound)"),
        Line2D([], [], color=t["s2"], marker="|", ms=10, mew=2, lw=0, label="plug-in estimate"),
        Line2D([], [], color=t["ink2"], marker="|", ms=10, mew=1, lw=0, label="tier limit"),
    ]
    leg = fig.legend(handles=handles, loc="center left", bbox_to_anchor=(0.012, 1 - 0.98 / H),
                     ncol=3, frameon=False, fontsize=9, handletextpad=0.4, columnspacing=1.4)
    for txt in leg.get_texts():
        txt.set_color(t["ink2"])
    fig.text(0.02, 1 - 0.16 / H, "What each twin answer reveals, against its tier's limit",
             color=t["ink"], fontsize=13, fontweight="bold", va="top")
    fig.text(0.02, 1 - 0.47 / H,
             f"n = {results[0]['n']:,} synthetic twins · T1–T3: tier of the target "
             "(Zwitter 2026, §4.2) · limits are illustrative policy parameters",
             color=t["ink2"], fontsize=9.5, va="top")
    return fig


# ---------------------------------------------------------------------------
def per_person(results: list[dict], t: dict):
    picks = [r for label in PER_PERSON for r in results if r["label"] == label]
    fig = _setup(t, (8, 4.1))
    axes = [fig.add_axes([0.075 + i * 0.31, 0.13, 0.26, 0.55]) for i in range(len(picks))]
    ymax = max(max(r["pml_per_person_bits"]) for r in picks) * 1.12

    for i, (ax, r) in enumerate(zip(axes, picks)):
        _style_ax(ax, t)
        pml = np.sort(np.array(r["pml_per_person_bits"]))[::-1]
        x = np.linspace(0, 100, len(pml))
        ax.fill_between(x, pml, step="post", color=t["s1"], alpha=0.10, lw=0)
        ax.step(x, pml, where="post", color=t["s1"], lw=2)
        ax.axhline(r["g_leakage_plugin_bits"], color=t["s2"], lw=2)
        ax.axhline(r["threshold_bits"], color=t["ink2"], lw=1, ls=(0, (4, 3)))
        ax.set_ylim(0, ymax)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        if i:
            ax.set_yticklabels([])
        else:
            ax.set_ylabel("Bits revealed by own answer")
        ax.set_xlabel("People, most exposed first")
        ax.set_title(f"{PER_PERSON[r['label']]}\n{r['share_over_limit']:.0%} of people over the "
                     f"T{r['target_tier']} limit", color=t["ink"], fontsize=9, loc="left", pad=6)

    handles = [
        Line2D([], [], color=t["s1"], lw=2, label="each person's own answer (PML)"),
        Line2D([], [], color=t["s2"], lw=2, label="cohort average (g-leakage)"),
        Line2D([], [], color=t["ink2"], lw=1, ls=(0, (4, 3)), label="tier limit"),
    ]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.012, 0.9), ncol=3,
                     frameon=False, fontsize=9, handletextpad=0.5, columnspacing=1.4)
    for txt in leg.get_texts():
        txt.set_color(t["ink2"])
    fig.text(0.02, 0.965, "An answer can pass on average and still expose individuals",
             color=t["ink"], fontsize=13, fontweight="bold", va="top")
    return fig


# ---------------------------------------------------------------------------
def draw_all(
    results: list[dict],
    sweep: list[dict] | None,
    out_dir: Path,
    thresholds: dict[int, float] | None = None,
) -> list[Path]:
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    written: list[Path] = []
    labels = {r["label"] for r in results}

    for theme, t in THEMES.items():
        figs = {"leakage_by_experiment": leakage_by_experiment(results, t)}
        if all(label in labels for label in PER_PERSON):
            figs["per_person"] = per_person(results, t)
        if sweep:
            figs["privacy_utility"] = privacy_utility(sweep, t, _limit(thresholds, 3))
        for name, fig in figs.items():
            path = out_dir / f"{name}-{theme}.svg"
            fig.savefig(path, facecolor=t["surface"], metadata={"Date": None})
            plt.close(fig)
            written.append(path)

    written.append(write_explorer(results, sweep, out_dir.parent / "explorer.html", thresholds))
    return written
