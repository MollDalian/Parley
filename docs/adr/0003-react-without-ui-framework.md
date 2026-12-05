# ADR-0003: React without a UI framework

- **Status:** accepted
- **Date:** 2026-12-04

## Context

The interface is small: a message list, an input field, a top bar and a few
states. A choice had to be made between a component library (Tailwind +
shadcn/ui, MUI) and hand-written CSS.

## Decision

**React 19 with Vite and TypeScript**, with **hand-written CSS** based on custom
properties. No Tailwind, no component library.

## Consequences

- The look is entirely original work; no two apps that resemble each other.
- Switching themes is one attribute on `<html>` plus a set of variables; light and
  dark share the same layout.
- More CSS to maintain, and no ready-made accessible components for, say, a modal.
  At this size that does not outweigh the control and the small bundle.
- The CSS is a single file with clear sections; if it grows, it gets split per
  component.

## Alternatives considered

- **Tailwind CSS** — fast for standard work, but the styling ends up in the JSX and
  the design starts to look like other Tailwind projects.
- **shadcn/ui** — a nice base, but it adds an extra abstraction layer and a lot of
  unused code for four components.
- **Vanilla JavaScript** — no component model, so state and streaming have to be
  wired together by hand.
