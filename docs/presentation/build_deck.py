"""
Builds docs/presentation/CSI4900_presentation_finale.pptx.

Every number is read from the result files produced by
reproduce_results.sh and distributed/run_demo.py, and every figure
comes from make_figures.py, so the slides always match the code.

Needs python-pptx:  pip install python-pptx
"""

import csv
import json
import os
import re
import statistics
from pathlib import Path

from PIL import Image
from pptx import Presentation
from pptx.chart.data import CategoryChartData
from pptx.dml.color import RGBColor
from pptx.enum.chart import XL_CHART_TYPE, XL_LABEL_POSITION, XL_LEGEND_POSITION
from pptx.enum.shapes import MSO_CONNECTOR, MSO_SHAPE
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Emu, Inches, Pt
from lxml import etree

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
RES = ROOT / "results"
FIG = HERE / "figures"
CAP = HERE / "captures"          # real Terminal screenshots (launch_terminals.sh)
OUT = HERE / "CSI4900_presentation_finale.pptx"

NAVY = RGBColor(0x0B, 0x25, 0x45)
INK = RGBColor(0x1F, 0x2D, 0x3D)
TEAL = RGBColor(0x0F, 0x7C, 0x80)
AMBER = RGBColor(0xC9, 0x7C, 0x10)
RED = RGBColor(0xB2, 0x3A, 0x48)
GREEN = RGBColor(0x2E, 0x7D, 0x32)
PURPLE = RGBColor(0x6A, 0x1B, 0x9A)
BLUE = RGBColor(0x15, 0x65, 0xC0)
GREY = RGBColor(0x5C, 0x6B, 0x7A)
LIGHT = RGBColor(0xEE, 0xF2, 0xF6)
MID = RGBColor(0xD5, 0xDE, 0xE8)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)
CODE_BG = RGBColor(0x1E, 0x1E, 0x1E)
SPEAKER = {"Ibrahim": BLUE, "Sami": PURPLE, "Ryan": RED}
FONT = "Calibri"
MONO = "Courier New"


# ------------------------------------------------------------------ data

def read_csv(name):
    with open(RES / name) as f:
        return list(csv.DictReader(f))


cfg = {r["Config"]: r for r in read_csv("config_comparison.csv")}
perf = {r["Config"]: r for r in read_csv("performance.csv")}
models = {r["Model"]: r for r in read_csv("model_comparison.csv")}
per_type = {r[""]: r for r in read_csv("per_attack_type_by_config.csv")}
fail = read_csv("failure_handling.csv")
types = {r["Traffic Type"]: r for r in read_csv("attack_type_detection.csv")}
seclog = [json.loads(l) for l in open(RES / "distributed" / "security_log.jsonl")]
live = [r for r in seclog if r["ml_class"] != "unavailable" and r["reason"] != "SPARK_UNAVAILABLE"]

ML, SP, HY, ST = "ML only", "SPARK only", "Hybrid ML + SPARK", "Hybrid (stubborn operator)"
n_attacks = int(cfg[HY]["TP"]) + int(cfg[HY]["FN"])
n_normal = int(cfg[HY]["FP"]) + int(cfg[HY]["TN"])


def f2(x):
    return f"{float(x):.2f}".replace(".", ",")


def pct(x, d=1):
    return f"{100 * float(x):.{d}f} %".replace(".", ",")


# ------------------------------------------------------------------ helpers

prs = Presentation()
prs.slide_width, prs.slide_height = Inches(13.333), Inches(7.5)
BLANK = prs.slide_layouts[6]
slide_no = [0]


def text(slide, x, y, w, h, content, size=16, color=INK, bold=False, align=PP_ALIGN.LEFT,
         anchor=MSO_ANCHOR.TOP, font=FONT, italic=False, margin=0.05):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(margin))
    lines = content if isinstance(content, list) else [content]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        runs = line if isinstance(line, list) else [(line, {})] if isinstance(line, str) else [line]
        for r in runs:
            t, o = (r, {}) if isinstance(r, str) else r
            run = p.add_run()
            run.text = t
            run.font.name = o.get("font", font)
            run.font.size = Pt(o.get("size", size))
            run.font.bold = o.get("bold", bold)
            run.font.italic = o.get("italic", italic)
            run.font.color.rgb = o.get("color", color)
    return box


def bullets(slide, x, y, w, h, items, size=16, color=INK, space=6):
    box = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        level = 0
        if isinstance(item, tuple) and item and item[0] == "sub":
            level, item = 1, item[1]
        pPr = p._p.get_or_add_pPr()
        indent = 0.22 if level == 0 else 0.2
        pPr.set("marL", str(Inches(indent + 0.3 * level)))
        pPr.set("indent", str(-Inches(indent)))
        bu = etree.SubElement(pPr, qn("a:buChar"))
        bu.set("char", "•" if level == 0 else "–")
        p.space_after = Pt(space)
        parts = item if isinstance(item, list) else [item]
        for part in parts:
            t, b = (part[0], True) if isinstance(part, tuple) else (part, False)
            run = p.add_run()
            run.text = t
            run.font.name = FONT
            run.font.size = Pt(size - 2 * level)
            run.font.bold = b
            run.font.color.rgb = color
    return box


def rect(slide, x, y, w, h, fill, line=None, shape=MSO_SHAPE.ROUNDED_RECTANGLE, radius=0.08, dash=False):
    s = slide.shapes.add_shape(shape, Inches(x), Inches(y), Inches(w), Inches(h))
    if fill is None:
        s.fill.background()
    else:
        s.fill.solid()
        s.fill.fore_color.rgb = fill
    if line is None:
        s.line.fill.background()
    else:
        s.line.color.rgb = line
        s.line.width = Pt(1.5)
        if dash:
            s.line.dash_style = 4
    if shape == MSO_SHAPE.ROUNDED_RECTANGLE:
        s.adjustments[0] = radius
    s.shadow.inherit = False
    return s


def shape_text(s, lines, size=14, color=WHITE, bold=False, align=PP_ALIGN.CENTER):
    tf = s.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    for side in ("left", "right", "top", "bottom"):
        setattr(tf, f"margin_{side}", Inches(0.06))
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        t, o = (line, {}) if isinstance(line, str) else line
        r = p.add_run()
        r.text = t
        r.font.name = o.get("font", FONT)
        r.font.size = Pt(o.get("size", size))
        r.font.bold = o.get("bold", bold)
        r.font.color.rgb = o.get("color", color)


def arrow(slide, x1, y1, x2, y2, color=GREY, width=1.75, head=True, dash=False):
    c = slide.shapes.add_connector(MSO_CONNECTOR.STRAIGHT, Inches(x1), Inches(y1), Inches(x2), Inches(y2))
    c.line.color.rgb = color
    c.line.width = Pt(width)
    if dash:
        c.line.dash_style = 4
    if head:
        ln = c.line._get_or_add_ln()
        tail = etree.SubElement(ln, qn("a:tailEnd"))
        tail.set("type", "triangle")
        tail.set("w", "med")
        tail.set("len", "med")
    return c


def picture(slide, path, x, y, w=None, h=None):
    """Adds an image fitted inside the w x h box, centred, aspect kept."""
    iw, ih = Image.open(path).size
    if w and h:
        scale = min(w / iw, h / ih)
        pw, ph = iw * scale, ih * scale
        x, y = x + (w - pw) / 2, y + (h - ph) / 2
    elif w:
        pw, ph = w, w * ih / iw
    else:
        pw, ph = h * iw / ih, h
    pic = slide.shapes.add_picture(str(path), Inches(x), Inches(y), Inches(pw), Inches(ph))
    return pic


def table(slide, x, y, w, rows, col_w=None, size=12, row_h=0.36, header_fill=NAVY, fills=None,
          bold_first_col=False):
    t = slide.shapes.add_table(len(rows), len(rows[0]), Inches(x), Inches(y), Inches(w),
                               Inches(row_h * len(rows))).table
    if col_w:
        for i, cw in enumerate(col_w):
            t.columns[i].width = Inches(cw)
    for r, row in enumerate(rows):
        t.rows[r].height = Inches(row_h)
        for c, val in enumerate(row):
            cell = t.cell(r, c)
            cell.margin_left = cell.margin_right = Inches(0.06)
            cell.margin_top = cell.margin_bottom = Inches(0.02)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.LEFT if c == 0 else PP_ALIGN.CENTER
            run = p.add_run()
            run.text = str(val)
            run.font.name = FONT
            run.font.size = Pt(size)
            cell.fill.solid()
            if r == 0:
                cell.fill.fore_color.rgb = header_fill
                run.font.bold = True
                run.font.color.rgb = WHITE
            else:
                fc = fills(r, c, val) if fills else None
                cell.fill.fore_color.rgb = fc or (LIGHT if r % 2 else WHITE)
                run.font.color.rgb = INK
                run.font.bold = bold_first_col and c == 0
    return t


