"""
Builds the presentation figures from a REAL run of the distributed
simulator (python distributed/run_demo.py):

  * term_*.png      terminal windows of several machines, rendered from
                    their own log files over the same time window
  * seq_*.png       sequence diagrams drawn from trace.jsonl, i.e. from
                    the messages actually exchanged during the run
  * temperature.png room temperature, setpoint and heater state over time

Usage:  .venv/bin/python docs/presentation/make_figures.py
"""

import json
import re
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
from PIL import Image, ImageDraw, ImageFont  # noqa: E402

ROOT = Path(__file__).resolve().parents[2]
LOGS = ROOT / "results" / "distributed"
OUT = Path(__file__).resolve().parent / "figures"
OUT.mkdir(exist_ok=True)

NAMES = {"environment": "ENVIRONNEMENT", "thermostat": "M1 CAPTEUR", "controller": "M2 CONTROLEUR",
         "actuator": "M3 ACTIONNEUR", "user": "M4 UTILISATEUR", "attacker": "M5 ATTAQUANT",
         "ml": "M6 ML", "spark": "M7 SPARK"}
COLORS = {"environment": "#B0B0B0", "thermostat": "#4FC3F7", "controller": "#FFFFFF",
          "actuator": "#FFD54F", "user": "#81C784", "attacker": "#EF5350",
          "ml": "#CE93D8", "spark": "#64B5F6"}

trace = [json.loads(l) for l in open(LOGS / "trace.jsonl")]
markers = [e for e in trace if "scenario" in e]
events = [e for e in trace if "scenario" not in e]


def window(prefix):
    """Start and end time of the scenario whose name starts with prefix."""
    for i, m in enumerate(markers):
        if m["scenario"].startswith(prefix):
            end = markers[i + 1]["t"] if i + 1 < len(markers) else 1e12
            return m["t"], end
    raise KeyError(prefix)


def log_lines(machine):
    out = []
    for line in open(LOGS / f"{machine}.log"):
        m = re.match(r"\[(\d\d:\d\d:\d\d\.\d+)\] .{14} (.*)", line.rstrip("\n"))
        if m:
            out.append((m.group(1), m.group(2)))
    return out


def tod(t):
    return datetime.fromtimestamp(t).strftime("%H:%M:%S.%f")[:-3]


# ------------------------------------------------------------------ terminals

FONT = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 17)
FONT_B = ImageFont.truetype("/System/Library/Fonts/Menlo.ttc", 18, index=1)


def terminal(machine, t0, t1, w, h, keep=None, first=None):
    img = Image.new("RGB", (w, h), "#1E1E1E")
    d = ImageDraw.Draw(img)
    d.rectangle([0, 0, w, 34], fill="#3A3A3A")
    for i, c in enumerate(("#FF5F56", "#FFBD2E", "#27C93F")):
        d.ellipse([12 + i * 22, 11, 26 + i * 22, 25], fill=c)
    d.text((90, 7), f"{NAMES[machine]}  -  python distributed/{script(machine)}", font=FONT_B, fill="#E0E0E0")
    a, b = tod(t0), tod(t1)
    lines = [(ts, txt) for ts, txt in log_lines(machine) if a <= ts <= b]
    if keep:
        lines = [x for x in lines if re.search(keep, x[1])]
    max_lines = (h - 46) // 23
    lines = lines[:max_lines] if first else lines[-max_lines:]
    chars = (w - 20) // 10
    y = 44
    for ts, txt in lines:
        s = f"[{ts[:8]}] {txt}"
        s = s if len(s) <= chars else s[:chars - 1] + "…"
        d.text((10, y), s, font=FONT, fill=COLORS[machine])
        y += 23
    return img


def script(machine):
    return {"environment": "environment.py", "thermostat": "thermostat.py", "controller": "controller.py",
            "actuator": "actuator.py", "user": "user_station.py", "attacker": "attacker.py",
            "ml": "ml_unit.py", "spark": "spark_unit.py"}[machine]


