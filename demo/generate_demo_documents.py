"""Generate fictional demo documents as real files for triage.

Story: qualitative wave at fictional RheinMain Wertpapierhaus.
10 documents: complete ones, empty, placeholder, missing Freigabe,
missing sections, scanned-like PDF with no text layer. All names,
orders and content are invented; no real bank documents.

Run: python demo/generate_demo_documents.py
Then: control-check se-auftraege demo/se-auftraege-export.csv \
        se-rules.yaml --as-of 2026-12-11 \
        --qualitative-dir demo/documents
"""

from __future__ import annotations

import csv
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

HERE = Path(__file__).resolve().parent
OUT = HERE / "documents"

COMPLETE = (
    "Ziel\nDie Anwendung wird um eine Schnittstelle erweitert.\n"
    "Architektur\nDie Architektur nutzt bestehende Dienste und "
    "beschreibt Datenfluesse, Schnittstellen und Fehlerfaelle "
    "ausfuehrlich genug fuer die Pruefung.\n"
    "Sicherheit\nSicherheit: Zugriff nur mit Rolle, Protokollierung "
    "aller Aenderungen, keine Secrets im Code.\n"
    "Test\nTest: Unit-Tests, Integrationstests und ein "
    "Abnahmetest mit dem Fachbereich sind geplant.\n"
    "Freigabe\nFreigabe durch die verantwortliche Person nach "
    "Vier-Augen-Prinzip dokumentiert.\n"
)


def write_pdf(path: Path, text: str) -> None:
    """Minimal valid PDF with a text layer (or none if text empty)."""
    lines = text.splitlines() or []
    content = ["BT /F1 11 Tf 50 800 Td"]
    for line in lines:
        safe = line.replace("\\", "\\\\").replace("(", "\\(") \
            .replace(")", "\\)")
        content.append(f"({safe}) Tj 0 -16 Td")
    if not lines:  # scanned-like: a grey rectangle, no text at all
        content = ["0.85 g 50 400 500 300 re f"]
    stream = "\n".join(content).encode("latin-1", "replace")
    objects = [
        b"<< /Type /Catalog /Pages 2 0 R >>",
        b"<< /Type /Pages /Kids [3 0 R] /Count 1 >>",
        b"<< /Type /Page /Parent 2 0 R /MediaBox [0 0 595 842] "
        b"/Contents 4 0 R /Resources << /Font << /F1 5 0 R >> >> >>",
        b"<< /Length " + str(len(stream)).encode() + b" >>\nstream\n"
        + stream + b"\nendstream",
        b"<< /Type /Font /Subtype /Type1 /BaseFont /Helvetica >>",
    ]
    out = bytearray(b"%PDF-1.4\n")
    offsets = []
    for index, body in enumerate(objects, start=1):
        offsets.append(len(out))
        out += f"{index} 0 obj\n".encode() + body + b"\nendobj\n"
    xref = len(out)
    out += f"xref\n0 {len(objects) + 1}\n".encode()
    out += b"0000000000 65535 f \n"
    for offset in offsets:
        out += f"{offset:010d} 00000 n \n".encode()
    out += (f"trailer << /Size {len(objects) + 1} /Root 1 0 R >>\n"
            f"startxref\n{xref}\n%%EOF\n").encode()
    path.write_bytes(bytes(out))


def write_docx(path: Path, text: str) -> None:
    paragraphs = []
    for line in text.splitlines():
        style = ""
        if line.strip() in {"Ziel", "Architektur", "Sicherheit",
                            "Test", "Freigabe"}:
            style = ('<w:pPr><w:pStyle w:val="Heading1"/></w:pPr>')
        paragraphs.append(
            f"<w:p>{style}<w:r><w:t>{escape(line)}</w:t></w:r></w:p>")
    document = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<w:document xmlns:w="http://schemas.openxmlformats.org/'
        'wordprocessingml/2006/main"><w:body>'
        + "".join(paragraphs) + "</w:body></w:document>")
    content_types = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Types xmlns="http://schemas.openxmlformats.org/package/'
        '2006/content-types"><Default Extension="xml" '
        'ContentType="application/xml"/><Override '
        'PartName="/word/document.xml" ContentType="application/vnd.'
        'openxmlformats-officedocument.wordprocessingml.document.'
        'main+xml"/></Types>')
    rels = (
        '<?xml version="1.0" encoding="UTF-8"?>'
        '<Relationships xmlns="http://schemas.openxmlformats.org/'
        'package/2006/relationships"><Relationship Id="rId1" '
        'Type="http://schemas.openxmlformats.org/officeDocument/'
        '2006/relationships/officeDocument" '
        'Target="word/document.xml"/></Relationships>')
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as archive:
        archive.writestr("[Content_Types].xml", content_types)
        archive.writestr("_rels/.rels", rels)
        archive.writestr("word/document.xml", document)


def main() -> None:
    OUT.mkdir(exist_ok=True)
    from openpyxl import Workbook

    docs = [
        ("SE-2026-01001__Architektur.pdf", "pdf", COMPLETE),
        ("SE-2026-01002__Sicherheit.docx", "docx", COMPLETE),
        ("SE-2026-01003__Testkonzept.txt", "txt", COMPLETE),
        ("SE-2026-01004__Freigabe.pdf", "pdf", ""),  # scanned-like
        ("SE-2026-01005__Architektur.docx", "docx",
         "Ziel\nTBD\nArchitektur\nTODO spaeter.\n"),  # placeholder
        ("SE-2026-01006__Sicherheit.pdf", "pdf",
         "Ziel\nNur Ziel beschrieben, sonst nichts weiter im "
         "Dokument vorhanden fuer die Pruefung.\n"),  # missing
        ("SE-2026-01007__Testkonzept.docx", "docx",
         COMPLETE.replace("Freigabe\nFreigabe durch die "
                          "verantwortliche Person nach "
                          "Vier-Augen-Prinzip dokumentiert.\n", "")),
        ("SE-2026-01008__Architektur.txt", "txt", ""),  # empty
        ("SE-2026-01009__Sicherheit.xlsx", "xlsx", COMPLETE),
        ("SE-2026-01010__Freigabe.docx", "docx", COMPLETE),
    ]
    manifest_rows = []
    for name, kind, text in docs:
        path = OUT / name
        if kind == "pdf":
            write_pdf(path, text)
        elif kind == "docx":
            write_docx(path, text)
        elif kind == "xlsx":
            workbook = Workbook()
            sheet = workbook.active
            sheet.title = "Sicherheit"
            for row, line in enumerate(text.splitlines(), start=1):
                sheet.cell(row=row, column=1, value=line)
            workbook.save(path)
        else:
            path.write_text(text, encoding="utf-8")
        se_id, document = name.rsplit(".", 1)[0].split("__")
        manifest_rows.append([se_id, document, f"documents/{name}",
                              "Depotverwaltung", "Anna Berger",
                              "Markus Seidel"])
    with (HERE / "documents-manifest.csv").open(
            "w", newline="", encoding="utf-8") as handle:
        writer = csv.writer(handle, delimiter=";")
        writer.writerow(["SE-Auftrag", "Dokument", "Pfad", "Anwendung",
                         "Bearbeiter", "Verantwortlicher"])
        writer.writerows(manifest_rows)
    print(f"Wrote {len(docs)} demo documents to {OUT} "
          "(fictional, synthetic)")


if __name__ == "__main__":
    main()