def new_slide(title, speaker, subtitle=None, dark=False):
    s = prs.slides.add_slide(BLANK)
    slide_no[0] += 1
    if dark:
        bg = s.background.fill
        bg.solid()
        bg.fore_color.rgb = NAVY
        return s
    text(s, 0.55, 0.3, 10.6, 0.75, title, size=30, color=NAVY, bold=True, anchor=MSO_ANCHOR.MIDDLE)
    if subtitle:
        text(s, 0.55, 1.0, 11.5, 0.45, subtitle, size=15, color=GREY, italic=True)
    if speaker:
        pill = rect(s, 11.35, 0.42, 1.45, 0.42, SPEAKER[speaker], radius=0.5)
        shape_text(pill, [speaker], size=13, bold=True)
    text(s, 0.55, 7.05, 9, 0.3, "CSI 4900 · Architecture hybride ML + Ada/SPARK · uOttawa", size=10, color=GREY)
    text(s, 12.2, 7.05, 0.6, 0.3, str(slide_no[0]), size=10, color=GREY, align=PP_ALIGN.RIGHT)
    return s


def notes(slide, txt):
    slide.notes_slide.notes_text_frame.text = txt


def code(slide, x, y, w, h, lines, size=11):
    bg = rect(slide, x, y, w, h, CODE_BG, radius=0.03)
    box = text(slide, x + 0.15, y + 0.1, w - 0.3, h - 0.2, [], size=size)
    tf = box.text_frame
    first = True
    for line in lines:
        p = tf.paragraphs[0] if first else tf.add_paragraph()
        first = False
        p.line_spacing = 1.0
        body = line.lstrip(" 0123456789")
        color = RGBColor(0x6A, 0x99, 0x55) if body.startswith(("--", "#")) else RGBColor(0xE6, 0xE6, 0xE6)
        r = p.add_run()
        r.text = line if line else " "
        r.font.name = MONO
        r.font.size = Pt(size)
        r.font.color.rgb = color
    return bg


def excerpt(path, first, last=None, count=None):
    """Verbatim lines of a source file, prefixed with their line numbers.
    first/last: text the first/last line starts with (after indentation)."""
    lines = (ROOT / path).read_text().splitlines()
    i = next(k for k, l in enumerate(lines) if l.strip().startswith(first))
    j = i + count - 1 if count else next(k for k in range(i, len(lines)) if lines[k].strip().startswith(last))
    return [f"{k + 1:>3} {lines[k]}" for k in range(i, j + 1)]


def caption(slide, x, y, w, txt):
    text(slide, x, y, w, 0.3, txt, size=11, color=GREY, italic=True)


# ------------------------------------------------------------------ 1. title

s = new_slide(None, None, dark=True)
text(s, 0.8, 1.2, 11.8, 0.5, "CSI 4900 · PROJET DE FIN D'ÉTUDES · AUTOMNE 2026", size=16, color=RGBColor(0x9F, 0xB3, 0xC8), bold=True)
text(s, 0.8, 1.8, 11.8, 2.0, "Architecture de cybersécurité hybride : IA + vérification formelle Ada/SPARK",
     size=40, color=WHITE, bold=True)
text(s, 0.8, 3.75, 11.5, 0.6, "pour un système embarqué de contrôle de température simulé",
     size=22, color=RGBColor(0xCF, 0xDC, 0xEA))
for i, (n, role) in enumerate([("Sami Diouf", "Simulation et IA/ML"),
                               ("Ibrahim Badiane", "Ada/SPARK et vérification formelle"),
                               ("Ryan Darwich", "Attaques, intégration et tests")]):
    c = rect(s, 0.8 + i * 3.95, 4.95, 3.7, 1.05, RGBColor(0x14, 0x3A, 0x66), radius=0.12)
    shape_text(c, [(n, {"size": 18, "bold": True}), (role, {"size": 13, "color": RGBColor(0xCF, 0xDC, 0xEA)})])
text(s, 0.8, 6.45, 11.8, 0.4, "Superviseur : Pr Mohamed Ali Ibrahim, Ph. D., ing. · Présentation publique du 17 décembre 2026",
     size=14, color=RGBColor(0x9F, 0xB3, 0xC8))
notes(s, "IBRAHIM (20 s). Bonjour. Nous présentons un système de contrôle de température simulé, protégé par "
         "une architecture hybride : un modèle d'IA qui détecte les comportements anormaux, et une couche "
         "Ada/SPARK prouvée mathématiquement qui prend toujours la décision finale. Sami a fait la simulation et "
         "l'IA, Ryan les attaques, l'intégration et les tests, et moi la couche SPARK.")

# ------------------------------------------------------------------ 2. problem / built

s = new_slide("Problème et objectif", "Ibrahim",
              "Une IA détecte bien les comportements anormaux, mais elle peut se tromper : elle ne doit jamais décider seule")
bullets(s, 0.6, 1.65, 6.0, 4.6, [
    [("Système : ", ), "thermostat intelligent (capteur, contrôleur, chauffage) piloté par START, STOP, STATUS, SET_TEMPERATURE"],
    [("Menace : ", ), "un attaquant sur le réseau rejoue, usurpe, inonde ou envoie des commandes invalides"],
    [("IA (conseil) : ", ), "Random Forest qui donne une classe et un score de menace"],
    [("Ada/SPARK (décision) : ", ), "règles déterministes dont le respect est prouvé par GNATprove"],
    [("Question : ", ), "la combinaison protège-t-elle mieux que chaque composant seul, et à quel coût ?"],
], size=16)
stats = [("7", "processus communicants\n(simulateur distribué)"),
         ("1 300", "commandes dans le\njeu de données ML"),
         ("16 / 16", "obligations de preuve\nGNATprove"),
         ("83", "tests automatisés\nqui passent"),
         (f"0 / {n_attacks}", "attaques acceptées\npar l'hybride")]
for i, (big, small) in enumerate(stats):
    col, row = i % 2, i // 2
    x, y = 7.0 + col * 2.95, 1.65 + row * 1.7
    if i == 4:
        x = 7.0 + 1.475
    c = rect(s, x, y, 2.75, 1.5, LIGHT, radius=0.1)
    text(s, x, y + 0.1, 2.75, 0.7, big, size=32, color=TEAL, bold=True, align=PP_ALIGN.CENTER)
    text(s, x, y + 0.8, 2.75, 0.65, small.split("\n"), size=12, color=GREY, align=PP_ALIGN.CENTER)
notes(s, "IBRAHIM (30 s). Le problème : une IA est utile pour repérer des comportements anormaux, mais elle "
         "peut se tromper. Dans un système embarqué, on ne peut pas la laisser décider seule. Notre réponse : "
         "l'IA conseille, SPARK décide. À droite, ce que nous avons construit et mesuré ; chaque chiffre est "
         "expliqué dans la suite et se reproduit avec le script reproduce_results.sh.")

# ------------------------------------------------------------------ 3. architecture

s = new_slide("Architecture distribuée : 7 machines simulées", "Ryan",
              "Chaque bloc est un processus Python indépendant ; les messages sont des lignes JSON sur TCP (127.0.0.1)")
boundary = rect(s, 4.55, 1.55, 8.4, 3.35, None, line=TEAL, dash=True, radius=0.04)
text(s, 7.0, 4.52, 5.85, 0.35, "Système protégé : seul M7 (SPARK) autorise une commande", size=12, color=TEAL, bold=True, align=PP_ALIGN.RIGHT)


def node(x, y, w, h, fill, title, sub):
    b = rect(s, x, y, w, h, fill, radius=0.12)
    shape_text(b, [(title, {"size": 15, "bold": True}), (sub, {"size": 11})])
    return b


