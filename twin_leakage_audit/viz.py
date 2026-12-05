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

THEMES = {
    "light": dict(surface="#ffffff", ink="#191919", ink2="#666666", grid="#e7e7e7",
                  axis="#c2c2c2", s1="#257de0", s2="#f47230"),
    "dark": dict(surface="#0d1117", ink="#efefef", ink2="#9c9c9c", grid="#303030",
                 axis="#474747", s1="#338ced", s2="#e76624"),
}
# Answers that pass on average while exposing many individuals (twin-llm 10k).
PER_PERSON = {
    "postal_area [exact]": "Postal area, exact",
    "hba1c [recorded] -> diabetes_status": "Whether an HbA1c exists → diabetes",
    "age_group [exact] -> diabetes_status": "Age group → diabetes",
}


def _setup(t: dict, figsize: tuple[float, float]):
    plt.rcParams.update({
        "font.family": ["Helvetica Neue", "Helvetica", "Arial", "DejaVu Sans"],
        "font.size": 9,
        "svg.fonttype": "path",
        "svg.hashsalt": "twin-leakage-audit",  # stable element ids: rebuilt SVGs are byte-identical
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


# ---------------------------------------------------------------------------
def privacy_utility(sw: dict, t: dict, source: str):
    spec, limit, rows = sw["spec"], sw["threshold_bits"], sw["rows"]
    fig = _setup(t, (8, 4.8))
    ax = fig.add_axes([0.09, 0.12, 0.86, 0.64])
    _style_ax(ax, t, "both")

    r2 = np.array([r["utility_r2"] for r in rows])
    avg = np.array([r["g_leakage_heldout_bits"] for r in rows])
    p95 = np.array([r["pml_p95_bits"] for r in rows])
    for ys, color in ((p95, t["s2"]), (avg, t["s1"])):
        ax.plot(r2, ys, color=color, lw=2, solid_joinstyle="round", solid_capstyle="round", zorder=3)
        ax.plot(r2, ys, "o", ms=8, color=color, mec=t["surface"], mew=2, zorder=4)
    floor = sw.get("floor")
    if floor:
        for y, color in ((floor["pml_p95_bits"], t["s2"]), (floor["g_leakage_heldout_bits"], t["s1"])):
            ax.plot(0, y, "o", ms=8, mfc=t["surface"], mec=color, mew=2, zorder=5, clip_on=False)
        ax.annotate("value withheld, only whether\nit exists is released", (0, floor["pml_p95_bits"]),
                    xytext=(0.05, (floor["pml_p95_bits"] + limit) / 2), textcoords="data", color=t["ink2"],
                    fontsize=8.5, va="center",
                    arrowprops=dict(arrowstyle="-", color=t["ink2"], lw=1, shrinkA=2, shrinkB=6))

    ax.axhline(limit, color=t["ink2"], lw=1, ls=(0, (4, 3)), zorder=2)
    ax.text(0.99, limit, f"Tier {sw['target_tier']} limit · {limit:g} bits  ", color=t["ink2"],
            ha="right", va="bottom", fontsize=9, transform=ax.get_yaxis_transform())
    for r, y in zip(rows, avg):
        if r["noise_scale"] in (0.0, spec["default_noise"], spec["scales"][-1]):
            ax.annotate(f"b = {r['noise_scale']:g}", (r["utility_r2"], y), xytext=(6, -15),
                        textcoords="offset points", color=t["ink"], fontsize=9)

    shares = [r["share_over_limit"] for r in rows]
    if max(shares) - min(shares) < 0.005:
        line1 = f"{shares[0]:.0%} of people over the limit at every noise level"
    else:
        line1 = (f"People over the limit: {shares[0]:.0%} at b = 0, "
                 f"{shares[-1]:.0%} at b = {rows[-1]['noise_scale']:g}")

    def within(key: str, who: str) -> str:
        ok = next((r for r in rows if r[key] <= limit), None)
        if ok is None:
            return f"{who} never within the limit"
        if ok is rows[0]:
            return f"{who} within the limit throughout"
        return f"{who} within from b = {ok['noise_scale']:g} ({ok['utility_r2']:.0%} of the signal left)"

    claim = f"{line1}\n{within('g_leakage_heldout_bits', 'Average')} · {within('pml_p95_bits', '95th-percentile person')}"
    ax.text(0.5, 0.97, claim, transform=ax.transAxes, ha="center", va="top", color=t["ink"], fontsize=9,
            linespacing=1.5,
            bbox=dict(boxstyle="round,pad=0.4", fc=t["surface"], ec=t["axis"], lw=1))

    ax.set_xlim(-0.03, 1.04)
    ax.set_ylim(0, max(p95.max(), limit) * 1.35)
    ax.set_xlabel(f"Signal kept: r² between released and true {spec['answer']}")
    ax.set_ylabel(f"Leakage about {spec['target'].replace('_', ' ')} (bits)")
    handles = [
        Line2D([], [], color=t["s1"], marker="o", ms=7, mec=t["surface"], mew=2, lw=2,
               label="cohort average (held-out g-leakage)"),
        Line2D([], [], color=t["s2"], marker="o", ms=7, mec=t["surface"], mew=2, lw=2,
               label="95th-percentile person (PML)"),
    ]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.012, 0.85), ncol=2,
                     frameon=False, fontsize=9, handletextpad=0.5, columnspacing=1.6)
    for txt in leg.get_texts():
        txt.set_color(t["ink2"])
    _titles(fig, t, spec["title"],
            f"{spec['answer'][0].upper() + spec['answer'][1:]} released with Laplace(b) noise, b in {spec['unit']} · "
            f"n = {sw['n']:,} {source}")
    return fig


