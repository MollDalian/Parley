# ADR-0003: React zonder UI-framework

- **Status:** geaccepteerd
- **Datum:** 2026-12-04

## Context

De interface is klein: een berichtenlijst, een invoerveld, een topbar en wat
toestanden. Er moest een keuze komen tussen een componentbibliotheek
(Tailwind + shadcn/ui, MUI) en zelfgeschreven CSS.

## Beslissing

**React 19 met Vite en TypeScript**, met **handgeschreven CSS** op basis van
custom properties. Geen Tailwind, geen componentbibliotheek.

## Gevolgen

- Het uiterlijk is volledig eigen werk; geen twee apps die op elkaar lijken.
- Thema's wisselen is één attribuut op `<html>` plus een set variabelen; licht en
  donker delen dezelfde opmaak.
- Meer CSS om zelf te onderhouden, en geen kant-en-klare toegankelijke componenten
  voor bijvoorbeeld een modal. Voor deze omvang weegt dat niet op tegen de
  controle en de kleine bundel.
- De CSS is één bestand met duidelijke secties; bij groei splitsen we het per
  component.

## Overwogen alternatieven

- **Tailwind CSS** — snel voor standaardwerk, maar de opmaak komt in de JSX te
  staan en het ontwerp gaat op andere Tailwind-projecten lijken.
- **shadcn/ui** — mooie basis, maar voegt een extra abstractielaag en veel
  ongebruikte code toe voor vier componenten.
- **Vanilla JavaScript** — geen componentmodel, en state en streaming worden dan
  handmatig aan elkaar geknoopt.
