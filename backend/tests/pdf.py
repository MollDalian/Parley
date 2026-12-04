"""Kleine PDF-bouwer voor de tests (met geldige xref, want pypdf is streng)."""

from __future__ import annotations


def maak_pdf(text: str, *, afbeelding: bool = False) -> bytes:
    stream = f"BT /F1 12 Tf 20 100 Td ({text}) Tj ET".encode()
    if afbeelding:
        pagina = (
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]"
            b"/Resources<</XObject<</Fm1 6 0 R/Im1 7 0 R>>>>>>"
        )
    else:
        pagina = (
            b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 300 200]/Contents 4 0 R"
            b"/Resources<</Font<</F1 5 0 R>>>>>>"
        )
    objecten = [
        b"<</Type/Catalog/Pages 2 0 R>>",
        b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
        pagina,
        b"<</Length " + str(len(stream)).encode() + b">>stream\n" + stream + b"\nendstream",
        b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>",
        b"<</Type/XObject/Subtype/Form/BBox[0 0 1 1]/Length 0>>stream\n\nendstream",
        (
            b"<</Type/XObject/Subtype/Image/Width 1/Height 1/ColorSpace/DeviceGray"
            b"/BitsPerComponent 8/Length 1>>stream\n\x00\nendstream"
        ),
    ]

    uit = bytearray(b"%PDF-1.4\n")
    offsets: list[int] = []
    for index, content in enumerate(objecten, start=1):
        offsets.append(len(uit))
        uit += f"{index} 0 obj\n".encode() + content + b"\nendobj\n"

    xref_positie = len(uit)
    uit += f"xref\n0 {len(objecten) + 1}\n".encode()
    uit += b"0000000000 65535 f \n"
    for offset in offsets:
        uit += f"{offset:010d} 00000 n \n".encode()
    uit += (
        f"trailer\n<</Size {len(objecten) + 1}/Root 1 0 R>>\nstartxref\n{xref_positie}\n%%EOF\n"
    ).encode()
    return bytes(uit)