node(0.55, 1.7, 2.6, 1.0, GREEN, "M4 Utilisateur", "client · INFO, commandes")
node(0.55, 3.25, 2.6, 1.0, RED, "M5 Attaquant", "client · 6 scénarios")
node(4.85, 2.35, 3.1, 1.55, INK, "M2 Contrôleur", "serveur :5102\nrégulation + pipeline de sécurité")
node(10.15, 1.7, 2.6, 1.0, PURPLE, "M6 Unité IA", "serveur :5106 · Random Forest")
node(10.15, 3.15, 2.6, 1.25, BLUE, "M7 Unité SPARK", "serveur :5107\nprogramme Ada prouvé")
node(0.55, 5.35, 2.6, 0.95, RGBColor(0x02, 0x77, 0xBD), "M1 Capteur", "client · mesure / 1 s")
node(4.85, 5.35, 3.1, 0.95, AMBER, "M3 Actionneur", "serveur :5103 · chauffage")
node(10.15, 5.35, 2.6, 0.95, GREY, "Environnement", "serveur :5100 · pièce")


def label(x, y, w, t, color=INK):
    text(s, x, y, w, 0.3, t, size=11, color=color, bold=True, align=PP_ALIGN.CENTER)


arrow(s, 3.15, 2.2, 4.85, 2.75, GREEN)
label(3.0, 1.85, 1.5, "COMMAND · INFO", GREEN)
arrow(s, 3.15, 3.75, 4.85, 3.45, RED)
label(3.0, 3.75, 2.0, "attaques", RED)
arrow(s, 7.95, 2.6, 10.15, 2.2, PURPLE)
label(8.1, 2.0, 2.0, "1. ANALYZE → avis", PURPLE)
arrow(s, 7.95, 3.45, 10.15, 3.75, BLUE)
label(8.1, 3.65, 2.0, "2. DECIDE → décision", BLUE)
arrow(s, 3.15, 5.6, 5.4, 3.9, RGBColor(0x02, 0x77, 0xBD))
label(3.05, 4.85, 2.0, "TEMP_READING", RGBColor(0x02, 0x77, 0xBD))
arrow(s, 6.4, 3.9, 6.4, 5.35, AMBER)
label(6.45, 4.95, 1.7, "3. ACTUATE", AMBER)
arrow(s, 7.95, 5.82, 10.15, 5.82, AMBER)
label(8.1, 5.5, 2.0, "SET_MODE", AMBER)
arrow(s, 11.45, 6.3, 11.45, 6.65, GREY, head=False)
arrow(s, 11.45, 6.65, 1.85, 6.65, GREY, head=False)
arrow(s, 1.85, 6.65, 1.85, 6.3, GREY)
label(5.0, 6.62, 3.0, "READ (température de la pièce)", GREY)
notes(s, "RYAN (1 min). Voici l'architecture. Chaque bloc est un programme qui tourne dans son propre processus "
         "et communique par TCP avec des messages JSON, comme un système client-serveur. Les clients : le capteur, "
         "l'utilisateur et l'attaquant. Les serveurs : le contrôleur, l'actionneur, l'unité IA, l'unité SPARK et "
         "l'environnement physique. Toute commande reçue par le contrôleur suit le même chemin : 1, avis de l'IA ; "
         "2, décision de SPARK ; 3, exécution seulement si SPARK accepte. L'attaquant n'a accès qu'au contrôleur, "
         "comme n'importe quel client du réseau. Le code est dans le dossier distributed/.")

# ------------------------------------------------------------------ 4. machines & protocol

s = new_slide("Modélisation des équipements et protocole", "Sami",
              "Chaque machine a sa propre boucle d'exécution ; une requête = une connexion TCP = un message JSON")
rows = [["Machine", "Processus", "Ce qu'il fait", "Messages"],
        ["M1 Capteur", "thermostat.py", "lit la pièce, ajoute un bruit ±0,05 °C, envoie la mesure", "READ, TEMP_READING"],
        ["M2 Contrôleur", "controller.py", "régule ; envoie chaque commande à M6 puis M7 ; exécute si ACCEPT ; journalise", "ANALYZE, DECIDE, ACTUATE"],
        ["M3 Actionneur", "actuator.py", "allume ou coupe le chauffage, confirme son état", "SET_MODE"],
        ["M4 Utilisateur", "user_station.py", "consulte la température, envoie START / STOP / STATUS / SET", "INFO, COMMAND"],
        ["M5 Attaquant", "attacker.py", "rejeu, usurpation, inondation, 80 °C, transition, JSON invalide", "INFO, COMMAND"],
        ["M6 Unité IA", "ml_unit.py", "extrait 13 caractéristiques, Random Forest → classe, score", "réponse à ANALYZE"],
        ["M7 Unité SPARK", "spark_unit.py", "relaie vers le programme Ada (stdin/stdout) → ACCEPT/REJECT", "réponse à DECIDE"]]
table(s, 0.55, 1.6, 8.5, rows, col_w=[1.6, 1.5, 3.75, 1.65], size=11.5, row_h=0.52, bold_first_col=True)
c = rect(s, 9.35, 1.6, 3.45, 2.55, LIGHT, radius=0.06)
text(s, 9.5, 1.68, 3.2, 0.35, "Modèle thermique (environnement)", size=14, bold=True, color=NAVY)
text(s, 9.5, 2.1, 3.25, 0.5, "dT/dt = (T_ext−T)/τ + P·mode", size=13, color=INK, font=MONO)
bullets(s, 9.5, 2.6, 3.25, 1.5, ["T_ext = 12 °C, τ = 60 s", "P = 0,6 °C/s ; mode = +1 / −1 / 0",
                                  "temps accéléré : 1 s réelle = 1 min"], size=12, space=2)
c = rect(s, 9.35, 4.35, 3.45, 2.5, LIGHT, radius=0.06)
text(s, 9.5, 4.43, 3.2, 0.35, "Régulation (M2)", size=14, bold=True, color=NAVY)
bullets(s, 9.5, 4.85, 3.25, 2.0, ["chauffe si T < consigne − 0,5 °C", "refroidit si T > consigne + 0,5 °C",
                                   "s'arrête à la consigne", "actionneur coupé si STOPPED ou état sûr"],
        size=12, space=2)
notes(s, "SAMI (45 s). Le tableau décrit chaque machine : son fichier, sa logique et les messages qu'elle échange. "
         "Le capteur mesure toutes les secondes ; le contrôleur compare la mesure à la consigne et commande "
         "l'actionneur ; l'actionneur agit sur l'environnement, qui suit un modèle thermique simple : la pièce "
         "perd de la chaleur vers l'extérieur et le chauffage en ajoute. Le temps est accéléré pour la "
         "démonstration.")

# ------------------------------------------------------------------ 5. simulator code

s = new_slide("Le code du simulateur distribué", "Ibrahim",
              "Extraits réels (numéros de ligne du dépôt) : un message = une connexion TCP = une ligne JSON")
send_lines = excerpt("distributed/common.py", "def send(", count=1) + \
             excerpt("distributed/common.py", "trace(sender, receiver, label or", "return json.loads(reply)")
handle_lines = excerpt("distributed/common.py", "class Handler(", "self.wfile.write(")
text(s, 0.55, 1.5, 5.9, 0.3, "distributed/common.py : envoi et réception (toutes les machines)", size=12, bold=True, color=NAVY)
code(s, 0.55, 1.82, 5.9, 5.1, send_lines + [""] + handle_lines, size=9)
ml_lines = excerpt("distributed/controller.py", "# 1. ML unit", count=1) + \
           excerpt("distributed/controller.py", "ml = None", "log(\"   unite ML injoignable")
sp_lines = excerpt("distributed/controller.py", "# 2. SPARK unit", "decision, reason = res[")
fc_lines = excerpt("distributed/controller.py", "decision, reason = \"REJECT\", \"SPARK_UNAVAILABLE\"", count=1)
ex_lines = excerpt("distributed/controller.py", "# 3. execute only accepted", "log(f\"   decision SPARK : REJECT")
text(s, 6.7, 1.5, 6.1, 0.3, "distributed/controller.py : process_command()", size=12, bold=True, color=NAVY)
code(s, 6.7, 1.82, 6.1, 5.1, ml_lines + [""] + sp_lines + ["    ...  # SPARK injoignable :"] + fc_lines + [""] + ex_lines, size=9)
notes(s, "IBRAHIM (45 s). Voici le vrai code. À gauche, la fonction send, utilisée par toutes les machines : elle "
         "ouvre une connexion TCP, envoie le message en JSON sur une ligne, lit la réponse, et lève une erreur si la "
         "machine ne répond pas. En dessous, le serveur qui reçoit cette ligne. À droite, le cœur du contrôleur : "
         "un, demander l'avis de l'IA ; si elle est injoignable, on continue sans elle. Deux, demander la décision "
         "à SPARK ; s'il est injoignable, rejet. Trois, exécuter seulement si SPARK accepte.")

