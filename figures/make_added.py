"""Render Figures 3–5 and compact source tables. MIT, Sho Miyazaki, 2026."""

import argparse, csv, json
from pathlib import Path
import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle
from matplotlib.lines import Line2D
from matplotlib.ticker import FormatStrFormatter

root = Path(__file__).resolve().parents[1]
a = argparse.ArgumentParser(description=__doc__)
a.add_argument("--output-dir", type=Path, required=True)
dest = a.parse_args().output_dir.resolve()
if dest == root or root in dest.parents or dest.exists():
    a.error("Use a new external directory.")
dest.mkdir(parents=True)


def read(p):
    return json.loads((root / p).read_bytes())


def rows(p):
    with (root / p).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def table(p, header, values):
    with (dest / p).open("w", encoding="utf-8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(header)
        w.writerows(values)


def save(fig, name):
    fig.savefig(
        dest / (name + ".png"), dpi=200, metadata={"Software": "Technical Record 1.1.0"}
    )
    fig.savefig(
        dest / (name + ".svg"),
        metadata={"Date": None, "Creator": "Technical Record 1.1.0"},
    )
    plt.close(fig)


navy = "#153348"
teal = "#01685F"
rust = "#9F3D21"
blue = "#205783"
muted = "#405B69"
plt.rcParams.update(
    {
        "font.family": "DejaVu Sans",
        "font.size": 11,
        "axes.edgecolor": "#A3B5BB",
        "axes.labelcolor": muted,
        "xtick.color": muted,
        "ytick.color": muted,
        "axes.spines.right": False,
        "axes.spines.top": False,
        "svg.hashsalt": "diagnostic-boundaries-110",
        "svg.fonttype": "none",
    }
)


def page(num, title, description, h=6.15):
    fig = plt.figure(figsize=(12, h), facecolor="white")
    fig.text(0.038, 0.927, "FIGURE  " + num, fontsize=11, color=teal, weight="bold")
    fig.text(0.038, 0.842, title, fontsize=20, color=navy, weight="bold")
    fig.text(0.038, 0.777, description, fontsize=11.5, color=muted)
    return fig


n = "data/nucleic_acid/"
e = "evidence/nucleic_acid/"
run = {c: read(n + c + "/pilot_state.json") for c in ["H", "L", "steering"]}
qc = {c: read(e + c + "/runtime_qc.json") for c in "HL"}
geo = {c: read(n + c + "/expected_summary.json") for c in "HL"}
old = rows("data/execution_summary.csv")
out = []
for record, case in zip(old, ["Standard", "Chunking"], strict=True):
    if record["outcome"] != "MEMORY_STOP" or record["output_qc_status"] != "NOT_RUN":
        raise ValueError("November record")
    out.append(
        [case, 263, "Memory stop", "No return", "None saved", "Not run", "Not assessed"]
    )
for c, title in [("H", "H_OH"), ("L", "Direct L"), ("steering", "L steering")]:
    x = run[c]
    size = read(e + c + "/settings.json")["input"]["tokens"]
    if x["real_predict"] == "RETURNED":
        if not (root / n / c / "prediction.cif").is_file():
            raise ValueError("Missing output")
        contract = qc[c]["technical_output_complete"]
        if c == "H" and geo[c]["stereo_pass"] == 63 and geo[c]["links"]["n"] == 16:
            assessment = "Limited pass"
        elif (
            c == "L"
            and geo[c]["stereo_inverted"] == 64
            and qc[c]["chemical_geometry_eligibility"] == "FAIL"
        ):
            assessment = "Fail"
        else:
            raise ValueError(c)
        out.append(
            [
                title,
                size,
                "Reached",
                "Returned",
                "CIF saved",
                contract.title(),
                assessment,
            ]
        )
    elif x["status"] == "BLOCKED" and "BEFORE_LOAD" in x["stop_reason"]:
        out.append(
            [
                title,
                size,
                "Pre-load block",
                "Unreached",
                "None saved",
                "Not run",
                "Not evaluated",
            ]
        )
    else:
        raise ValueError(c)
table(
    "campaign_outcomes.csv",
    [
        "case",
        "tokens",
        "inference",
        "prediction",
        "coordinates",
        "technical_contract",
        "chemical_assessment",
    ],
    out,
)
fig = page(
    "03",
    "What each attempt reached",
    "Five fixed Windows CPU attempts. The technical contract checks file completeness. Chemical assessment uses coordinates.",
)
ax = fig.add_axes([0.034, 0.225, 0.932, 0.50])
ax.set(xlim=(0, 1), ylim=(0, 6))
ax.axis("off")
bounds = [0, 0.154, 0.24, 0.397, 0.547, 0.691, 0.834, 1.0]
for r, vals in enumerate(
    [
        [
            "Workload",
            "Tokens",
            "Inference",
            "Prediction",
            "Coordinates",
            "Contract",
            "Chemistry",
        ]
    ]
    + out
):
    for j, item in enumerate(vals):
        left = bounds[j]
        width = bounds[j + 1] - left
        bg, color = ("#EEF3F6", navy) if j < 2 else ("#F1F4F5", muted)
        if r == 0:
            bg, color = navy, "white"
        elif item in ["Returned", "CIF saved", "Pass", "Reached"]:
            bg, color = "#E0F1EC", teal
        elif item in ["Memory stop", "Fail", "Pre-load block"]:
            bg, color = "#FBEAE1", rust
        elif item == "Limited pass":
            bg, color = "#E4EEF9", blue
        ax.add_patch(
            Rectangle((left, 5 - r), width, 1, facecolor=bg, edgecolor="white", lw=2)
        )
        ax.text(
            left + (0.012 if j == 0 else width / 2),
            5.5 - r,
            str(item),
            ha="left" if j == 0 else "center",
            va="center",
            fontsize=10.5,
            color=color,
            weight=(
                "bold" if j == 0 or r == 0 or color in [rust, teal, blue] else "normal"
            ),
        )
fig.text(
    0.038,
    0.143,
    "Both returned predictions retained the runtime state REAL_OUTPUT_QC_FAILED.",
    color=navy,
    weight="bold",
    fontsize=11.2,
)
fig.text(
    0.038,
    0.079,
    "H_OH received a limited post-hoc assessment. The steering attempt stopped before model load. Its effect remains unknown.",
    color=muted,
    fontsize=10.6,
)
save(fig, "figure3_outcomes")

pot = read("data/potential_reference.json")
d = rows(n + "D/expected_signs.csv")
den = [len(rows(n + c + "/expected_stereo.csv")) for c in "HL"] + [len(d)]
num = [geo[c]["stereo_pass"] for c in "HL"] + [
    sum(v["D_vs_L_output_same"] == "True" for v in d)
]
actual = geo["L"]["bond"]["min"]
ctrl = pot["artificial_distance"]
lo, hi = pot["effective_bounds"]
if actual != pot["actual_cif_distance"]:
    raise ValueError("Bond identity")
table(
    "chemical_landmarks.csv",
    ["quantity", "value", "denominator_or_unit"],
    [
        [k, m, b]
        for k, m, b in zip(
            ["H_expected", "L_expected", "L_D_fixture"], num, den, strict=True
        )
    ]
    + [
        [k, m, "angstrom"]
        for k, m in zip(
            [
                "actual_L_N1",
                "artificial_compression",
                "effective_lower",
                "effective_upper",
            ],
            [actual, ctrl, lo, hi],
            strict=True,
        )
    ],
)
fig = page(
    "04",
    "Sugar stereochemistry and the N1 phosphate bond",
    "A geometry check of saved predictions and a separate target-specific test of the Boltz-2 potential.",
    6.35,
)
fig.text(
    0.038, 0.672, "A   Ordered sign agreement", weight="bold", color=navy, fontsize=13
)
fig.text(0.50, 0.672, "B   N1 P–OP2 distance", weight="bold", color=navy, fontsize=13)
ax = fig.add_axes([0.05, 0.29, 0.395, 0.324])
ax.set(xlim=(0, 1.28), ylim=(-0.4, 3.0))
ax.axis("off")
for j, (label, col) in enumerate(
    zip(
        [
            "H_OH  /  expected signs",
            "Direct L  /  expected signs",
            "Direct L  /  D fixture signs",
        ],
        [teal, rust, blue],
    )
):
    y = 2.07 - j * 1.15
    ax.text(0, y + 0.4, label, color=muted, fontsize=11)
    ax.barh([y], [1], height=0.22, color="#E4EBEE")
    ax.barh([y], [num[j] / den[j]], height=0.22, color=col)
    if num[j] == 0:
        ax.plot([0], [y], marker="|", ms=14, color=col, mew=3, clip_on=False)
    ax.text(
        1.05,
        y,
        f"{num[j]}/{den[j]}",
        va="center",
        color=col,
        weight="bold",
        fontsize=12,
    )
ax = fig.add_axes([0.512, 0.317, 0.435, 0.306])
ax.set(xlim=(0.45, 2.04), ylim=(-0.45, 2.5), yticks=[], xticks=[0.5, 1, 1.5, 2])
ax.spines["left"].set_visible(False)
ax.xaxis.set_major_formatter(FormatStrFormatter("%.1f"))
ax.set_xlabel("Distance (Å)", labelpad=6)
ax.grid(axis="x", color="#D8E2E7", lw=0.8)
for x, y, label, col, marker in [
    (actual, 1.15, "Predicted CIF", rust, "o"),
    (ctrl, 0.22, "Artificial control", blue, "D"),
]:
    ax.scatter([x], [y], s=80, marker=marker, color=col, zorder=3)
    ax.text(
        x + 0.065,
        y,
        f"{label}    {x:.6f} Å",
        va="center",
        color=col,
        fontsize=11.3,
        weight="bold",
    )
ax.plot([lo, hi], [2.07] * 2, "|-", lw=5, ms=17, mew=2, color=teal)
ax.text(
    lo - 0.055,
    2.08,
    f"Potential interval\n{lo:.6f}–{hi:.6f} Å",
    ha="right",
    va="center",
    fontsize=10.4,
    color=teal,
    weight="bold",
)
fig.text(
    0.038,
    0.153,
    "The D fixture is a fixed input. Sign agreement alone cannot validate a D structure.",
    color=navy,
    weight="bold",
    fontsize=11.2,
)
fig.text(
    0.038,
    0.084,
    "The two distances come from separate coordinates. The interval applies to feature indices 175 and 177 only.",
    color=muted,
    fontsize=10.7,
)
save(fig, "figure4_chemistry")

m = read(n + "steering/memory_relative.json")
events = read(n + "steering/worker_events.json")
g = 2**30
gate = read(e + "steering/limits.json")["gate_a_bytes"] / g
t = [x["elapsed_ns"] / 1e9 for x in m]
stop = events[-1]["elapsed_ns"] / 1e9
if len(m) != 62 or events[-1]["error_reason"] != "PILOT_GATE_A_DENIED_BEFORE_LOAD":
    raise ValueError("Gate A")
fig = page(
    "05",
    "The steering attempt stopped before model load",
    "All 62 supervisor records are shown. Gate A required at least 9 GiB of both available RAM and system commit headroom.",
    6.75,
)
ax = fig.add_axes([0.095, 0.284, 0.846, 0.365])
ax.set(
    xlim=(-0.12, 9.16),
    ylim=(8.805, 9.71),
    xticks=range(10),
    yticks=[8.9, 9, 9.2, 9.4, 9.6],
)
ax.set_ylabel("System headroom (GiB)", labelpad=9)
ax.set_xlabel("Seconds from the first supervisor record", labelpad=8)
ax.grid(axis="y", color="#E1E9ED", zorder=0)
ax.axhline(gate, color=rust, ls=(0, (4, 3)), lw=1.5, zorder=2)
ax.axvline(stop, color=navy, lw=1.4, ls=":", zorder=1)
ax.text(
    stop - 0.08,
    9.616,
    f"Worker exception logged at {stop:.3f} s",
    color=navy,
    ha="right",
    weight="bold",
    fontsize=10.5,
)
ax.text(0.15, 9.038, "Gate A   9 GiB", color=rust, fontsize=10.3, weight="bold")
for k, s, c, marker in [
    ("available_physical_bytes", "Available physical RAM", blue, "o"),
    ("commit_headroom_bytes", "Commit headroom", teal, "^"),
]:
    vals = [x[k] / g for x in m]
    ax.scatter(
        t,
        vals,
        color=c,
        marker=marker,
        s=27,
        linewidths=0.25,
        edgecolor="white",
        zorder=3,
        label=f"{s}   ·   {sum(v<gate for v in vals)}/{len(vals)} below gate",
    )
ax.legend(
    ncol=2,
    frameon=False,
    bbox_to_anchor=(0.46, 1.225),
    loc="upper center",
    fontsize=10.8,
    columnspacing=2.0,
    handlelength=1.4,
    markerscale=1.5,
)
fig.text(
    0.038,
    0.119,
    f"Last supervisor sample at {t[-1]:.3f} s. The worker’s own Gate A measurement was not saved.",
    weight="bold",
    color=navy,
    fontsize=11.3,
)
fig.text(
    0.038,
    0.058,
    "The dotted line marks the exception record. Two samples share a timestamp. The series contains no model-inference measurements.",
    color=muted,
    fontsize=10.2,
)
save(fig, "figure5_preload")
print(
    json.dumps(
        dict(figures=[3, 4, 5], stereo=num, records=len(m), exception_logged_s=stop)
    )
)