def grid(name, panels, t0, t1, cols=2, w=1180, h=560):
    rows = (len(panels) + cols - 1) // cols
    canvas = Image.new("RGB", (cols * w + (cols + 1) * 14, rows * h + (rows + 1) * 14), "#0B0B0B")
    for i, p in enumerate(panels):
        machine, opts = (p, {}) if isinstance(p, str) else p
        img = terminal(machine, t0, t1, w, h, **opts)
        canvas.paste(img, (14 + (i % cols) * (w + 14), 14 + (i // cols) * (h + 14)))
    canvas.save(OUT / f"{name}.png")


# ------------------------------------------------------------------ sequence diagrams

ORDER = ["user", "attacker", "thermostat", "environment", "controller", "ml", "spark", "actuator"]


def select(t0, t1, start_label, stop_to, skip_noise=True, before=None):
    """Events from the first one whose label starts with start_label up to the
    controller's reply to stop_to."""
    evs = [e for e in events if t0 <= e["t"] < t1]
    i = next(k for k, e in enumerate(evs) if e["label"].startswith(start_label))
    out = []
    for e in evs[i:]:
        if skip_noise and e["from"] in ("thermostat",) or (e["from"] == "controller" and e["label"].startswith("INFO") and e.get("reply") and e["to"] != stop_to):
            continue
        if skip_noise and e["from"] == "environment" and e["to"] == "thermostat":
            continue
        out.append(e)
        if e["from"] == "controller" and e["to"] == stop_to and e.get("reply") and not e["label"].startswith("INFO"):
            break
    if before:
        out = before + out
    return out


def draw_sequence(name, title, blocks, height_per=0.42, width=13.3):
    evs = [e for _, b in blocks for e in b]
    parts = [p for p in ORDER if any(p in (e["from"], e["to"]) for e in evs)]
    n = sum(len(b) for _, b in blocks) + sum(1 for note, _ in blocks if note)
    fig, ax = plt.subplots(figsize=(width, 1.6 + n * height_per))
    x = {p: i for i, p in enumerate(parts)}
    top = n + 0.6
    for p in parts:
        ax.plot([x[p], x[p]], [-0.3, top], color="#9AA5B1", lw=1, ls=(0, (4, 3)), zorder=1)
        ax.text(x[p], top + 0.35, NAMES[p], ha="center", va="center", fontsize=11, fontweight="bold",
                color="white", bbox=dict(boxstyle="round,pad=0.45", fc=COLORS_DARK[p], ec="none"))
    y = n
    for note, block in blocks:
        if note:
            ax.text(-0.45, y, note, fontsize=10.5, fontstyle="italic", color="#37474F", va="center")
            y -= 1
        for k, e in enumerate(block):
            a, b = x[e["from"]], x[e["to"]]
            failed = (not e.get("reply") and e["to"] in ("ml", "spark")
                      and not (k + 1 < len(block) and block[k + 1]["from"] == e["to"]))
            color = "#C62828" if failed else ("#546E7A" if e.get("reply") else "#1A237E")
            label = e["label"]
            if e["from"] == "controller" and e.get("reply") and label == "INFO":
                label = "telemetrie"
            ax.annotate("", xy=(b, y), xytext=(a, y),
                        arrowprops=dict(arrowstyle="-|>", color=color, lw=1.6,
                                        ls="--" if e.get("reply") else "-"))
            if failed:
                ax.text(b, y, "X", color="#C62828", fontsize=15, fontweight="bold", ha="center", va="center")
                label += "  (injoignable)"
            ax.text((a + b) / 2, y + 0.13, label, ha="center", va="bottom", fontsize=9.5, color=color,
                    bbox=dict(fc="white", ec="none", pad=0.4))
            y -= 1
    ax.set_xlim(-0.6, len(parts) - 0.4)
    ax.set_ylim(-0.6, top + 0.9)
    ax.axis("off")
    ax.set_title(title, fontsize=14, fontweight="bold", loc="left", color="#102A43")
    fig.tight_layout()
    fig.savefig(OUT / f"{name}.png", dpi=150, bbox_inches="tight", pad_inches=0.1)
    plt.close(fig)


COLORS_DARK = {"environment": "#757575", "thermostat": "#0277BD", "controller": "#263238",
               "actuator": "#F57F17", "user": "#2E7D32", "attacker": "#C62828",
               "ml": "#6A1B9A", "spark": "#1565C0"}


# ------------------------------------------------------------------ temperature

def temperature_plot():
    pts = []
    for ts, txt in log_lines("controller"):
        m = re.match(r"<- M1 CAPTEUR : (\d+\.\d+) C \(consigne (\d+\.\d+) C, (\w+), actionneur (\w+)\)", txt)
        if m:
            pts.append((ts, float(m.group(1)), float(m.group(2)), m.group(3), m.group(4)))
    t0 = datetime.strptime(pts[0][0], "%H:%M:%S.%f")
    sec = [(datetime.strptime(p[0], "%H:%M:%S.%f") - t0).total_seconds() for p in pts]
    fig, ax = plt.subplots(figsize=(13, 4.6))
    for i in range(len(pts) - 1):
        if pts[i][3] != "RUNNING":
            ax.axvspan(sec[i], sec[i + 1], ymin=0, ymax=0.06, color="#90A4AE", lw=0)
        if pts[i][4] == "HEAT":
            ax.axvspan(sec[i], sec[i + 1], color="#FFCCBC", lw=0)
    # restart points: the system goes back to RUNNING only on an accepted START
    for i in range(1, len(pts)):
        if pts[i][3] == "RUNNING" and pts[i - 1][3] != "RUNNING" and sec[i] > 5:
            ax.annotate("START accepte", (sec[i], 17.0), xytext=(sec[i] + 1, 17.6), fontsize=9,
                        color="#2E7D32", arrowprops=dict(arrowstyle="->", color="#2E7D32"))
    ax.plot(sec, [p[1] for p in pts], color="#BF360C", lw=2.2, label="temperature mesuree par M1")
    ax.step(sec, [p[2] for p in pts], where="post", color="#1565C0", lw=1.8, ls="--", label="consigne (M2)")
    base = datetime.strptime(tod(markers[0]["t"]), "%H:%M:%S.%f")
    for m in markers[1:-1]:
        s = (datetime.strptime(tod(m["t"]), "%H:%M:%S.%f") - t0).total_seconds()
        tag = "R" if m["scenario"].startswith("RETOUR") else m["scenario"].split(".")[0]
        ax.axvline(s, color="#78909C", lw=0.8)
        ax.text(s + 0.5, 25.3, tag, fontsize=12, fontweight="bold", color="#455A64")
    ax.fill_between([], [], color="#FFCCBC", label="chauffage actif (M3)")
    ax.fill_between([], [], color="#90A4AE", label="systeme arrete (STOPPED)")
    ax.set_xlabel("temps (s)")
    ax.set_ylabel("temperature (C)")
    ax.set_ylim(16.5, 26)
    ax.legend(loc="lower center", bbox_to_anchor=(0.5, 1.0), ncol=4, fontsize=10, frameon=False)
    ax.spines[["top", "right"]].set_visible(False)
    fig.tight_layout()
    fig.savefig(OUT / "temperature.png", dpi=150)
    plt.close(fig)


# ------------------------------------------------------------------ main

if __name__ == "__main__":
    a0, a1 = window("A.")
    start = next(e["t"] for e in events if a0 <= e["t"] and e["label"].startswith("COMMAND START"))
    grid("term_A_normal", ["thermostat", "controller", "actuator", "environment"], start - 1.2, start + 9,
         w=1180, h=330, )
    grid("term_A_user", [("user", {"first": True}), ("controller", {"first": True, "keep": "<- M4|avis|decision|actionneur"})],
         a0, a1, w=1180, h=430)

    b0, b1 = window("B.")
    _, b2 = window("B2.")
    grid("term_B_attacks", [("attacker", {"first": True}),
                            ("controller", {"keep": "<- M5|avis|decision SPARK|ETAT", "first": True}),
                            ("ml", {"first": True}), ("spark", {"first": True})], b0, b2, w=1180, h=420)

    c0, c1 = window("C.")
    grid("term_C_flood", [("attacker", {"first": True}), ("controller", {"keep": "<- M5|decision SPARK|ETAT", "first": True}),
                          ("ml", {"first": True}), ("spark", {"first": True})], c0, c1, w=1180, h=640)

    d0, _ = window("D.")
    e0, e1 = window("E.")
    grid("term_DE_failures", [("controller", {"keep": "<- M|avis|injoignable|decision", "first": True}),
                              ("user", {"first": True}), ("attacker", {"first": True}),
                              ("spark", {"first": True})], d0, e1, w=1180, h=420)

    # sequence diagrams
    pre = [e for e in events if a0 <= e["t"] < start and e["from"] == "thermostat"][-1:]
    draw_sequence("seq_1_normal", "Fonctionnement normal : START accepte, chauffage active",
                  [(None, select(a0, a1, "COMMAND START", "user", before=pre))])
    draw_sequence("seq_2_attack", "Cyberattaque : rejeu non vu par le ML, bloque par SPARK",
                  [(None, select(b0, b1, "INFO (espionnage)", "attacker"))])
    flood = [e for e in events if c0 <= e["t"] < c1 and e["label"].startswith("INONDATION 4/")][0]["t"]
    draw_sequence("seq_3_hybrid", "Architecture hybride : inondation detectee par le ML, rejetee par SPARK",
                  [(None, select(flood - 0.001, c1, "INONDATION 4/", "attacker"))], height_per=0.6, width=8)
    draw_sequence("seq_4_failures", "Defaillances : ML indisponible, puis SPARK indisponible",
                  [("Unite ML arretee : SPARK decide avec les regles seules", select(d0, e0, "COMMAND SET_TEMPERATURE", "user")),
                   ("Unite SPARK arretee : rejet par defaut (fail closed)", select(e0, e1, "COMMAND STATUS", "user"))])
    temperature_plot()
    print("figures written to", OUT)
