"""Draw docs/architecture.svg + .png from the code inventory.

Solid box = exists in code today. Dashed box = planned adapter,
labelled planned. No vendor icons, no personal data, no links.
Run: python tools/make_architecture_diagram.py  (needs Pillow:
pip install pillow — a docs tool, not a runtime dependency)
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent.parent
W, H = 1680, 980
# x, y, w, h, title, purpose, planned
BOXES = [
    (60, 170, 250, 115, "Octane export CSV/Excel", "SE-Auftraege, read-only", False),
    (380, 170, 250, 115, "Ingest + normalise", "headers, dates, status", False),
    (700, 170, 250, 115, "Quantitative checks", "age/docs/4-eyes/evidence", False),
    (1020, 170, 250, 115, "Findings", "Excel + JSON", False),
    (1340, 170, 280, 115, "TIM Flow / Jira (planned)", "workflow tasks, planned", True),
    (1340, 390, 280, 115, "Reply + reminder (planned)", "2-week, human approves", True),
    (1020, 390, 250, 115, "Re-check verify", "never blind-close", False),
    (380, 390, 250, 115, "Evidence pack (planned)", "hash + rules version", True),
    (700, 390, 250, 115, "Document files + AI triage",
     "mock provider, flag only", False),
    (1080, 55, 250, 70, "se-rules.yaml", "thresholds + documents", False),
    (60, 680, 250, 115, "Workbook .xlsx", "read-only, no macros", False),
    (380, 680, 250, 115, "WorkbookView", "formulas + values", False),
    (700, 680, 250, 115, "Check engine", "6 rule types, YAML", False),
    (1020, 680, 250, 115, "Report", "Markdown + JSON", False),
]
ARROWS = [  # from box index to box index
    (0, 1), (1, 2), (2, 3), (3, 4), (4, 5), (5, 6),
    (8, 2), (10, 11), (11, 12), (12, 13),
]
# Elbow routes (x, y) polylines: rules -> checks, re-check -> evidence
ELBOWS = [
    [(1205, 125), (1205, 148), (825, 148), (825, 170)],
    [(1020, 470), (985, 470), (985, 540), (505, 540), (505, 505)],
]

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

def draw_png(path):
    img = Image.new("RGB", (W, H), "white")
    d = ImageDraw.Draw(img)
    font_dir = "/usr/share/fonts/truetype/dejavu"
    title_f = ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf", 34)
    lane_f = ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf", 24)
    box_f = ImageFont.truetype(f"{font_dir}/DejaVuSans-Bold.ttf", 23)
    small_f = ImageFont.truetype(f"{font_dir}/DejaVuSans.ttf", 19)
    d.text((60, 28), "Excel Control Automation - architecture",
           fill="#16324f", font=title_f)
    d.text((60, 132), "SE-Auftrag control (quantitative + qualitative triage)",
           fill="#35506b", font=lane_f)
    d.text((60, 642), "Workbook control", fill="#35506b", font=lane_f)
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        d.line([x1, y1, x2, y2], fill="#5b7a99", width=3)
        d.ellipse([x2 - 6, y2 - 6, x2 + 6, y2 + 6], fill="#5b7a99")
    for route in ELBOWS:
        d.line(route, fill="#5b7a99", width=3)
        ex, ey = route[-1]
        d.ellipse([ex - 6, ey - 6, ex + 6, ey + 6], fill="#5b7a99")
    for x, y, w, h, title, purpose, planned in BOXES:
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        if planned:  # dashed effect: segments
            for sx in range(x, x + w, 18):
                d.line([sx, y, min(sx + 10, x + w), y], fill=outline, width=3)
                d.line([sx, y + h, min(sx + 10, x + w), y + h],
                       fill=outline, width=3)
            for sy in range(y, y + h, 18):
                d.line([x, sy, x, min(sy + 10, y + h)], fill=outline, width=3)
                d.line([x + w, sy, x + w, min(sy + 10, y + h)],
                       fill=outline, width=3)
            d.rectangle([x + 2, y + 2, x + w - 2, y + h - 2], fill=fill)
        else:
            d.rounded_rectangle([x, y, x + w, y + h], radius=14,
                                fill=fill, outline=outline, width=3)
        # wrap title manually by width
        words, lines, line = title.split(), [], ""
        for word in words:
            trial = f"{line} {word}".strip()
            if d.textlength(trial, font=box_f) > w - 24 and line:
                lines.append(line)
                line = word
            else:
                line = trial
        lines.append(line)
        ty = y + 16
        for ln in lines:
            d.text((x + w / 2, ty), ln, fill="#16324f", font=box_f,
                   anchor="ma")
            ty += 29
        d.text((x + w / 2, y + h - 34), purpose, fill="#44566a",
               font=small_f, anchor="ma")
    d.text((60, 920), "Solid = in code today.  Dashed = planned adapter.  "
           "Core: read-only, offline, no secrets.", fill="#44566a",
           font=small_f)
    img.save(path)

def draw_svg(path):
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" '
             f'height="{H}" viewBox="0 0 {W} {H}">',
             '<rect width="100%" height="100%" fill="white"/>',
             '<text x="60" y="62" font-family="sans-serif" font-size="34" '
             'font-weight="bold" fill="#16324f">Excel Control Automation '
             '- architecture</text>',
             '<text x="60" y="156" font-family="sans-serif" font-size="24" '
             'font-weight="bold" fill="#35506b">SE-Auftrag control '
             '(quantitative + qualitative triage)</text>',
             '<text x="60" y="666" font-family="sans-serif" font-size="24" '
             'font-weight="bold" fill="#35506b">Workbook control</text>']
    for i, j in ARROWS:
        (x1, y1), (x2, y2) = edge_points(BOXES[i], BOXES[j])
        parts.append(f'<line x1="{x1}" y1="{y1}" x2="{x2}" y2="{y2}" '
                     'stroke="#5b7a99" stroke-width="3"/>'
                     f'<circle cx="{x2}" cy="{y2}" r="6" fill="#5b7a99"/>')
    for route in ELBOWS:
        points = " ".join(f"{x},{y}" for x, y in route)
        parts.append(f'<polyline points="{points}" fill="none" '
                     'stroke="#5b7a99" stroke-width="3"/>')
    for x, y, w, h, title, purpose, planned in BOXES:
        fill = "#fff7e6" if planned else "#eaf1f8"
        outline = "#b7791f" if planned else "#35506b"
        dash = ' stroke-dasharray="10 8"' if planned else ""
        parts.append(f'<rect x="{x}" y="{y}" width="{w}" height="{h}" '
                     f'rx="14" fill="{fill}" stroke="{outline}" '
                     f'stroke-width="3"{dash}/>')
        parts.append(f'<text x="{x + w // 2}" y="{y + 48}" '
                     'font-family="sans-serif" font-size="23" '
                     f'font-weight="bold" fill="#16324f" '
                     f'text-anchor="middle">{title}</text>')
        parts.append(f'<text x="{x + w // 2}" y="{y + h - 18}" '
                     'font-family="sans-serif" font-size="19" '
                     f'fill="#44566a" text-anchor="middle">{purpose}</text>')
    parts.append('<text x="60" y="940" font-family="sans-serif" '
                 'font-size="19" fill="#44566a">Solid = in code today. '
                 'Dashed = planned adapter. Core: read-only, offline, '
                 'no secrets.</text></svg>')
    path.write_text("\n".join(parts), encoding="utf-8")

if __name__ == "__main__":
    draw_png(ROOT / "docs" / "architecture.png")
    draw_svg(ROOT / "docs" / "architecture.svg")
    print("Wrote docs/architecture.png and docs/architecture.svg")
