"""Draw docs/data-flow.svg + .png — the end-to-end loop.

Boxes come from the code inventory: workflow.py states/guards,
se_auftraege.py quantitative checks, documents.py/ai_triage.py
qualitative flag-only triage. Dashed = planned adapter (TIM/Jira
task + email sending, Octane API, DekaGPT) — the state machine and
simulation exist, the adapters do not. Labels are word-wrapped by
measured width in both renderers; loop arrows show reply/re-check
and human-return paths. Run: python tools/make_data_flow_diagram.py
(needs Pillow, a docs tool, not a runtime dependency).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 2020, 1080
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
TITLE_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 34)
BOX_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 21)
SMALL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 16)
LABEL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 16)
MEASURE = ImageDraw.Draw(Image.new("RGB", (10, 10)))

BOX_W, BOX_H = 330, 125
COL = [60, 460, 860, 1260, 1630]
R1, R2 = 170, 520
# x, y, title, purpose, planned
BOXES = [
    (COL[0], R1, "1 Ingest: 100 Auftraege",
     "Octane export today, API planned, dedup", False),
    (COL[1], R1, "2 Quantitative check",
     "uploaded? age? four-eyes?", False),
    (COL[2], R1, "3 Finding: DOKUMENT_FEHLT",
     "Auffaelligkeit with owner + due date", False),
    (COL[3], R1, "4 Task + email (planned)",
     "TIM/Jira, human approves sending", True),
    (COL[4], R1, "5 Reply + 14-day timer",
     "sent/reply tracked, reminder loop", False),
    (COL[4], R2, "6 Re-check fresh data",
     "uploaded now? never trust reply alone", False),
    (COL[3], R2, "7 Qualitative + rulebook",
     "open file, AI/DekaGPT flag only", False),
    (COL[2], R2, "8 Human decides",
     "accept or return with reason", False),
    (COL[1], R2, "9 Closed + evidence",
     "only verified + human accept", False),
    (COL[0], R2, "Escalated",
     "reminder/loop limit, human owner", False),
]
# straight arrows between box indices
ARROWS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6), (6, 7),
          (7, 8)]
# elbow routes: (points, label, label_xy)
ELBOWS = [
    # quantitative ok bypasses finding/email straight to qualitative
    ([(COL[1] + BOX_W // 2, R1 + BOX_H), (COL[1] + BOX_W // 2, 430),
      (COL[3] + BOX_W // 2, 430), (COL[3] + BOX_W // 2, R2)],
     "quant ok", (COL[2] + 60, 398)),
    # re-check still missing loops back to finding
    ([(COL[4] + BOX_W // 2, R2), (COL[4] + BOX_W // 2, 462),
      (COL[2] + BOX_W - 40, 462), (COL[2] + BOX_W - 40, R1 + BOX_H)],
     "still missing: loop", (COL[3] + 150, 462)),
    # human return loops back to finding
    ([(COL[2] + 40, R2), (COL[2] + 40, 462),
      (COL[2] + 40, R1 + BOX_H)],
     "return", (COL[2] - 8, 462)),
    # no reply: reminder again (reply box back to email box, top)
    ([(COL[4] + BOX_W // 2, R1), (COL[4] + BOX_W // 2, 118),
      (COL[3] + BOX_W // 2, 118), (COL[3] + BOX_W // 2, R1)],
     "no reply in 14 days: remind again", (COL[3] + 40, 86)),
    # escalation: reply timer down the right side to escalated box
    ([(COL[4] + BOX_W, R2 + BOX_H // 2), (1990, R2 + BOX_H // 2),
      (1990, 800), (COL[0] + BOX_W // 2, 800),
      (COL[0] + BOX_W // 2, R2 + BOX_H)],
     "limit reached: escalate", (COL[2] + 40, 766)),
]
FOOTER = ("Solid = in code today (state machine + simulation).  "
          "Dashed = planned adapter.  System records, human sends "
          "and decides.")


def wrap(text, font, max_width):
    words, lines, line = text.split(), [], ""
    for word in words:
        trial = f"{line} {word}".strip()
        if MEASURE.textlength(trial, font=font) > max_width and line:
            lines.append(line)
            line = word
        else:
            line = trial
    lines.append(line)
    return lines


def centre(box):
    return box[0] + BOX_W // 2, box[1] + BOX_H // 2


def edge_points(a, b):
    ax, ay = centre(a)
    bx, by = centre(b)
    if abs(bx - ax) > abs(by - ay):
        return (a[0] + BOX_W if bx > ax else a[0], ay), \
               (b[0] if bx > ax else b[0] + BOX_W, by)
    return (ax, a[1] + BOX_H if by > ay else a[1]), \
           (bx, b[1] if by > ay else b[1] + BOX_H)


def text_block(box):
    return wrap(box[2], BOX_F, BOX_W - 36), \
        wrap(box[3], SMALL_F, BOX_W - 36)


def draw_png(path):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 28), "End-to-end data flow - finding loop",
           fill="#16324f", font=TITLE_F)
    for route, label, (lx, ly) in ELBOWS:
        d.line(route, fill="#b7791f", width=3)
        ex, ey = route[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill="#b7791f")
        d.text((lx, ly), label, fill="#8a5a12", font=LABEL_F,
               anchor="ma")
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        d.line([x1, y1, x2, y2], fill="#5b7a99", width=3)
        d.ellipse([x2 - 6, y2 - 6, x2 + 6, y2 + 6], fill="#5b7a99")
    for box in BOXES:
        x, y, _, _, planned = box
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        d.rounded_rectangle([x, y, x + BOX_W, y + BOX_H], radius=14,
                            fill=fill, outline=outline, width=3)
        if planned:
            for sx in range(x + 14, x + BOX_W - 14, 24):
                d.line([sx, y, sx + 12, y], fill="white", width=5)
                d.line([sx, y + BOX_H, sx + 12, y + BOX_H],
                       fill="white", width=5)
            for sy in range(y + 14, y + BOX_H - 14, 24):
                d.line([x, sy, x, sy + 12], fill="white", width=5)
                d.line([x + BOX_W, sy, x + BOX_W, sy + 12],
                       fill="white", width=5)
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (BOX_H - block_h) / 2
        for ln in title_lines:
            d.text((x + BOX_W / 2, ty), ln, fill="#16324f",
                   font=BOX_F, anchor="ma")
            ty += 27
        ty += 8
        for ln in purpose_lines:
            d.text((x + BOX_W / 2, ty), ln, fill="#44566a",
                   font=SMALL_F, anchor="ma")
            ty += 21
    d.text((60, H - 52), FOOTER, fill="#44566a", font=SMALL_F)
    img.save(path)


def draw_svg(path):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="60" y="62" font-family="sans-serif" '
             'font-size="34" font-weight="bold" fill="#16324f">'
             'End-to-end data flow - finding loop</text>']
    for route, label, (lx, ly) in ELBOWS:
        points = " ".join(f"{x},{y}" for x, y in route)
        parts.append(f'<polyline points="{points}" fill="none" '
                     'stroke="#b7791f" stroke-width="3"/>')
        ex, ey = route[-1]
        parts.append(f'<circle cx="{ex}" cy="{ey}" r="6" '
                     'fill="#b7791f"/>')
        parts.append(f'<text x="{lx}" y="{ly + 16}" '
                     'font-family="sans-serif" font-size="16" '
                     'font-weight="bold" fill="#8a5a12" '
                     f'text-anchor="middle">{label}</text>')
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                     'stroke="#5b7a99" stroke-width="3"/>'
                     f'<circle cx="{x2}" cy="{y2}" r="6" '
                     'fill="#5b7a99"/>')
    for box in BOXES:
        x, y, _, _, planned = box
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        dash = ' stroke-dasharray="12 9"' if planned else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{BOX_W}" '
                     f'height="{BOX_H}" rx="14" fill="{fill}" '
                     f'stroke="{outline}" stroke-width="3"{dash}/>')
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (BOX_H - block_h) / 2 + 21
        for ln in title_lines:
            parts.append(f'<text x="{x + BOX_W // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="21" '
                         'font-weight="bold" fill="#16324f" '
                         f'text-anchor="middle">{ln}</text>')
            ty += 27
        ty += 8 - 21 + 16
        for ln in purpose_lines:
            parts.append(f'<text x="{x + BOX_W // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="16" '
                         f'fill="#44566a" text-anchor="middle">'
                         f'{ln}</text>')
            ty += 21
    parts.append(f'<text x="60" y="{H - 32}" font-family="sans-serif" '
                 f'font-size="16" fill="#44566a">{FOOTER}</text></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    draw_png(ROOT / "docs" / "data-flow.png")
    draw_svg(ROOT / "docs" / "data-flow.svg")
    print("Wrote docs/data-flow.png and docs/data-flow.svg")
