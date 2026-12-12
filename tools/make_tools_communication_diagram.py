"""Draw docs/tools-communication.svg + .png.

Separate chart (user request 12 Dec 2026): how the tools talk to
each other and how a finding is caught. Nodes are tools/actors,
arrows are labelled with what passes between them and in which
format/protocol. Solid = exists in code today (export ingest,
rules engine, findings Excel/JSON, document opening, mock AI
triage, workflow state machine). Dashed = planned adapter (TIM
task, Octane REST API, real DekaGPT provider). Green strip =
rules layer. No Kiro/Copilot (build tools only), no workbook
formula box (legacy). Generic icons only, no vendor logos.
Run: python tools/make_tools_communication_diagram.py (Pillow).
"""
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

sys.path.insert(0, str(Path(__file__).resolve().parent))
from make_design_diagram import draw_icon_png, svg_icon, wrap  # noqa: E402

ROOT = Path(__file__).resolve().parent.parent
W, H = 2020, 1340
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
TITLE_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 34)
BOX_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 21)
SMALL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 16)
LABEL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 15)
MEASURE = ImageDraw.Draw(Image.new("RGB", (10, 10)))

BW, BH = 360, 130
COL = [60, 560, 1060, 1560]
RULES_Y, R1, R2, R3 = 92, 330, 640, 950
# x, y, width, height, title, purpose, style, icon
BOXES = [
    (COL[0], RULES_Y, 1860, 92,
     "RULES: DORA + EZB/ECB + ISM + internal -> SE-Prozess "
     "rulebook (~88 pages) -> control catalogue (YAML)",
     "quantitative rules + qualitative template feed the checks below",
     "rules", "book"),
    (COL[0], R1, BW, BH, "Octane",
     "SE-Auftraege live here, ~800/month, documents + closure",
     "normal", "db"),
    (COL[1], R1, BW, BH, "Python rules engine",
     "quantitative check + qualitative signals, deterministic",
     "normal", "check"),
    (COL[2], R1, BW, BH, "Findings store",
     "Auffaelligkeiten Excel + JSON, state machine, loops",
     "normal", "list"),
    (COL[3], R1, BW, BH, "SharePoint -> Outlook -> TIM",
     "board ending, Outlook interim, TIM task planned",
     "planned", "bell"),
    (COL[0], R2, BW, BH, "Document store",
     "real PDF/Word files, opened read-only, inside bank",
     "normal", "doc"),
    (COL[1], R2, BW, BH, "DekaGPT / AI triage",
     "mock provider today, internal model proposed, flag only",
     "planned", "doc"),
    (COL[2], R2, BW, BH, "Human: Kontrolleinheit",
     "reads flags, decides accept or return, owns risk",
     "normal", "person"),
    (COL[3], R2, BW, BH, "Bearbeiter (Fachbereich)",
     "builds/maintains, uploads documents, replies",
     "normal", "envelope"),
    (COL[2], R3, BW, BH, "Closed + evidence pack",
     "only human accept + fresh-data verify, audit trail",
     "normal", "archive"),
    (COL[3], R3, BW, BH, "Escalated",
     "no reply / loop limit, human owner takes over",
     "normal", "warning"),
]
STYLES = {
    "rules": ("#e8f3e8", "#3d6b3d"),
    "normal": ("#eaf1f8", "#35506b"),
    "planned": ("#fff7e6", "#b7791f"),
}
# arrows: (points, label lines, label centre xy, colour)
BLUE, GOLD, GREEN = "#5b7a99", "#b7791f", "#3d6b3d"
ARROWS = [
    # rules catalogue down into the rules engine
    ([(740, RULES_Y + 92), (740, R1)],
     ["catalogue YAML:", "thresholds, doc list"], (535, 258), GREEN),
    # Octane -> engine
    ([(COL[0] + BW, R1 + 45), (COL[1], R1 + 45)],
     ["SE-Auftrag list", "CSV/Excel today", "REST planned"],
     (490, R1 + 45), BLUE),
    # engine -> findings: how it catches, quantitative
    ([(COL[1] + BW, R1 + 45), (COL[2], R1 + 45)],
     ["finding:", "doc missing,", "age, four-eyes"],
     (990, R1 + 45), BLUE),
    # findings -> TIM
    ([(COL[2] + BW, R1 + 45), (COL[3], R1 + 45)],
     ["1 task/finding", "owner + due", "(planned)"],
     (1490, R1 + 45), GOLD),
    # TIM -> Bearbeiter reminder
    ([(COL[3] + BW // 2, R1 + BH), (COL[3] + BW // 2, R2)],
     ["reminder email,", "human approves", "sending"], (1740, 550), GOLD),
    # Bearbeiter reply back to findings (tracked), elbow up
    ([(COL[3] + 60, R2), (COL[3] + 60, 545),
      (COL[2] + BW - 60, 545), (COL[2] + BW - 60, R1 + BH)],
     ["reply tracked: sent/reply dates, message-id"],
     (1430, 530), GOLD),
    # Bearbeiter fix goes into Octane, fresh data re-check loop
    ([(COL[3] + BW, R2 + 90), (1980, R2 + 90), (1980, 285),
      (COL[0] + BW // 2, 285), (COL[0] + BW // 2, R1)],
     ["fix uploaded in Octane -> fresh export/API re-check, "
      "never trust the reply alone"], (1010, 262), GOLD),
    # document store -> DekaGPT
    ([(COL[0] + BW, R2 + 45), (COL[1], R2 + 45)],
     ["document text", "PDF/Word,", "inside bank"],
     (490, R2 + 45), BLUE),
    # engine deterministic signals down to AI triage
    ([(COL[1] + 90, R1 + BH), (COL[1] + 90, R2)],
     ["empty? sections?", "placeholder?"], (650, 550), BLUE),
    # DekaGPT -> human flag
    ([(COL[1] + BW, R2 + 45), (COL[2], R2 + 45)],
     ["flag + evidence", "confidence,", "never pass"],
     (990, R2 + 45), GOLD),
    # human decision back up to findings
    ([(COL[2] + 90, R2), (COL[2] + 90, R1 + BH)],
     ["decision: accept", "or return + reason"], (1150, 550), BLUE),
    # human -> evidence
    ([(COL[2] + BW // 2, R2 + BH), (COL[2] + BW // 2, R3)],
     ["closed + evidence:", "hash, rule version,", "emails, decision"],
     (1240, 862), BLUE),
    # findings/human -> escalated
    ([(COL[3] + BW // 2, R2 + BH), (COL[3] + BW // 2, R3)],
     ["no reply 14 days x2", "or loop limit"], (1740, 862), GOLD),
]
FOOTER = ("Solid = in code today.  Dashed = planned adapter "
          "(TIM task, real DekaGPT provider, Octane REST API).  "
          "Human decides, never blind-close, AI never auto-passes.")
LEGEND = ("How it catches: missing document / open >3 months / "
          "self-approval (quantitative, Python rules) and empty "
          "or template-mismatching document (qualitative, "
          "flag only).")


def text_block(box):
    return (wrap(box[4], BOX_F, box[2] - 36),
            wrap(box[5], SMALL_F, box[2] - 36))


def draw_png(path):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 24), "How the tools talk to each other",
           fill="#16324f", font=TITLE_F)
    for route, _label, _xy, colour in ARROWS:
        d.line(route, fill=colour, width=3)
        ex, ey = route[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill=colour)
    for box in BOXES:
        x, y, bw, bh, _, _, style, _ = box
        fill, outline = STYLES[style]
        d.rounded_rectangle([x, y, x + bw, y + bh], radius=14,
                            fill=fill, outline=outline, width=3)
        if style == "planned":
            for sx in range(x + 14, x + bw - 14, 24):
                d.line([sx, y, sx + 12, y], fill="white", width=5)
                d.line([sx, y + bh, sx + 12, y + bh],
                       fill="white", width=5)
            for sy in range(y + 14, y + bh - 14, 24):
                d.line([x, sy, x, sy + 12], fill="white", width=5)
                d.line([x + bw, sy, x + bw, sy + 12],
                       fill="white", width=5)
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (bh - block_h) / 2
        for ln in title_lines:
            d.text((x + bw / 2, ty), ln, fill="#16324f",
                   font=BOX_F, anchor="ma")
            ty += 27
        ty += 8
        for ln in purpose_lines:
            d.text((x + bw / 2, ty), ln, fill="#44566a",
                   font=SMALL_F, anchor="ma")
            ty += 21
    for box in BOXES:
        draw_icon_png(d, box[7], box[0] + 6, box[1] + 6,
                      STYLES[box[6]][1])
    # labels last, on top of boxes/lines, with white halo
    for _route, label, (lx, ly), colour in ARROWS:
        ty = ly - (len(label) - 1) * 10
        for ln in label:
            for dx, dy in ((-2, 0), (2, 0), (0, -2), (0, 2)):
                d.text((lx + dx, ty + dy), ln, fill="white",
                       font=LABEL_F, anchor="mm")
            d.text((lx, ty), ln, fill="#5a4310" if colour == GOLD
                   else "#2c4a66", font=LABEL_F, anchor="mm")
            ty += 20
    d.text((60, H - 78), LEGEND, fill="#16324f", font=LABEL_F)
    d.text((60, H - 44), FOOTER, fill="#44566a", font=SMALL_F)
    img.save(path)


def draw_svg(path):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="60" y="58" font-family="sans-serif" '
             'font-size="34" font-weight="bold" fill="#16324f">'
             'How the tools talk to each other</text>']
    label_parts = []
    for route, label, (lx, ly), colour in ARROWS:
        points = " ".join(f"{x},{y}" for x, y in route)
        parts.append(f'<polyline points="{points}" fill="none" '
                     f'stroke="{colour}" stroke-width="3"/>')
        ex, ey = route[-1]
        parts.append(f'<circle cx="{ex}" cy="{ey}" r="6" '
                     f'fill="{colour}"/>')
        ty = ly - (len(label) - 1) * 10 + 5
        for ln in label:
            label_parts.append(
                f'<text x="{lx}" y="{ty}" font-family="sans-serif" '
                'font-size="15" font-weight="bold" '
                f'fill="{"#5a4310" if colour == GOLD else "#2c4a66"}" '
                'stroke="white" stroke-width="4" paint-order="stroke" '
                f'text-anchor="middle">{ln}</text>')
            ty += 20
    for box in BOXES:
        x, y, bw, bh, _, _, style, _ = box
        fill, outline = STYLES[style]
        dash = ' stroke-dasharray="12 9"' if style == "planned" else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{bw}" '
                     f'height="{bh}" rx="14" fill="{fill}" '
                     f'stroke="{outline}" stroke-width="3"{dash}/>')
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (bh - block_h) / 2 + 21
        for ln in title_lines:
            parts.append(f'<text x="{x + bw // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="21" '
                         'font-weight="bold" fill="#16324f" '
                         f'text-anchor="middle">{ln}</text>')
            ty += 27
        ty += 8 - 21 + 16
        for ln in purpose_lines:
            parts.append(f'<text x="{x + bw // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="16" '
                         f'fill="#44566a" text-anchor="middle">'
                         f'{ln}</text>')
            ty += 21
    parts.extend(label_parts)
    for box in BOXES:
        parts.append(svg_icon(box[7], box[0] + 6, box[1] + 6,
                              STYLES[box[6]][1]))
    parts.append(f'<text x="60" y="{H - 62}" font-family="sans-serif" '
                 'font-size="15" font-weight="bold" fill="#16324f">'
                 f'{LEGEND}</text>')
    parts.append(f'<text x="60" y="{H - 26}" font-family="sans-serif" '
                 f'font-size="16" fill="#44566a">{FOOTER}</text></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    draw_png(ROOT / "docs" / "tools-communication.png")
    draw_svg(ROOT / "docs" / "tools-communication.svg")
    print("Wrote docs/tools-communication.png and "
          "docs/tools-communication.svg")