# ---------------------------------------------------------------------------
def leakage_by_experiment(results: list[dict], t: dict, source: str):
    groups = (
        ("Answer judged against its own tier", [r for r in results if r["group"] == "own"]),
        ("Linkability (§3.2): judged by what it reveals about another attribute",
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
             f"n = {results[0]['n']:,} {source} · T1–T3: tier of the target "
             "(Zwitter 2026, §4.2) · limits are illustrative policy parameters",
             color=t["ink2"], fontsize=9.5, va="top")
    return fig


# ---------------------------------------------------------------------------
def per_person(results: list[dict], t: dict, source: str):
    picks = [r for label in PER_PERSON for r in results if r["label"] == label]
    fig = _setup(t, (8, 4.1))
    axes = [fig.add_axes([0.08 + i * 0.315, 0.13, 0.255, 0.55]) for i in range(len(picks))]

    for i, (ax, r) in enumerate(zip(axes, picks)):
        _style_ax(ax, t)
        dist = r["pml_distribution"]
        values = np.array([v for v, _ in dist])
        edges = np.concatenate([[0], np.cumsum([c for _, c in dist])]) / sum(c for _, c in dist) * 100
        ax.stairs(values, edges, fill=True, color=t["s1"], alpha=0.10, lw=0)
        ax.stairs(values, edges, color=t["s1"], lw=2, baseline=None)
        ax.axhline(r["g_leakage_heldout_bits"], color=t["s2"], lw=2)
        ax.axhline(r["threshold_bits"], color=t["ink2"], lw=1, ls=(0, (4, 3)))
        ax.set_ylim(0, max(values[0], r["threshold_bits"]) * 1.15)
        ax.set_xlim(0, 100)
        ax.set_xticks([0, 50, 100], ["0%", "50%", "100%"])
        if not i:
            ax.set_ylabel("Bits revealed by own answer")
        ax.set_xlabel("People, most exposed first")
        ax.set_title(f"{PER_PERSON[r['label']]}\n{r['share_over_limit']:.0%} of people over the "
                     f"T{r['target_tier']} limit", color=t["ink"], fontsize=9, loc="left", pad=6)

    handles = [
        Line2D([], [], color=t["s1"], lw=2, label="each person's own answer (PML)"),
        Line2D([], [], color=t["s2"], lw=2, label="cohort average (held-out g-leakage)"),
        Line2D([], [], color=t["ink2"], lw=1, ls=(0, (4, 3)), label="tier limit"),
    ]
    leg = fig.legend(handles=handles, loc="upper left", bbox_to_anchor=(0.012, 0.9), ncol=3,
                     frameon=False, fontsize=9, handletextpad=0.5, columnspacing=1.4)
    for txt in leg.get_texts():
        txt.set_color(t["ink2"])
    fig.text(0.02, 0.965, "Answers that pass on average still expose individuals",
             color=t["ink"], fontsize=13, fontweight="bold", va="top")
    fig.text(0.98, 0.965, f"n = {picks[0]['n']:,} {source}", color=t["ink2"], fontsize=9, ha="right", va="top")
    return fig


# ---------------------------------------------------------------------------
SOURCES = {"twin-llm-10k": "twin-llm records", "twin-llm-eval": "twin-llm records",
           "genomic-extension": "synthetic twins"}


def draw_all(bundles: list[dict], out_dir: Path, thresholds: dict[int, float] | None = None) -> list[Path]:
    """Figures for the main dataset (twin-llm 10k when present) and the genomic extension."""
    fig_dir = Path(out_dir) / "figures"
    fig_dir.mkdir(parents=True, exist_ok=True)
    by_key = {b["dataset"]["key"]: b for b in bundles}
    main = by_key.get("twin-llm-10k") or by_key.get("twin-llm-eval")
    ext = by_key.get("genomic-extension")
    written: list[Path] = []

    for theme, t in THEMES.items():
        figs = {}
        if main:
            src = SOURCES[main["dataset"]["key"]]
            figs["leakage_by_experiment"] = leakage_by_experiment(main["results"], t, src)
            if all(any(r["label"] == lab for r in main["results"]) for lab in PER_PERSON):
                figs["per_person"] = per_person(main["results"], t, src)
            if main.get("sweep"):
                figs["privacy_utility"] = privacy_utility(main["sweep"], t, src)
        if ext:
            figs["genomic-leakage_by_experiment"] = leakage_by_experiment(ext["results"], t, SOURCES["genomic-extension"])
            figs["genomic-privacy_utility"] = privacy_utility(ext["sweep"], t, SOURCES["genomic-extension"])
        for name, fig in figs.items():
            path = fig_dir / f"{name}-{theme}.svg"
            fig.savefig(path, facecolor=t["surface"], metadata={"Date": None})
            plt.close(fig)
            written.append(path)

    written.append(write_explorer(bundles, Path(out_dir) / "explorer.html", thresholds))
    return written