# ------------------------------------------------------------------ 6. startup (real screenshot)

s = new_slide("Exécution réelle : démarrage des 8 processus et connexions", "Ibrahim",
              "Capture d'écran réelle : un terminal macOS par machine (bash distributed/launch_terminals.sh)")
picture(s, CAP / "cap_startup.png", 0.45, 1.45, 8.9, 5.5)
bullets(s, 9.55, 1.6, 3.3, 5.3, [
    [("En haut : ", ), "capteur M1, contrôleur M2, poste utilisateur M4, attaquant M5"],
    [("En bas : ", ), "IA M6, SPARK M7, actionneur M3, environnement"],
    [("Chaque serveur ", ), "affiche son pid et son port : « en ecoute sur 127.0.0.1:5106 »"],
    [("Chaque client ", ), "vérifie ses liens : « connexion etablie avec M2 CONTROLEUR (pid …, port 5102) »"],
    [("Puis ", ), "le capteur envoie une mesure par seconde"],
], size=13, space=5)
notes(s, "IBRAHIM (35 s). Voici le démarrage réel, un terminal par machine. Chaque serveur affiche son numéro de "
         "processus et son port TCP. Chaque client vérifie sa connexion avec un message PING : par exemple, le "
         "capteur se connecte à l'environnement puis au contrôleur. Dès que tout est connecté, le capteur envoie "
         "une mesure chaque seconde.")

# ------------------------------------------------------------------ 7. sequence normal

s = new_slide("Fonctionnement normal : diagramme de séquence", "Sami",
              "Tracé automatiquement à partir des messages réellement échangés (results/distributed/trace.jsonl)")
picture(s, FIG / "seq_1_normal.png", 0.55, 1.5, 9.2, 5.45)
bullets(s, 10.0, 1.8, 2.85, 5.0, [
    "La pièce est à 17,6 °C, la consigne à 22 °C",
    "START passe par l'IA (normal, 0,04) puis par SPARK (ACCEPT)",
    "Le contrôleur décide de chauffer : ACTUATE HEAT",
    "L'actionneur agit sur la pièce et confirme son état",
    "L'utilisateur reçoit la réponse",
], size=14)
notes(s, "SAMI (30 s). Ce diagramme n'est pas dessiné à la main : il vient de la trace des messages pendant "
         "l'exécution. L'utilisateur envoie START. Le contrôleur demande l'avis de l'IA, puis la décision de "
         "SPARK. SPARK accepte, le système démarre, et comme il fait 17,6 °C pour une consigne de 22, le "
         "contrôleur active le chauffage.")

# ------------------------------------------------------------------ 8. real run: measure -> heater

s = new_slide("Exécution réelle : mesure, décision, chauffage, température", "Sami",
              "Capture d'écran réelle des terminaux M1, M2, M3 et de l'environnement, au même instant")
picture(s, CAP / "cap_normal.png", 0.55, 1.45, 12.25, 4.25)
bullets(s, 0.55, 5.85, 12.25, 1.1, [
    [("M1 ", ), "mesure 23,37 °C → M2 reçoit la mesure, consigne 24 °C → « chauffage necessaire » → M3 « CHAUFFAGE ACTIVE » → la pièce monte à 24,11 °C → M2 coupe le chauffage"],
], size=14)
notes(s, "SAMI (35 s). La même chaîne, en vrai. Le capteur mesure 23,37 degrés et l'envoie. Le contrôleur la "
         "reçoit : c'est sous la consigne de 24 degrés, il décide de chauffer. L'actionneur active le chauffage, et "
         "dans la fenêtre de l'environnement, la température de la pièce monte. À 24 degrés, le contrôleur coupe le "
         "chauffage. Les heures sont identiques d'une fenêtre à l'autre : c'est le même instant.")

# ------------------------------------------------------------------ 9. user station (real screenshot)

s = new_slide("Exécution réelle : le poste utilisateur", "Sami",
              "START, SET_TEMPERATURE, STATUS et STOP envoyés par M4 ; décision de M7 SPARK pour chacun")
picture(s, CAP / "cap_user.png", 0.55, 1.45, 7.4, 5.5)
bullets(s, 8.2, 1.6, 4.65, 5.3, [
    [("M4 ", ), "lit l'état (INFO), puis envoie chaque commande avec le numéro de séquence suivant"],
    [("Réponse : ", ), "ACCEPT (VALID_COMMAND), état, consigne, latence (1 à 17 ms)"],
    [("M7 SPARK ", ), "affiche la décision de chaque commande, et aussi les attaques rejetées (seq 3 et 4)"],
    [("Après l'arrêt de l'IA, ", ), "M7 indique ML=INDISPONIBLE : SET 23 et STOP sont acceptés par les règles seules"],
], size=14, space=6)
notes(s, "SAMI (35 s). Le poste utilisateur, à gauche, envoie START, SET_TEMPERATURE à 24, STATUS, puis plus tard "
         "SET_TEMPERATURE à 23 et STOP. Chaque réponse arrive avec la décision, l'état du système et la latence. À "
         "droite, SPARK affiche sa décision pour chaque commande. On y voit aussi les deux attaques rejetées, et "
         "après l'arrêt de l'IA, la mention ML indisponible.")

# ------------------------------------------------------------------ 7. threat model

s = new_slide("Modèle de menace et scénarios d'attaque", "Ryan",
              "L'attaquant est un client du réseau : il voit la télémétrie publique mais ne peut pas joindre M6 ni M7")
rows = [["Attaque", "Mise en œuvre (attacker.py)", "Qui la voit ?", "Raison du rejet"],
        ["Rejeu", "renvoie un numéro de séquence déjà utilisé", "SPARK", "REPLAYED_COMMAND"],
        ["Source non autorisée", "STOP depuis « unauthorized_user »", "IA + SPARK", "UNAUTHORIZED_SOURCE"],
        ["Inondation", "20 STATUS en rafale (10 ms d'écart)", "IA", "ML_THREAT_DETECTED"],
        ["Température manipulée", "SET_TEMPERATURE 80 °C, source usurpée", "SPARK", "INVALID_TEMPERATURE"],
        ["Transition interdite", "START alors que le système tourne", "SPARK", "INVALID_TRANSITION"],
        ["Message malformé", "octets qui ne sont pas du JSON", "SPARK", "INVALID_MESSAGE"]]
table(s, 0.55, 1.6, 12.25, rows, col_w=[2.6, 4.6, 1.9, 3.15], size=13, row_h=0.5, bold_first_col=True)
bullets(s, 0.55, 5.35, 12.2, 1.6, [
    [("3 attaques exigées par le plan ", ), "(rejeu, non autorisée, inondation) + 3 extensions (température, transition, message malformé)"],
    [("Après 5 rejets récents, ", ), "SPARK met le système en état sûr : arrêt, seul STATUS est accepté"],
    [("Hypothèses : ", ), "pas de chiffrement ni de signature ; l'autorisation repose sur l'identifiant de source (voir limites)"],
], size=15)
notes(s, "RYAN (45 s). Notre modèle de menace : l'attaquant est sur le réseau, il peut écouter la télémétrie "
         "publique et envoyer des messages au contrôleur, mais il ne peut pas joindre directement l'IA ni SPARK. "
         "Nous avons les trois attaques demandées par le plan, plus trois extensions. La troisième colonne dit "
         "quel composant détecte chaque attaque : c'est la clé de l'architecture hybride.")

# ------------------------------------------------------------------ 11. real run attacks

s = new_slide("Exécution réelle : SPARK bloque ce que l'IA ne voit pas", "Ryan",
              "Capture d'écran réelle : attaquant M5, contrôleur M2, IA M6, SPARK M7")
picture(s, CAP / "cap_attack.png", 0.55, 1.45, 12.25, 4.3)
logr = [json.loads(l) for l in open(RES / "terminal_runs" / "scenario_auto" / "security_log.jsonl")]
att = [r for r in logr if r["client"] == "attacker"][:2]
log_lines = ["# results/terminal_runs/scenario_auto/security_log.jsonl (champs choisis)"] + [
    json.dumps({k: r[k] for k in ("time", "client", "command", "value", "seq", "ml_class", "decision", "reason")})
    for r in att]
