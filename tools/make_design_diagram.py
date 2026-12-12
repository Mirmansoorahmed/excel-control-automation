"""Draw docs/design-architecture.svg + .png — scratch design.

Rules layer on top (user correction 12 Dec 2026): DORA + EZB/ECB
+ ISM + internal Vorgaben -> SE-Prozess rulebook (~88 pages,
versioned) -> control catalogue -> quantitative rules and
qualitative template. Below it the compliance flow: Octane
SE-Auftraege (~800/month), quantitative check, findings, TIM
task + reminder (planned), reply/re-check loop, qualitative
flag-only, human decision, verified close + evidence.

Generic tool icons (book, database, funnel, check, list, bell,
envelope, document, person, archive, warning) mark which tool
does each step; no vendor logos. No Kiro/Copilot box: they are
build tools used to create this project, not components of
the system. No workbook/formula box: that module is legacy
from posting context. Solid = in code
today, dashed = planned adapter, green = rules layer. Labels
word-wrapped by measured width.
Run: python tools/make_design_diagram.py (needs Pillow).
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 2020, 990
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
TITLE_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 34)
BOX_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 21)
SMALL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 16)
LABEL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 16)
MEASURE = ImageDraw.Draw(Image.new("RGB", (10, 10)))

BOX_W, BOX_H = 330, 125
COL = [60, 460, 860, 1260, 1630]
RULES_Y, R1, R2 = 90, 330, 660
# x, y, width, title, purpose, style: rules | normal | planned
BOXES = [
    (COL[0], RULES_Y, 730,
     "RULES: DORA + EZB/ECB + ISM + internal",
     "EU law + Central Bank supervision + internal Vorgaben",
     "rules"),
    (COL[2], RULES_Y, BOX_W, "SE-Prozess rulebook",
     "~88 pages, versioned, updated 2x/year", "rules"),
    (COL[3], RULES_Y, 700, "Control catalogue (YAML)",
     "quantitative rules + qualitative template, basis labelled",
     "rules"),
    (COL[0], R1, BOX_W, "1 Octane SE-Auftraege",
     "~800/month, export today, API planned", "normal"),
    (COL[1], R1, BOX_W, "2 Ingest + validate",
     "headers, dates, status, dedup", "normal"),
    (COL[2], R1, BOX_W, "3 Quantitative check",
     "Python rules: documents? age? four-eyes?", "normal"),
    (COL[3], R1, BOX_W, "4 Findings + state machine",
     "Excel/JSON Auffaelligkeit, owner, loops", "normal"),
    (COL[4], R1, BOX_W, "5 TIM task + reminder (planned)",
     "SharePoint ends, Outlook interim, TIM planned", "planned"),
    (COL[4], R2, BOX_W, "6 Reply + re-check",
     "email reply + fresh Octane data", "normal"),
    (COL[3], R2, BOX_W, "7 Qualitative check",
     "open PDF/Word, DekaGPT/AI flag only", "normal"),
    (COL[2], R2, BOX_W, "8 Human decides",
     "Kontrolleinheit: accept or return", "normal"),
    (COL[1], R2, BOX_W, "9 Closed + evidence pack",
     "only verified + human accept", "normal"),
    (COL[0], R2, BOX_W, "Escalated",
     "reminder/loop limit, human owner", "normal"),
]
# straight arrows between box indices
ARROWS = [(0, 1), (1, 2), (3, 4), (4, 5), (5, 6), (6, 7),
          (7, 8), (8, 9), (9, 10), (10, 11)]
# elbow routes: (points, label, label_xy)
ELBOWS = [
    # catalogue feeds the quantitative rules (box 3)
    ([(1600, RULES_Y + BOX_H), (1600, 255),
      (COL[2] + BOX_W // 2, 255), (COL[2] + BOX_W // 2, R1)],
     "quantitative rules", (1310, 252)),
    # same catalogue feeds the qualitative template (box 7),
    # down the gap between boxes 3 and 4
    ([(1225, 255), (1225, 630), (1330, 630), (1330, R2)],
     "qualitative template", (1225, 500)),
    # no reply: reminder again (TIM box back to findings, top)
    ([(COL[4] + BOX_W // 2, R1), (COL[4] + BOX_W // 2, 300),
      (COL[3] + BOX_W // 2, 300), (COL[3] + BOX_W // 2, R1)],
     "no reply in 14 days: remind again", (COL[3] + 200, 300)),
    # re-check still missing loops back to findings
    ([(COL[4] + BOX_W // 2, R2), (COL[4] + BOX_W // 2, 520),
      (COL[3] + BOX_W - 40, 520), (COL[3] + BOX_W - 40, R1 + BOX_H)],
     "still missing: loop", (1660, 520)),
    # quantitative ok bypasses finding/email to qualitative
    ([(COL[2] + 80, R1 + BOX_H), (COL[2] + 80, 580),
      (COL[3] + BOX_W // 2, 580), (COL[3] + BOX_W // 2, R2)],
     "quant ok", (1075, 580)),
    # human return loops back to findings
    ([(COL[2] + 40, R2), (COL[2] + 40, 620),
      (COL[3] + 60, 620), (COL[3] + 60, R1 + BOX_H)],
     "return", (980, 620)),
    # escalation: re-check down the right side to escalated box
    ([(COL[4] + BOX_W, R2 + BOX_H // 2), (1990, R2 + BOX_H // 2),
      (1990, 860), (COL[0] + BOX_W // 2, 860),
      (COL[0] + BOX_W // 2, R2 + BOX_H)],
     "limit reached: escalate", (COL[2] + 40, 826)),
]
STYLES = {
    "rules": ("#e8f3e8", "#3d6b3d"),
    "normal": ("#eaf1f8", "#35506b"),
    "planned": ("#fff7e6", "#b7791f"),
}
FOOTER = ("Green = rules layer.  Solid = in code today.  Dashed = "
          "planned (TIM).  Human decides, never blind-close.  "
          "Kiro/Copilot = build tools only, not system parts.")


# generic tool icon per box index (no vendor logos)
ICONS = ["book", "book", "list", "db", "funnel", "check", "alert",
         "bell", "envelope", "doc", "person", "archive", "warning"]


def draw_icon_png(d, kind, cx, cy, colour):
    d.ellipse([cx - 20, cy - 20, cx + 20, cy + 20], fill="white",
              outline=colour, width=3)
    w = 3
    if kind == "book":
        d.rectangle([cx - 10, cy - 12, cx + 10, cy + 12],
                    outline=colour, width=w)
        d.line([cx - 4, cy - 12, cx - 4, cy + 12], fill=colour, width=w)
    elif kind in ("list", "alert"):
        for dy in (-9, 0, 9):
            d.ellipse([cx - 12, cy + dy - 2, cx - 8, cy + dy + 2],
                      fill=colour)
            d.line([cx - 4, cy + dy, cx + 12, cy + dy],
                   fill=colour, width=w)
    elif kind == "db":
        d.ellipse([cx - 11, cy - 13, cx + 11, cy - 5],
                  outline=colour, width=w)
        d.line([cx - 11, cy - 9, cx - 11, cy + 9], fill=colour, width=w)
        d.line([cx + 11, cy - 9, cx + 11, cy + 9], fill=colour, width=w)
        d.arc([cx - 11, cy + 1, cx + 11, cy + 13], 0, 180,
              fill=colour, width=w)
    elif kind == "funnel":
        d.polygon([(cx - 13, cy - 11), (cx + 13, cy - 11),
                   (cx + 4, cy + 1), (cx + 4, cy + 12),
                   (cx - 4, cy + 12), (cx - 4, cy + 1)],
                  outline=colour, width=w)
    elif kind == "check":
        d.line([(cx - 11, cy), (cx - 3, cy + 9), (cx + 12, cy - 10)],
               fill=colour, width=4)
    elif kind == "bell":
        d.arc([cx - 10, cy - 13, cx + 10, cy + 9], 180, 360,
              fill=colour, width=w)
        d.line([cx - 10, cy - 2, cx - 12, cy + 8], fill=colour, width=w)
        d.line([cx + 10, cy - 2, cx + 12, cy + 8], fill=colour, width=w)
        d.line([cx - 12, cy + 8, cx + 12, cy + 8], fill=colour, width=w)
        d.ellipse([cx - 3, cy + 10, cx + 3, cy + 16], fill=colour)
    elif kind == "envelope":
        d.rectangle([cx - 13, cy - 9, cx + 13, cy + 10],
                    outline=colour, width=w)
        d.line([(cx - 13, cy - 9), (cx, cy + 2), (cx + 13, cy - 9)],
               fill=colour, width=w)
    elif kind == "doc":
        d.rectangle([cx - 9, cy - 13, cx + 9, cy + 13],
                    outline=colour, width=w)
        for dy in (-5, 1, 7):
            d.line([cx - 5, cy + dy, cx + 5, cy + dy],
                   fill=colour, width=2)
    elif kind == "person":
        d.ellipse([cx - 5, cy - 13, cx + 5, cy - 3],
                  outline=colour, width=w)
        d.arc([cx - 12, cy - 1, cx + 12, cy + 17], 180, 360,
              fill=colour, width=w)
    elif kind == "archive":
        d.rectangle([cx - 13, cy - 11, cx + 13, cy + 12],
                    outline=colour, width=w)
        d.line([cx - 13, cy - 4, cx + 13, cy - 4], fill=colour, width=w)
        d.line([cx - 5, cy + 3, cx + 5, cy + 3], fill=colour, width=w)
    elif kind == "warning":
        d.polygon([(cx, cy - 13), (cx + 13, cy + 11),
                   (cx - 13, cy + 11)], outline=colour, width=w)
        d.line([cx, cy - 5, cx, cy + 4], fill=colour, width=4)
        d.ellipse([cx - 2, cy + 7, cx + 2, cy + 11], fill=colour)


def svg_icon(kind, cx, cy, colour):
    head = (f'<circle cx="{cx}" cy="{cy}" r="20" fill="white" '
            f'stroke="{colour}" stroke-width="3"/>')
    s = f'fill="none" stroke="{colour}" stroke-width="3"'
    shapes = {
        "book": f'<rect x="{cx-10}" y="{cy-12}" width="20" height="24" {s}/>'
                f'<line x1="{cx-4}" y1="{cy-12}" x2="{cx-4}" y2="{cy+12}" {s}/>',
        "list": "".join(
            f'<circle cx="{cx-10}" cy="{cy+dy}" r="2" fill="{colour}"/>'
            f'<line x1="{cx-4}" y1="{cy+dy}" x2="{cx+12}" y2="{cy+dy}" {s}/>'
            for dy in (-9, 0, 9)),
        "alert": "".join(
            f'<circle cx="{cx-10}" cy="{cy+dy}" r="2" fill="{colour}"/>'
            f'<line x1="{cx-4}" y1="{cy+dy}" x2="{cx+12}" y2="{cy+dy}" {s}/>'
            for dy in (-9, 0, 9)),
        "db": f'<ellipse cx="{cx}" cy="{cy-9}" rx="11" ry="4" {s}/>'
              f'<path d="M{cx-11} {cy-9} V{cy+9} A11 4 0 0 0 {cx+11} {cy+9} '
              f'V{cy-9}" {s}/>',
        "funnel": f'<polygon points="{cx-13},{cy-11} {cx+13},{cy-11} '
                  f'{cx+4},{cy+1} {cx+4},{cy+12} {cx-4},{cy+12} '
                  f'{cx-4},{cy+1}" {s}/>',
        "check": f'<polyline points="{cx-11},{cy} {cx-3},{cy+9} '
                 f'{cx+12},{cy-10}" fill="none" stroke="{colour}" '
                 'stroke-width="4"/>',
        "bell": f'<path d="M{cx-12} {cy+8} L{cx-10} {cy-2} '
                f'A10 11 0 0 1 {cx+10} {cy-2} L{cx+12} {cy+8} Z" {s}/>'
                f'<circle cx="{cx}" cy="{cy+13}" r="3" fill="{colour}"/>',
        "envelope": f'<rect x="{cx-13}" y="{cy-9}" width="26" height="19" {s}/>'
                    f'<polyline points="{cx-13},{cy-9} {cx},{cy+2} '
                    f'{cx+13},{cy-9}" {s}/>',
        "doc": f'<rect x="{cx-9}" y="{cy-13}" width="18" height="26" {s}/>'
               + "".join(f'<line x1="{cx-5}" y1="{cy+dy}" x2="{cx+5}" '
                         f'y2="{cy+dy}" stroke="{colour}" stroke-width="2"/>'
                         for dy in (-5, 1, 7)),
        "person": f'<circle cx="{cx}" cy="{cy-8}" r="5" {s}/>'
                  f'<path d="M{cx-12} {cy+12} A12 9 0 0 1 {cx+12} {cy+12}" {s}/>',
        "archive": f'<rect x="{cx-13}" y="{cy-11}" width="26" height="23" {s}/>'
                   f'<line x1="{cx-13}" y1="{cy-4}" x2="{cx+13}" y2="{cy-4}" {s}/>'
                   f'<line x1="{cx-5}" y1="{cy+3}" x2="{cx+5}" y2="{cy+3}" {s}/>',
        "warning": f'<polygon points="{cx},{cy-13} {cx+13},{cy+11} '
                   f'{cx-13},{cy+11}" {s}/>'
                   f'<line x1="{cx}" y1="{cy-5}" x2="{cx}" y2="{cy+4}" '
                   f'stroke="{colour}" stroke-width="4"/>'
                   f'<circle cx="{cx}" cy="{cy+8}" r="2" fill="{colour}"/>',
    }
    return head + shapes[kind]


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
    return box[0] + box[2] // 2, box[1] + BOX_H // 2


def edge_points(a, b):
    ax, ay = centre(a)
    bx, by = centre(b)
    if abs(bx - ax) > abs(by - ay):
        return (a[0] + a[2] if bx > ax else a[0], ay), \
               (b[0] if bx > ax else b[0] + b[2], by)
    return (ax, a[1] + BOX_H if by > ay else a[1]), \
           (bx, b[1] if by > ay else b[1] + BOX_H)


def text_block(box):
    return wrap(box[3], BOX_F, box[2] - 36), \
        wrap(box[4], SMALL_F, box[2] - 36)


def draw_png(path):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 24), "SE-Prozess compliance control - scratch design",
           fill="#16324f", font=TITLE_F)
    for route, label, (lx, ly) in ELBOWS:
        d.line(route, fill="#b7791f", width=3)
        ex, ey = route[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill="#b7791f")
        d.text((lx, ly), label, fill="#8a5a12", font=LABEL_F,
               anchor="mb")
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        d.line([x1, y1, x2, y2], fill="#5b7a99", width=3)
        d.ellipse([x2 - 6, y2 - 6, x2 + 6, y2 + 6], fill="#5b7a99")
    for box in BOXES:
        x, y, bw, _, _, style = box
        fill, outline = STYLES[style]
        d.rounded_rectangle([x, y, x + bw, y + BOX_H], radius=14,
                            fill=fill, outline=outline, width=3)
        if style == "planned":
            for sx in range(x + 14, x + bw - 14, 24):
                d.line([sx, y, sx + 12, y], fill="white", width=5)
                d.line([sx, y + BOX_H, sx + 12, y + BOX_H],
                       fill="white", width=5)
            for sy in range(y + 14, y + BOX_H - 14, 24):
                d.line([x, sy, x, sy + 12], fill="white", width=5)
                d.line([x + bw, sy, x + bw, sy + 12],
                       fill="white", width=5)
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (BOX_H - block_h) / 2
        for ln in title_lines:
            d.text((x + bw / 2, ty), ln, fill="#16324f",
                   font=BOX_F, anchor="ma")
            ty += 27
        ty += 8
        for ln in purpose_lines:
            d.text((x + bw / 2, ty), ln, fill="#44566a",
                   font=SMALL_F, anchor="ma")
            ty += 21
    for box, kind in zip(BOXES, ICONS, strict=True):
        draw_icon_png(d, kind, box[0] + 6, box[1] + 6,
                      STYLES[box[5]][1])
    d.text((60, H - 44), FOOTER, fill="#44566a", font=SMALL_F)
    img.save(path)


def draw_svg(path):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="60" y="58" font-family="sans-serif" '
             'font-size="34" font-weight="bold" fill="#16324f">'
             'SE-Prozess compliance control - scratch design</text>']
    for route, label, (lx, ly) in ELBOWS:
        points = " ".join(f"{x},{y}" for x, y in route)
        parts.append(f'<polyline points="{points}" fill="none" '
                     'stroke="#b7791f" stroke-width="3"/>')
        ex, ey = route[-1]
        parts.append(f'<circle cx="{ex}" cy="{ey}" r="6" '
                     'fill="#b7791f"/>')
        parts.append(f'<text x="{lx}" y="{ly - 6}" '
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
        x, y, bw, _, _, style = box
        fill, outline = STYLES[style]
        dash = ' stroke-dasharray="12 9"' if style == "planned" else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{bw}" '
                     f'height="{BOX_H}" rx="14" fill="{fill}" '
                     f'stroke="{outline}" stroke-width="3"{dash}/>')
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 27 + 8 + len(purpose_lines) * 21
        ty = y + (BOX_H - block_h) / 2 + 21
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
    for box, kind in zip(BOXES, ICONS, strict=True):
        parts.append(svg_icon(kind, box[0] + 6, box[1] + 6,
                              STYLES[box[5]][1]))
    parts.append(f'<text x="60" y="{H - 26}" font-family="sans-serif" '
                 f'font-size="16" fill="#44566a">{FOOTER}</text></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    draw_png(ROOT / "docs" / "design-architecture.png")
    draw_svg(ROOT / "docs" / "design-architecture.svg")
    print("Wrote docs/design-architecture.png and docs/design-architecture.svg")
