# DESIGN.md — JORDI All-in-One Toolbox

**Product:** JORDI All-in-One Diagnostic & Utility Toolbox (Desktop GUI v3.0)  
**Brand Ownership:** Cyber Panda emblem (`assets/jordi_panda.ico`) and attribution `Creator: Jordi Si Kasep Soleh`  
**Audience:** Windows power users, developers, and everyday operators needing 23 offline/network utilities in one calm, fast interface.

## Design Read & Liveliness Dials

> Reading this as: 23-in-1 desktop diagnostic and utility suite for Windows power users, in a restrained **Cyberpunk Hardware-Console** visual language (matte carbon surfaces, architectural 1px hairlines, tight radii, tabular tool indices, and one disciplined accent drawn from the Cyber Panda emblem), dial **ENERGY 2 / RHYTHM 2 / MOTION 1**.

- **Dial:** `ENERGY 2 / RHYTHM 2 / MOTION 1`
- **ENERGY 2 (Balanced):** Distinct cyberdeck character through dark matte carbon surfaces, crisp architectural borders, and the Cyber Panda crimson accent, without neon-on-every-border visual fatigue.
- **RHYTHM 2 (Consistent with intentional breaks):** Home uses an asymmetric 65/35 workbench split (Featured daily tools + compact index grid on the left, live machine telemetry rail on the right) rather than a monotonous 3x3 card grid; tool panels use structured single-layer containers with clear action bars.
- **MOTION 1 (Calm / Functional):** Crisp hover, press, and focus transitions; indeterminate progress bars only while an actual async task is running. Zero idle pulses or decorative loops.

## Identity Motif & Visual Restraint

- **Identity Motif:** Precision **tabular index tags** (`01`–`20`, `R`, `T`, `D`) in monospace (`Cascadia Mono` / `Consolas`) paired with clean `Segoe UI` labels and tight architectural radii (`4px` tags, `6px` buttons/inputs, `8px` panels).
- **Cyber Panda Presence (Restrained):** Appears twice only: as a crisp `40px` emblem in the collapsible sidebar header and a `56px` identity mark in the compact Home header. Never repeated as background wallpaper or decorative filler.
- **Creator Watermark:** `Creator: Jordi Si Kasep Soleh` anchored once in the sidebar footer and in the Home/About metadata.
- **Forbidden Language:** Never use the word `hacker`, em dashes (`—`), decorative button arrows (`->` / `→`), fake `//` comment prefixes on UI headings, or marketing buzzwords (`unbreakable`, `ultra-strong`, `seamless`, `revolutionary`, `cutting-edge`).

## Verified Color System (WCAG AA Checked via `contrast-check.py`)

Each theme limits its active palette to **neutral surfaces + 1 deliberate accent** (semantic green/amber/red appear strictly for live health/thermal states, never as decoration):

| Theme | Mode | Canvas | Panel | Primary Ink | Muted Ink | Control Border (>= 3:1) | Primary CTA (White Ink >= 4.5:1) | Accent Ink (>= 4.5:1) |
|---|---|---|---|---|---|---|---|---|
| **Cyber Panda** (`cyberpunk`, default) | Dark | `#090b10` | `#141923` | `#f0f4f8` (15.9:1) | `#9aa8bf` (7.3:1) | `#607089` (3.5:1) | `#c81e3d` (5.7:1) | `#fb5c7c` (5.8:1) |
| **Ghost Ice** (`icebreaker`) | Dark | `#080c12` | `#121a28` | `#f0f6fc` (16.0:1) | `#9aaac2` (7.4:1) | `#5f718d` (3.5:1) | `#0369a1` (5.9:1) | `#38bdf8` (8.1:1) |
| **Kyoto Amber** (`amberdeck`) | Dark | `#0c0b09` | `#1a1713` | `#f5f2eb` (16.0:1) | `#afa596` (7.4:1) | `#756a5b` (3.4:1) | `#b45309` (5.0:1) | `#f59e0b` (8.3:1) |
| **Lab Paper** (`daylight`) | Light | `#f1f5f9` | `#ffffff` | `#0f172a` (17.9:1) | `#475569` (7.6:1) | `#64748b` (4.8:1) | `#be123c` (6.3:1) | `#be123c` (6.3:1) |

## Major Design Decisions (R-31 Rationale)

- **Color:** Matte carbon dark base with a single Panda Crimson accent honors the cyberpunk brief and the Cyber Panda logo while keeping glare low during extended utility sessions; Lab Paper light mode gives users a full-contrast daylight option.
- **Layout:** Collapsible navigation rail on the left keeps all 23 modules reachable in one click without crowding the workspace; Home replaces a generic hero + 3x3 grid with a 65/35 task-first workbench and live system telemetry rail.
- **Typography:** Native Windows `Segoe UI` for crisp UI legibility paired with `Cascadia Mono` / `Consolas` strictly for numeric indices, IPs, hashes, and diagnostic terminal output so columns align pixel-perfectly.
- **Spacing & Radii:** Tight `4px / 6px / 8px` radius scale gives a sharp hardware-instrument silhouette instead of generic rounded pills; generous `16px–20px` outer padding separates work surfaces from chrome.
- **Cards & Borders:** Single-layer `1px` hairlines separate functional groups with zero nested-box stacks, zero decorative colored stripes, and zero glow-on-everything overload.
- **Accessibility & Affordances:** Every interactive button, tab, checkbox, and combobox displays a pointer cursor, distinct hover/pressed/disabled states, and a high-contrast `2px` keyboard focus ring across all 4 themes.