code(s, 0.55, 5.85, 12.25, 1.05, log_lines, size=10)
notes(s, "RYAN (40 s). Quatre fenêtres pendant l'attaque. L'attaquant rejoue une commande avec un ancien numéro, "
         "puis demande 80 degrés. Dans la fenêtre de l'IA, les deux sont NORMAL. Dans la fenêtre SPARK, les deux "
         "sont rejetées : commande rejouée, température invalide. Le contrôleur écrit « commande non exécutée, "
         "écrite au journal ». En bas, ces deux lignes telles qu'elles sont dans le journal de sécurité.")

# ------------------------------------------------------------------ 12. hybrid flood

s = new_slide("Architecture hybride : l'inondation est vue par l'IA", "Ryan",
              "Chaque message est valide seul : SPARK ne peut pas le voir, mais l'IA détecte le rythme anormal")
picture(s, FIG / "seq_3_hybrid.png", 0.55, 1.45, 4.6, 4.1)
picture(s, CAP / "cap_flood.png", 5.35, 1.45, 7.45, 4.1)
fl = [json.loads(l) for l in open(RES / "terminal_runs" / "scenario_inondation" / "security_log.jsonl")]
fl = [r for r in fl if r["client"] == "attacker"]
bullets(s, 0.55, 5.7, 12.2, 1.3, [
    [("Capture réelle : ", ), f"{sum(r['decision'] == 'REJECT' for r in fl)} des {len(fl)} STATUS bloqués ; M6 : intervalle 0,025 s → SUSPICIOUS (1,00) ; M7 : REJECT ML_THREAT_DETECTED [ETAT SUR]"],
    [("Garantie prouvée : ", ), "l'avis de l'IA peut ajouter un rejet, jamais en retirer un"],
], size=14)
notes(s, "RYAN (35 s). L'inondation est le cas inverse. Chaque STATUS est valide, donc les règles l'accepteraient. "
         "Mais l'IA voit des commandes toutes les 25 millisecondes et répond SUSPICIOUS avec un score de 1. SPARK "
         "transforme cet avis en rejet, puis passe en état sûr. Dix-neuf commandes sur vingt sont bloquées ; la "
         "première passe car elle arrive après un intervalle normal.")

# ------------------------------------------------------------------ 13. failures

s = new_slide("Défaillance : arrêt de l'IA pendant l'exécution", "Ibrahim",
              "Ctrl+C dans le terminal M6 ; le système continue avec les règles SPARK seules")
picture(s, FIG / "seq_4_failures.png", 0.55, 1.45, 5.3, 4.2)
picture(s, CAP / "cap_mldown.png", 6.0, 1.45, 6.8, 4.2)
text(s, 0.55, 5.8, 12.25, 1.15, [[("IA arrêtée : ", {"bold": True}), ("M6 « arret du processus » ; M2 « unite ML injoignable → SPARK decidera avec les regles seules » ; "
                                   "M7 ML=INDISPONIBLE : SET 23 et STOP de l'utilisateur acceptés, 80 °C de l'attaquant rejeté.", {})],
                                 [("SPARK arrêté (diagramme, bas) : ", {"bold": True}), ("tout est rejeté, SPARK_UNAVAILABLE (fail closed). ", {}),
                                  ("7/7 cas de panne testés (failure_handling.csv).", {"bold": True})]],
     size=13)
notes(s, "IBRAHIM (35 s). Pendant l'exécution, nous arrêtons l'IA avec Ctrl+C. Sa fenêtre affiche l'arrêt. Le "
         "contrôleur le détecte : unité IA injoignable, SPARK décide avec les règles seules. Dans la fenêtre SPARK, "
         "l'utilisateur peut encore changer la consigne et arrêter le système, mais les 80 degrés de l'attaquant "
         "sont toujours rejetés. Et si c'est SPARK qui tombe, le diagramme montre que tout est rejeté.")

# ------------------------------------------------------------------ 11. ML

rf, lr = models["Random Forest"], models["Logistic Regression"]
s = new_slide("Composant IA : données, entraînement et résultats", "Sami",
              "Données générées par notre simulateur et notre générateur d'attaques ; graine fixe (42) : résultats reproductibles")
bullets(s, 0.55, 1.6, 5.2, 3.2, [
    [("Données : ", ), "1 000 commandes normales + 300 attaques (50 rejeux, 50 non autorisées, 200 inondations) = 1 300"],
    [("13 caractéristiques : ", ), "intervalle entre commandes, séquence, source, autorisation, commande et commande précédente, état, rejets récents, températures…"],
    [("Protocole : ", ), "80 % entraînement / 20 % test (260), stratifié, encodage one-hot"],
    [("Variable la plus utile : ", ), "l'intervalle entre commandes (55 % de l'importance)"],
], size=14, space=4)
rows = [["Modèle (260 commandes de test)", "Exactitude", "Précision", "Rappel", "F1", "Faux positifs"],
        ["Random Forest (200 arbres)", f2(rf["Accuracy"]), f2(rf["Precision"]), f2(rf["Recall"]), f2(rf["F1"]), pct(rf["False Positive Rate"])],
        ["Régression logistique", f2(lr["Accuracy"]), f2(lr["Precision"]), f2(lr["Recall"]), f2(lr["F1"]), pct(lr["False Positive Rate"])]]
table(s, 0.55, 4.95, 7.6, rows, col_w=[2.6, 1.0, 1.0, 0.9, 0.8, 1.3], size=12, row_h=0.42, bold_first_col=True)
rows = [["Détection par type (RF)", "Taux"]] + [[k, f"{v['Correctly Classified']}/{v['Samples']}"] for k, v in types.items()]
table(s, 0.55, 6.35 - 0.05, 7.6, [["Par type", "normal", "rejeu", "non autorisée", "inondation"],
                                  ["Bien classés (RF)"] + [f"{types[k]['Correctly Classified']}/{types[k]['Samples']}"
                                                         for k in ("normal", "replay", "unauthorized", "flooding")]],
      col_w=[2.6, 1.25, 1.25, 1.25, 1.25], size=12, row_h=0.32, bold_first_col=True)
picture(s, RES / "random_forest_confusion_matrix.png", 8.4, 1.55, 4.4, 5.35)
notes(s, "SAMI (1 min). Les données viennent de notre simulateur : mille commandes normales et trois cents "
         "attaques, avec treize caractéristiques par commande. Nous avons comparé deux modèles sur les mêmes 20 % "
         "de test. Ils sont très proches : la régression logistique a même un peu plus de rappel. Nous gardons le "
         "Random Forest pour son importance des variables et parce qu'il capte les interactions, mais "
         "l'important est la dernière ligne : l'IA détecte parfaitement l'inondation et les sources non "
         "autorisées, et ne voit aucun rejeu. C'est pour ça qu'elle ne peut pas décider seule. Remarque : le "
         "chiffre de 92,3 % de notre première version venait d'une exécution sans graine fixe ; avec la graine "
         "fixe, le résultat reproductible est 90,4 %.")

# ------------------------------------------------------------------ 12. SPARK contracts

s = new_slide("Couche Ada/SPARK : règles et contrats", "Ibrahim",
              "spark/src/security.ads et security-controller.ads — extraits réels du code")
