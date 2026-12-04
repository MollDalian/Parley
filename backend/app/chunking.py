"""Documenten in stukken hakken voor retrieval."""

from __future__ import annotations

GROOTTE = 800
OVERLAP = 100


def hak_in_stukken(tekst: str, *, grootte: int = GROOTTE, overlap: int = OVERLAP) -> list[str]:
    """Splitst tekst in overlappende stukken van ongeveer ``grootte`` tekens.

    Er wordt bij voorkeur op een regel- of zinsgrens geknipt, zodat een stuk
    zelden midden in een woord begint.
    """
    schoon = tekst.replace("\r\n", "\n").strip()
    if not schoon:
        return []
    if grootte <= 0:
        raise ValueError("grootte moet groter zijn dan 0")
    if overlap < 0 or overlap >= grootte:
        raise ValueError("overlap moet tussen 0 en grootte liggen")

    stukken: list[str] = []
    start = 0
    while True:
        einde = min(start + grootte, len(schoon))
        if einde < len(schoon):
            grens = max(schoon.rfind("\n", start, einde), schoon.rfind(". ", start, einde))
            if grens > start + grootte // 2:
                einde = grens + 1
        stuk = schoon[start:einde].strip()
        if stuk:
            stukken.append(stuk)
        if einde >= len(schoon):
            break
        start = max(einde - overlap, start + 1)

    return stukken
