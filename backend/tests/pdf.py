"""Kleine PDF-bouwer voor de tests (met geldige xref, want pypdf is streng)."""

from __future__ import annotations


def maak_pdf(tekst: str) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({tekst}) Tj ET".encode()
    objecten = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        (
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R"
            b"/Resources<</Font<</F1 5 0 R>>>>>>"
        ),
        b"<</Length " + str(len(stream)).encode() + b">>stream\n" + stream + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
    ]

    uit = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for index, inhoud in enumerate(objecten, start=1):
        offsets.append(len(uit))
        uit += f"{index} 0 obj\n".encode() + inhoud + b"\nendobj\n"

    xref_positie = len(uit)
    uit += f"xref\n0 {len(objecten) + 1}\n".encode()
    uit += b"0000000000 65535 f \n"
    for offset in offsets:
        uit += f"{offset:010d} 00000 n \n".encode()
    uit += (
        f"trailer\n<</Size {len(objecten) + 1}/Root 1 0 R>>\n"
        f"startxref\n{xref_positie}\n%%EOF\n"
    ).encode()
    return bytes(uit)