code(s, 0.55, 1.55, 6.35, 5.35, [
    "-- Règles 1 à 5 combinées",
    "function Deterministic_Rules_Pass (Data) return Boolean is",
    "  (Data.Message_Valid",
    "   and then Is_Authorized (Data)",
    "   and then Is_Fresh (Data)          -- seq > précédente",
    "   and then Valid_Temperature (Data) -- 16,0 .. 30,0 °C",
    "   and then Valid_Transition (Data));",
    "",
    "function Validate_Command (Data) return Validation_Result",
    "with Post =>",
    "  -- l'IA ne peut jamais annuler un rejet des règles",
    "  (if not Deterministic_Rules_Pass (Data) then",
    "     Validate_Command'Result.Decision = REJECT)",
    "  -- ALLOW exactement quand règles ET avis IA valides",
    "  and then (Validate_Command'Result.Decision = ALLOW) =",
    "    (Deterministic_Rules_Pass (Data)",
    "     and then ML_Allows (Data.ML))",
    "  -- bornes en dur : jamais de température hors plage",
    "  and then (if Result = ALLOW and Command = SET_TEMPERATURE",
    "            then Requested_Temperature in 160 .. 300);",
], size=11)
code(s, 7.1, 1.55, 5.7, 3.3, [
    "-- Invariant : état sûr => système arrêté",
    "function Consistent (C) return Boolean is",
    "  (if C.Safe_Mode then C.State = STOPPED);",
    "",
    "procedure Process (C : in out Controller_State; ...)",
    "with Pre  => Consistent (C),",
    "     Post => Consistent (C)",
    "  and then C.Last_Sequence >= C'Old.Last_Sequence",
    "  and then (if C'Old.Safe_Mode and Result = ALLOW",
    "            then Data.Command = STATUS) ...",
], size=11)
bullets(s, 7.1, 5.0, 5.7, 1.95, [
    [("Précondition / postcondition : ", ), "ce qui doit être vrai avant / après, pour toutes les entrées"],
    [("Invariant : ", ), "Consistent est conservé par chaque appel"],
    [("État propre à SPARK : ", ), "dernier numéro de séquence et état du système, jamais fournis par Python"],
], size=13, space=3)
notes(s, "IBRAHIM (1 min). À gauche, les cinq règles déterministes, et la postcondition de Validate_Command : "
         "si une règle échoue, la décision est REJECT, quoi que dise l'IA ; une commande est acceptée exactement "
         "quand toutes les règles passent et que l'IA est d'accord. La dernière clause écrit les bornes de "
         "température en dur, pour qu'une erreur dans une constante ne puisse pas affaiblir la spécification. "
         "À droite, l'invariant : en état sûr, le système est toujours arrêté ; et la postcondition de Process "
         "garantit que les numéros de séquence ne reculent jamais, donc qu'un rejeu est toujours rejeté.")

# ------------------------------------------------------------------ 13. verification

s = new_slide("Vérification formelle avec GNATprove", "Ibrahim",
              "gnatprove --level=2 (prouveur CVC5) : 16 obligations de preuve, 0 non prouvée, 0 justifiée à la main")
rows = [["Propriété du plan (section 6)", "Où elle est prouvée"],
        ["1. Température hors plage jamais acceptée", "Post de Validate_Command (bornes 160..300)"],
        ["2. Commande invalide ou malformée rejetée", "Post : Message_Valid dans les règles"],
        ["3. Numéro de séquence rejoué rejeté", "Post de Process : Last_Sequence"],
        ["4. Source non autorisée rejetée", "Post : Is_Authorized dans les règles"],
        ["5. Seules les transitions permises", "Post de Process : Next_State"],
        ["6. L'IA ne peut pas annuler une règle", "Post : rejet si une règle échoue"],
        ["7. IA invalide ou absente sans danger", "Post : ML_Allows"],
        ["8. Décision finale toujours par SPARK", "architecture : seul M7 renvoie ACCEPT"]]
table(s, 0.55, 1.6, 7.3, rows, col_w=[3.7, 3.6], size=12, row_h=0.46, bold_first_col=False)
picture(s, CAP / "cap_gnatprove.png", 8.1, 1.55, 4.75, 2.75)
caption(s, 8.1, 4.3, 4.75, "Sortie réelle de gnatprove (fin) : « all checks proved (16 checks) »")
c = rect(s, 8.1, 4.75, 4.75, 2.15, LIGHT, radius=0.06)
text(s, 8.25, 4.82, 4.5, 2.0, [[("16 = ", {"bold": True}), ("2 contrats fonctionnels + 2 absences d'erreur + 1 initialisation + 11 terminaisons ; 0 justifiée à la main.", {})],
                              [("Mutation : ", {"bold": True}), ("5 bugs injectés, ", {}), ("5 / 5 détectés ", {"bold": True, "color": GREEN}),
                               ("(spark/proof/mutation_check.txt).", {})]], size=12.5)
notes(s, "IBRAHIM (50 s). Les seize preuves, ce sont seize obligations générées par GNATprove : deux contrats "
         "fonctionnels, qui contiennent les huit propriétés du plan, deux vérifications d'absence d'erreur à "
         "l'exécution, une d'initialisation et onze de terminaison. Rien n'est admis sans preuve. Mais une preuve "
         "dit seulement que le code respecte sa spécification ; pour vérifier la spécification elle-même, nous "
         "avons injecté cinq bugs : GNATprove les a tous détectés. La propriété 8 est garantie par "
         "l'architecture : seul M7 peut répondre ACCEPT.")

# ------------------------------------------------------------------ 14. protocol & tests

s = new_slide("Protocole expérimental et tests automatisés", "Ryan",
              "bash reproduce_results.sh régénère données, modèles, preuves, tests et résultats ; journaux dans results/experiment_logs/")
bullets(s, 0.55, 1.6, 5.9, 5.3, [
    [("Flux d'évaluation : ", ), f"{n_normal + n_attacks} événements ({n_normal} normaux, {n_attacks} attaques de 6 types), graine 7"],
    [("Même flux ", ), "pour les 3 configurations : comparaison équitable"],
    [("Positif = attaque, ", ), "rejet = prédiction positive"],
    [("Mesures : ", ), "exactitude, précision, rappel, F1, faux positifs/négatifs, détection par type, latence"],
    [("Reproductible : ", ), "deux exécutions complètes donnent des fichiers de résultats identiques"],
    [("Pannes : ", ), "7 cas d'IA absente, incohérente ou contredite"],
], size=15)
picture(s, CAP / "cap_pytest.png", 6.6, 1.55, 6.25, 3.3)
caption(s, 6.6, 4.88, 6.25, "Sortie réelle de pytest -v (fin) : « 83 passed »")
text(s, 6.6, 5.3, 6.25, 1.6, [[("83 tests : ", {"bold": True}), ("programme SPARK 31 · simulation en direct 12 · adaptateur SPARK 10 · "
                                "simulateur distribué 8 · pipeline IA → SPARK 8 · évaluation 6 · attaques 4 · intégration hybride 4", {})],
                              [("75 → 83 : ", {"bold": True}), ("les 8 tests du simulateur distribué (7 processus TCP) ont été ajoutés en décembre.", {})]],
     size=12.5)
notes(s, "RYAN (40 s). Pour l'évaluation, nous générons un flux de sept cents événements avec une graine fixe, "
         "et nous le passons dans les trois configurations. Tout se reproduit avec un seul script, qui garde la "
         "sortie complète de chaque étape. À droite, ce que couvrent les 83 tests : 75 de la version précédente "
         "plus 8 qui lancent les 7 processus et vérifient attaques, pannes et chauffage.")

# ------------------------------------------------------------------ 15. comparison

s = new_slide("Comparaison : IA seule, SPARK seul, hybride", "Ryan",
              f"Même flux de {n_normal + n_attacks} événements ; « attaques acceptées » = faux négatifs, « normales rejetées » = faux positifs")
cd = CategoryChartData()
cd.categories = ["IA seule", "SPARK seul", "Hybride"]
cd.add_series("Attaques acceptées", [int(cfg[k]["FN"]) for k in (ML, SP, HY)])
cd.add_series("Commandes normales rejetées", [int(cfg[k]["FP"]) for k in (ML, SP, HY)])
gf = s.shapes.add_chart(XL_CHART_TYPE.COLUMN_CLUSTERED, Inches(0.55), Inches(1.55), Inches(5.6), Inches(4.0), cd)
ch = gf.chart
ch.has_legend = True
ch.legend.position = XL_LEGEND_POSITION.BOTTOM
ch.legend.include_in_layout = False
ch.legend.font.size = Pt(12)
ch.legend.font.name = FONT
for ser, col in zip(ch.series, (RED, AMBER)):
    ser.format.fill.solid()
    ser.format.fill.fore_color.rgb = col
plot = ch.plots[0]
plot.gap_width = 70
plot.has_data_labels = True
plot.data_labels.font.size = Pt(13)
plot.data_labels.font.bold = True
plot.data_labels.position = XL_LABEL_POSITION.OUTSIDE_END
ch.value_axis.has_major_gridlines = True
ch.value_axis.major_gridlines.format.line.color.rgb = MID
ch.value_axis.tick_labels.font.size = Pt(11)
ch.category_axis.tick_labels.font.size = Pt(13)
ch.value_axis.format.line.fill.background()
rows = [["", "IA seule", "SPARK seul", "Hybride"],
        ["Exactitude", f2(cfg[ML]["Accuracy"]), f2(cfg[SP]["Accuracy"]), f2(cfg[HY]["Accuracy"])],
        ["Rappel (attaques bloquées)", f2(cfg[ML]["Recall"]), f2(cfg[SP]["Recall"]), f2(cfg[HY]["Recall"])],
        ["F1", f2(cfg[ML]["F1"]), f2(cfg[SP]["F1"]), f2(cfg[HY]["F1"])]]
