"""Draw docs/architecture.svg + .png from the code inventory.

Solid box = exists in code today. Dashed box = planned adapter,
labelled planned. No vendor icons, no personal data, no links.
Titles and subtitles are word-wrapped by measured text width in
both renderers, so no label can clip or overlap its box.
Run: python tools/make_architecture_diagram.py  (needs Pillow:
pip install pillow — a docs tool, not a runtime dependency)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 2020, 1120
FONT_DIR = "/usr/share/fonts/truetype/dejavu"
TITLE_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 34)
LANE_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 24)
BOX_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans-Bold.ttf", 22)
SMALL_F = ImageFont.truetype(f"{FONT_DIR}/DejaVuSans.ttf", 17)
MEASURE = ImageDraw.Draw(Image.new("RGB", (10, 10)))

# x, y, w, h, title, purpose, planned
BOX_W, BOX_H = 330, 130
COL = [60, 460, 860, 1260, 1630]
BOXES = [
    (COL[0], 240, BOX_W, BOX_H, "Octane export CSV/Excel",
     "SE-Auftraege, read-only", False),
    (COL[1], 240, BOX_W, BOX_H, "Ingest + normalise",
     "headers, dates, status", False),
    (COL[2], 240, BOX_W, BOX_H, "Quantitative checks",
     "age / docs / 4-eyes / evidence", False),
    (COL[3], 240, BOX_W, BOX_H, "Findings",
     "Auffaelligkeiten Excel + JSON", False),
    (COL[4], 240, BOX_W, BOX_H, "TIM Flow / Jira (planned)",
     "one workflow task per finding", True),
    (COL[4], 470, BOX_W, BOX_H, "Reply + reminder (planned)",
     "every 2 weeks, human approves", True),
    (COL[3], 470, BOX_W, BOX_H, "Re-check verify",
     "fresh export, never blind-close", False),
    (COL[1], 470, BOX_W, BOX_H, "Evidence pack (planned)",
     "input hash + rules version", True),
    (COL[2], 470, BOX_W, BOX_H, "Document files + AI triage",
     "mock provider, flag only", False),
    (COL[2], 80, BOX_W, 105, "se-rules.yaml",
     "thresholds + required documents", False),
    (COL[0], 800, BOX_W, BOX_H, "Workbook .xlsx",
     "read-only, macros never run", False),
    (COL[1], 800, BOX_W, BOX_H, "WorkbookView",
     "formulas + cached values", False),
    (COL[2], 800, BOX_W, BOX_H, "Check engine",
     "6 rule types, rules in YAML", False),
    (COL[3], 800, BOX_W, BOX_H, "Report",
     "Markdown + JSON, exit 0/1/2", False),
]
ARROWS = [(0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6),
          (8, 2), (10, 11), (11, 12), (12, 13)]
ELBOWS = [
    [(COL[2] + BOX_W // 2, 185), (COL[2] + BOX_W // 2, 240)],
    [(COL[3], 535), (COL[3] - 35, 535), (COL[3] - 35, 660),
     (COL[1] + BOX_W // 2, 660), (COL[1] + BOX_W // 2, 600)],
]
LANES = [(60, 205, "SE-Auftrag control (quantitative + qualitative triage)"),
         (60, 765, "Workbook control")]
FOOTER = ("Solid = in code today.  Dashed = planned adapter.  "
          "Core: read-only, offline, no secrets.  Human decides.")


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


def centre(b):
    return b[0] + b[2] // 2, b[1] + b[3] // 2


def edge_points(a, b):
    ax, ay = centre(a)
    bx, by = centre(b)
    if abs(bx - ax) > abs(by - ay):
        return (a[0] + a[2] if bx > ax else a[0], ay), \
               (b[0] if bx > ax else b[0] + b[2], by)
    return (ax, a[1] + a[3] if by > ay else a[1]), \
           (bx, b[1] if by > ay else b[1] + b[3])


def text_block(box):
    """(title_lines, purpose_lines) wrapped to fit inside the box."""
    _, _, w, _, title, purpose, _ = box
    return wrap(title, BOX_F, w - 36), wrap(purpose, SMALL_F, w - 36)


def draw_png(path):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    d.text((60, 28), "Excel Control Automation - architecture",
           fill="#16324f", font=TITLE_F)
    for x, y, label in LANES:
        d.text((x, y), label, fill="#35506b", font=LANE_F, anchor="la")
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        d.line([x1, y1, x2, y2], fill="#5b7a99", width=3)
        d.ellipse([x2 - 6, y2 - 6, x2 + 6, y2 + 6], fill="#5b7a99")
    for route in ELBOWS:
        d.line(route, fill="#5b7a99", width=3)
        ex, ey = route[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill="#5b7a99")
    for box in BOXES:
        x, y, w, h, _, _, planned = box
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        d.rounded_rectangle([x, y, x + w, y + h], radius=14,
                            fill=fill, outline=outline, width=3)
        if planned:  # white dashes over the border
            for sx in range(x + 14, x + w - 14, 24):
                d.line([sx, y, sx + 12, y], fill="white", width=5)
                d.line([sx, y + h, sx + 12, y + h], fill="white", width=5)
            for sy in range(y + 14, y + h - 14, 24):
                d.line([x, sy, x, sy + 12], fill="white", width=5)
                d.line([x + w, sy, x + w, sy + 12], fill="white", width=5)
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 28 + 8 + len(purpose_lines) * 22
        ty = y + (h - block_h) / 2
        for ln in title_lines:
            d.text((x + w / 2, ty), ln, fill="#16324f", font=BOX_F,
                   anchor="ma")
            ty += 28
        ty += 8
        for ln in purpose_lines:
            d.text((x + w / 2, ty), ln, fill="#44566a", font=SMALL_F,
                   anchor="ma")
            ty += 22
    d.text((60, H - 52), FOOTER, fill="#44566a", font=SMALL_F)
    img.save(path)


def draw_svg(path):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="60" y="62" font-family="sans-serif" font-size="34" '
             'font-weight="bold" fill="#16324f">Excel Control Automation '
             '- architecture</text>']
    for x, y, label in LANES:
        parts.append(f'<text x="{x}" y="{y + 24}" font-family="sans-serif" '
                     f'font-size="24" font-weight="bold" '
                     f'fill="#35506b">{label}</text>')
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                     'stroke="#5b7a99" stroke-width="3"/>'
                     f'<circle cx="{x2}" cy="{y2}" r="6" fill="#5b7a99"/>')
    for route in ELBOWS:
        points = " ".join(f"{x},{y}" for x, y in route)
        parts.append(f'<polyline points="{points}" fill="none" '
                     'stroke="#5b7a99" stroke-width="3"/>')
        ex, ey = route[-1]
        parts.append(f'<circle cx="{ex}" cy="{ey}" r="6" fill="#5b7a99"/>')
    for box in BOXES:
        x, y, w, h, _, _, planned = box
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        dash = ' stroke-dasharray="12 9"' if planned else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                     f'rx="14" fill="{fill}" stroke="{outline}" '
                     f'stroke-width="3"{dash}/>')
        title_lines, purpose_lines = text_block(box)
        block_h = len(title_lines) * 28 + 8 + len(purpose_lines) * 22
        ty = y + (h - block_h) / 2 + 22  # SVG y is the baseline
        for ln in title_lines:
            parts.append(f'<text x="{x + w // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="22" '
                         'font-weight="bold" fill="#16324f" '
                         f'text-anchor="middle">{ln}</text>')
            ty += 28
        ty += 8 - 22 + 17
        for ln in purpose_lines:
            parts.append(f'<text x="{x + w // 2}" y="{ty:.0f}" '
                         'font-family="sans-serif" font-size="17" '
                         f'fill="#44566a" text-anchor="middle">{ln}</text>')
            ty += 22
    parts.append(f'<text x="60" y="{H - 32}" font-family="sans-serif" '
                 f'font-size="17" fill="#44566a">{FOOTER}</text></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")


if __name__ == "__main__":
    draw_png(ROOT / "docs" / "architecture.png")
    draw_svg(ROOT / "docs" / "architecture.svg")
    print("Wrote docs/architecture.png and docs/architecture.svg")