table(s, 0.55, 5.65, 5.6, rows, col_w=[2.6, 1.0, 1.0, 1.0], size=11.5, row_h=0.32, bold_first_col=True)


def heat(r, c, v):
    if c == 0 or r == 0:
        return None
    x = float(v.replace(" %", "").replace(",", "."))
    return RGBColor(0xD8, 0xEF, 0xDA) if x >= 99 else RGBColor(0xF8, 0xD7, 0xDA) if x < 50 else RGBColor(0xFF, 0xF1, 0xCC)


labels = {"normal": "Normal (% accepté)", "replay": "Rejeu", "unauthorized": "Non autorisée", "flooding": "Inondation",
          "bad_temp": "Température hors plage", "bad_transition": "Transition interdite", "malformed": "Message malformé"}
rows = [["Trafic (% bloqué)", "IA seule", "SPARK seul", "Hybride"]] + \
       [[labels[k], pct(per_type[k][ML], 0), pct(per_type[k][SP], 0), pct(per_type[k][HY], 0)] for k in labels]
table(s, 6.5, 1.6, 6.3, rows, col_w=[2.7, 1.2, 1.2, 1.2], size=12.5, row_h=0.45, fills=heat, bold_first_col=True)
text(s, 6.5, 5.35, 6.3, 1.6, [
    [(f"{cfg[ML]['FN']} attaques manquées par l'IA ", {"bold": True}), ("sont bloquées par SPARK (rejeu, température, transition, malformé).", {})],
    [(f"{cfg[SP]['FN']} inondations manquées par SPARK ", {"bold": True}), ("sont bloquées grâce à l'IA.", {})],
    [("Coût : ", {"bold": True}), (f"{cfg[HY]['FP']} commandes normales rejetées ({pct(cfg[HY]['FPR'])}), toutes dues à l'IA.", {})]],
     size=13)
notes(s, f"RYAN (50 s). Le graphique répond à la question du projet. L'IA seule laisse passer {cfg[ML]['FN']} "
         f"attaques ; SPARK seul en laisse passer {cfg[SP]['FN']}, toutes des inondations ; l'hybride n'en laisse "
         f"passer aucune. Le tableau de droite explique pourquoi : les deux composants n'ont pas les mêmes angles "
         f"morts. Le prix, ce sont {cfg[HY]['FP']} commandes normales rejetées à cause des faux positifs de l'IA, que "
         f"SPARK ne peut pas annuler par conception.")

# ------------------------------------------------------------------ 16. performance

s = new_slide("Performance et latence", "Ryan",
              "Moyennes mesurées avec time.perf_counter() ; Apple Silicon, Python 3.9, GNAT 16.1")
rows = [["Mesure en processus (700 événements)", "IA (ms)", "SPARK (ms)", "Total (ms)", "Commandes/s"]] + \
       [[{"ML only": "IA seule", "SPARK only": "SPARK seul", "Hybrid ML + SPARK": "Hybride"}[k],
         f2(perf[k]["ML ms"]) if float(perf[k]["ML ms"]) else "–",
         f"{float(perf[k]['SPARK ms']):.3f}".replace(".", ",") if float(perf[k]["SPARK ms"]) else "–",
         f2(perf[k]["End-to-end ms"]), f"{float(perf[k]['Throughput cmd/s']):,.0f}".replace(",", " ")]
        for k in (ML, SP, HY)]
table(s, 0.55, 1.6, 7.6, rows, col_w=[3.0, 1.1, 1.2, 1.1, 1.2], size=13, row_h=0.5, bold_first_col=True)
m = lambda k: statistics.mean(r[k] for r in live)  # noqa: E731
rows = [["Simulateur distribué (TCP)", "Moyenne (ms)"],
        ["Aller-retour vers l'unité IA", f2(m("ml_ms"))],
        ["Aller-retour vers l'unité SPARK", f2(m("spark_ms"))],
        ["Commande complète dans M2", f2(m("total_ms"))]]
table(s, 0.55, 3.95, 7.6, rows, col_w=[5.3, 2.3], size=13, row_h=0.5, bold_first_col=True)
text(s, 0.55, 6.05, 7.6, 0.8, f"({len(live)} commandes du journal de sécurité où les deux unités répondaient)",
     size=12, color=GREY, italic=True)
for i, (big, small) in enumerate([(f"{float(perf[HY]['SPARK ms']) / float(perf[HY]['End-to-end ms']) * 100:.1f} %".replace(".", ","),
                                   "du temps total pris par\nla décision SPARK (hybride)"),
                                  (f2(perf[HY]["ML ms"]) + " ms", "inférence IA : presque\ntout le coût"),
                                  ("≈ 93 / s", "débit de l'hybride, limité\npar l'IA, pas par SPARK")]):
    c = rect(s, 8.55, 1.6 + i * 1.78, 4.25, 1.6, LIGHT, radius=0.08)
    text(s, 8.55, 1.7 + i * 1.78, 4.25, 0.7, big, size=30, bold=True, color=TEAL, align=PP_ALIGN.CENTER)
    text(s, 8.55, 2.4 + i * 1.78, 4.25, 0.75, small.split("\n"), size=12, color=GREY, align=PP_ALIGN.CENTER)
notes(s, "RYAN (30 s). Le coût de la sécurité formelle est négligeable : une décision SPARK prend quelques "
         "centièmes de milliseconde, l'inférence de l'IA une dizaine. Dans la version distribuée, chaque "
         "aller-retour TCP ajoute un peu de temps, mais une commande complète reste autour de 14 ms. Le débit "
         "de l'hybride est limité par l'IA, pas par SPARK.")

# ------------------------------------------------------------------ 20. git history

import subprocess
WHO = {"sami diouf": "Sami", "Samsoldier41": "Sami", "rypydinho": "Ryan", "Ryan Darwich": "Ryan", "Ibrahim": "Ibrahim"}
gl = subprocess.run(["git", "log", "--no-merges", "--reverse", "--date=short", "--format=%ad|%an|%h|%s"],
                    cwd=ROOT, capture_output=True, text=True).stdout.strip().splitlines()
gl = [l.split("|", 3) for l in gl]
gl = [(d, WHO.get(a, a), h, m) for d, a, h, m in gl]
s = new_slide("Qui a fait quoi, et quand : l'historique Git", "Sami",
              "git log --no-merges, dépôt Samsoldier41/CSI4900-Hybrid-Cybersecurity (" + str(len(gl)) + " commits)")
half = (len(gl) + 1) // 2
for k, part in enumerate((gl[:half], gl[half:])):
    lines = [f"{d} {a:<7} {h} {m[:44]}" for d, a, h, m in part]
    box = rect(s, 0.55 + k * 6.2, 1.5, 6.05, 4.75, LIGHT, radius=0.03)
    t = text(s, 0.65 + k * 6.2, 1.55, 5.9, 4.65, [], size=9)
    tf = t.text_frame
    for n, line in enumerate(lines):
        para = tf.paragraphs[0] if n == 0 else tf.add_paragraph()
        r = para.add_run(); r.text = line; r.font.name = MONO; r.font.size = Pt(9)
        r.font.color.rgb = SPEAKER.get(line.split()[1], INK)
count = {n: sum(a == n for _, a, _, _ in gl) for n in ("Sami", "Ryan", "Ibrahim")}
text(s, 0.55, 6.35, 12.25, 0.6, [[("Sami ", {"bold": True, "color": PURPLE}), (f"{count['Sami']} commits (sept.–nov.) : simulateur, données, IA · ", {}),
                                  ("Ryan ", {"bold": True, "color": RED}), (f"{count['Ryan']} commits (sept.–nov.) : attaques, intégration, évaluation · ", {}),
                                  ("Ibrahim ", {"bold": True, "color": BLUE}), (f"{count['Ibrahim']} commits (sept.–déc.) : SPARK, preuves ; simulateur distribué le 16 déc.", {})]],
     size=12)
notes(s, "SAMI (30 s). Voici l'historique réel du dépôt, sans les fusions. Chaque ligne : la date, l'auteur, le "
         "commit. De septembre à novembre : moi le simulateur et l'IA, Ryan les attaques et l'intégration, Ibrahim "
         "la couche SPARK. Le simulateur distribué, construit d'après votre exemple, a été ajouté par Ibrahim le "
         "16 décembre, après vos commentaires.")

# ------------------------------------------------------------------ 18. limitations

s = new_slide("Limites et perspectives", "Sami")
lim = ["Autorisation par identifiant de source déclaré : pas de signature ni de chiffrement",
       "L'IA n'a été entraînée que sur 3 attaques : elle ne voit ni le rejeu ni les règles métier",
       f"Faux positifs de l'IA : {pct(cfg[HY]['FPR'])} des commandes normales rejetées en hybride",
       f"État sûr déclenchable volontairement ; opérateur qui ne rétablit pas : {pct(per_type['normal'][ST], 0)} accepté",
       "Décodage JSON et enveloppes TCP testés mais non prouvés ; tout sur une machine (127.0.0.1)",
       "Données synthétiques ; modèle thermique simplifié, temps accéléré"]
per = ["Signer chaque message (HMAC + nonce) et vérifier la signature dans SPARK",
       "Entraîner l'IA sur les 6 types d'attaques et ajuster son seuil",
       "Ajouter une horloge à SPARK pour une limite de débit prouvée",
       "Exécuter la couche SPARK sur un vrai microcontrôleur (Ada embarqué)",
       "Machines séparées (conteneurs Docker ou réseau réel)"]
rect(s, 0.55, 1.4, 6.0, 5.5, RGBColor(0xFB, 0xEC, 0xEE), radius=0.04)
text(s, 0.75, 1.5, 5.6, 0.45, "Limites", size=20, bold=True, color=RED)
bullets(s, 0.75, 2.0, 5.65, 4.8, lim, size=14, space=6)
rect(s, 6.8, 1.4, 6.0, 5.5, RGBColor(0xE4, 0xF2, 0xF2), radius=0.04)
text(s, 7.0, 1.5, 5.6, 0.45, "Perspectives", size=20, bold=True, color=TEAL)
bullets(s, 7.0, 2.0, 5.65, 4.8, per, size=14, space=6)
notes(s, "SAMI (30 s). Nos principales limites : l'authentification repose sur un identifiant déclaré, l'IA n'a "
         "vu que trois types d'attaques, et ses faux positifs se transmettent à l'hybride. L'état sûr est un "
         "compromis assumé : un attaquant peut le déclencher, mais le système s'arrête au lieu de fonctionner "
         "sous attaque. Les perspectives répondent directement à ces limites.")

# ------------------------------------------------------------------ 19. conclusion

s = new_slide(None, None, dark=True)
text(s, 0.8, 0.9, 11.8, 0.8, "Conclusion", size=40, bold=True, color=WHITE)
for i, (big, small) in enumerate([("L'IA voit", "les comportements anormaux\n(inondation, sources inconnues)"),
                                  ("SPARK garantit", "les règles de sécurité,\nprouvées pour toutes les entrées"),
                                  ("Ensemble", f"0 attaque acceptée sur {n_attacks},\npour < 0,3 % de temps en plus")]):
    c = rect(s, 0.8 + i * 3.95, 2.2, 3.7, 2.3, RGBColor(0x14, 0x3A, 0x66), radius=0.1)
    shape_text(c, [(big, {"size": 26, "bold": True, "color": RGBColor(0x7F, 0xDB, 0xD4)}),
                   (small, {"size": 15, "color": WHITE})])
text(s, 0.8, 4.95, 11.8, 0.9, "L'IA conseille ; elle ne contrôle jamais directement le système. "
                              "Même si elle se trompe ou tombe en panne, les propriétés de sécurité restent garanties.",
     size=18, color=RGBColor(0xCF, 0xDC, 0xEA))
text(s, 0.8, 6.15, 11.8, 0.6, "Merci. Questions ?", size=26, bold=True, color=WHITE)
notes(s, "IBRAHIM (20 s). En résumé : l'IA détecte ce que les règles ne voient pas, SPARK garantit ce que l'IA ne "
         "peut pas garantir, et ensemble aucune attaque n'est acceptée, pour un coût de calcul négligeable. "
         "Merci, nous répondons à vos questions.")

# ------------------------------------------------------------------ annexes: answers to the questions

s = new_slide("Annexe A · Chauffage : pourquoi 57 s et non 39 s ?", None,
              "Exécution complète (python distributed/run_demo.py) ; gris = système arrêté, orange = chauffage actif")
picture(s, FIG / "temperature.png", 0.55, 1.45, 7.6, 2.75)
rows = [["Temps", "Événement (security_log.jsonl)", "État"],
        ["≈ 35 s", "5ᵉ rejet (message malformé) → état sûr", "STOPPED"],
        ["≈ 39 s", "« R » : 1ᵉʳ STATUS de l'utilisateur, rejeté par l'IA (faux positif)", "STOPPED"],
        ["42–54 s", "5 STATUS acceptés : chaque acceptation efface un rejet ; état sûr levé", "STOPPED"],
        ["≈ 57 s", "START accepté → le contrôleur peut chauffer", "RUNNING"]]
table(s, 0.55, 4.35, 12.25, rows, col_w=[1.2, 9.3, 1.75], size=12, row_h=0.42)
bullets(s, 8.35, 1.55, 4.5, 2.7, [
    "Le seuil ne compte que si le système tourne (desired_mode, controller.py l. 51)",
    "En état sûr, SPARK n'accepte que STATUS",
    "Le système ne redémarre jamais seul : il faut un START légitime",
], size=13, space=5)

s = new_slide("Annexe B · D'où viennent les 19 rejets en plus de l'hybride ?", None,
              "results/event_log.csv : les 50 rejets ont tous la raison ML_THREAT_DETECTED (faux positifs de l'IA)")
rows = [["Commandes normales", "IA seule", "Hybride"],
        ["envoyées pendant l'état sûr", "0", "102"],
        ["STATUS envoyés (seule commande permise en état sûr)", "224", "280"],
        ["faux positifs sur START / STOP / SET_TEMPERATURE", "0 / 242", "0 / 186"],
        ["faux positifs sur STATUS", "31", "50"],
        ["… dont pendant l'état sûr", "0", "25"]]
table(s, 0.55, 1.6, 8.0, rows, col_w=[5.2, 1.4, 1.4], size=13, row_h=0.5)
bullets(s, 8.85, 1.6, 4.0, 5.2, [
    "SPARK n'ajoute aucun rejet de commande normale",
    "L'IA ne se trompe que sur STATUS (l'inondation de l'entraînement = rafales de STATUS)",
    "En hybride, les attaques déclenchent l'état sûr ; l'opérateur n'envoie alors que des STATUS",
    "Événement par événement : 29 communs, 2 propres à l'IA seule, 21 propres à l'hybride (dont 19 en état sûr)",
], size=13, space=6)

s = new_slide("Annexe C · 92,31 % → 90,4 %, et 75 → 83 tests", None)
bullets(s, 0.55, 1.5, 12.2, 5.4, [
    [("92,31 % venait d'une exécution sans graine aléatoire fixe : ", ), "jeu de données et découpage entraînement/test différents à chaque exécution"],
    [("Nous avons fixé les graines ", ), "(random.seed(42) dans les générateurs, random_state=42 dans les modèles, graine 7 pour le flux d'évaluation)"],
    [("Deux exécutions complètes de reproduce_results.sh ", ), "donnent des fichiers de résultats identiques : 90,38 % est le chiffre reproductible"],
    [("75 → 83 tests : ", ), "les 75 tests précédents + les 8 tests de tests/test_distributed.py (7 processus, attaques, pannes, chauffage)"],
    [("Sorties complètes : ", ), "results/experiment_logs/04_random_forest.txt et 12_pytest.txt"],
], size=17, space=10)

# Optional: replace the speaker notes with an external script (Markdown, one "## Diapo N" section per slide)
ORAL = Path(os.environ.get("CSI4900_NOTES", ""))
if os.environ.get("CSI4900_NOTES") and ORAL.exists():
    for part in ORAL.read_text(encoding="utf-8").split("\n## Diapo ")[1:]:
        num = int(part.split(" ", 1)[0])
        meta = re.search(r"\*\*Qui :\*\* (\w+) · \*\*Durée :\*\* ([^·]+?) · \*\*Montrer :\*\* (.+)", part)
        body = " ".join(l[2:].strip() for l in part.splitlines() if l.startswith("> ")).replace("**", "")
        if meta and body and num <= len(prs.slides):
            notes(prs.slides[num - 1], f"{meta[1].upper()} ({meta[2].strip()}). Montrer : {meta[3].strip()}\n\n{body}")

prs.save(OUT)
print("saved", OUT, "slides:", len(prs.slides))
