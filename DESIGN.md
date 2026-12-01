---
name: UniHub
description: La universidad, en un solo lugar. A quiet near-black product surface with one indigo accent and a motion system that shows the product working.
colors:
  night: "#08090a"
  night-raised: "#0f1011"
  panel: "#141517"
  hairline: "rgb(255 255 255 / 0.08)"
  hairline-strong: "rgb(255 255 255 / 0.14)"
  ink: "#f7f8f8"
  ink-2: "#b4b8c0"
  ink-3: "#8a8f98"
  indigo: "#5b73ff"
  indigo-bright: "#7c8fff"
  indigo-wash: "rgb(91 115 255 / 0.16)"
  skeleton: "rgb(255 255 255 / 0.07)"
  danger: "#ff7a70"
  success: "#4cc38a"
  series-1: "#5b73ff"
  series-2: "#d95926"
typography:
  display:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "clamp(2.75rem, 1.4rem + 4.6vw, 4.75rem)"
    fontWeight: 600
    lineHeight: 1.04
    letterSpacing: "-0.035em"
    fontFeature: "'cv11', 'ss01'"
  headline:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "clamp(1.875rem, 1.3rem + 2.2vw, 3rem)"
    fontWeight: 600
    lineHeight: 1.1
    letterSpacing: "-0.03em"
    fontFeature: "'cv11', 'ss01'"
  title:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "1.25rem"
    fontWeight: 600
    letterSpacing: "-0.02em"
    fontFeature: "'cv11', 'ss01'"
  lede:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "clamp(1.0625rem, 1rem + 0.3vw, 1.25rem)"
    fontWeight: 400
    lineHeight: 1.55
    fontFeature: "'cv11', 'ss01'"
  body:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "1rem"
    fontWeight: 400
    lineHeight: 1.6
    fontFeature: "'cv11', 'ss01'"
  label:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 500
    fontFeature: "'cv11', 'ss01'"
  page-title:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "1.5rem"
    fontWeight: 600
    lineHeight: 1.2
    letterSpacing: "-0.025em"
    fontFeature: "'cv11', 'ss01'"
  kpi-value:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "clamp(1.375rem, 1rem + 1.6vw, 1.75rem)"
    fontWeight: 600
    lineHeight: 1.15
    letterSpacing: "-0.03em"
    fontFeature: "'cv11', 'ss01', 'tnum'"
  panel-title:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "0.9375rem"
    fontWeight: 600
    fontFeature: "'cv11', 'ss01'"
  data:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "0.875rem"
    fontWeight: 400
    fontFeature: "'cv11', 'ss01', 'tnum'"
  meta:
    fontFamily: "Inter, system-ui, -apple-system, sans-serif"
    fontSize: "0.8125rem"
    fontWeight: 400
    fontFeature: "'cv11', 'ss01'"
rounded:
  hairline: "4px"
  sm: "8px"
  inner: "10px"
  md: "12px"
  pill: "999px"
spacing:
  xs: "0.5rem"
  sm: "0.75rem"
  md: "1rem"
  lg: "1.75rem"
  xl: "3rem"
  section: "clamp(4.5rem, 3rem + 5vw, 8rem)"
  nav: "4rem"
  page-gap: "1.5rem"
  panel: "1.25rem"
  sidebar: "15rem"
  topbar: "3.5rem"
components:
  button-light:
    backgroundColor: "{colors.ink}"
    textColor: "{colors.night}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 1.125rem"
    height: "2.75rem"
  button-light-hover:
    backgroundColor: "#ffffff"
    textColor: "{colors.night}"
  button-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 1.125rem"
    height: "2.75rem"
  button-small:
    rounded: "{rounded.sm}"
    padding: "0 0.875rem"
    height: "2.25rem"
  chip-module:
    backgroundColor: "{colors.panel}"
    textColor: "{colors.ink}"
    typography: "{typography.label}"
    rounded: "{rounded.pill}"
    padding: "0.5rem 0.875rem"
  tag:
    backgroundColor: "{colors.skeleton}"
    textColor: "{colors.ink-2}"
    rounded: "6px"
    padding: "0.25rem 0.625rem"
  card:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
    padding: "1.75rem"
  card-inset:
    backgroundColor: "{colors.panel}"
    rounded: "{rounded.inner}"
    padding: "1.25rem"
  input:
    backgroundColor: "{colors.night}"
    textColor: "{colors.ink}"
    rounded: "{rounded.sm}"
    padding: "0 0.875rem"
    height: "2.875rem"
  nav-link:
    textColor: "{colors.ink-3}"
    typography: "{typography.label}"
    rounded: "{rounded.sm}"
    padding: "0 0.75rem"
    height: "2.25rem"
  nav-link-hover:
    textColor: "{colors.ink}"
  panel:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink}"
    rounded: "{rounded.md}"
  panel-header:
    typography: "{typography.panel-title}"
    padding: "1rem 1.25rem"
  kpi-card:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink}"
    typography: "{typography.kpi-value}"
    rounded: "{rounded.inner}"
    padding: "1.125rem 1.25rem"
  table-header-cell:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink-3}"
    padding: "0.625rem 1.25rem"
  table-cell:
    textColor: "{colors.ink}"
    typography: "{typography.data}"
    padding: "0.625rem 1.25rem"
  input-compact:
    backgroundColor: "{colors.night}"
    textColor: "{colors.ink}"
    typography: "{typography.data}"
    rounded: "{rounded.sm}"
    padding: "0 0.75rem"
    height: "2.5rem"
  button-danger-ghost:
    backgroundColor: "transparent"
    textColor: "{colors.ink-3}"
    rounded: "{rounded.sm}"
    padding: "0 0.875rem"
    height: "2.25rem"
  button-danger-ghost-hover:
    textColor: "{colors.danger}"
  icon-button:
    backgroundColor: "transparent"
    textColor: "{colors.ink-3}"
    rounded: "6px"
    size: "2rem"
  side-nav-link:
    textColor: "{colors.ink-2}"
    typography: "{typography.label}"
    rounded: "6px"
    padding: "0 0.625rem"
    height: "2.25rem"
  side-nav-link-active:
    backgroundColor: "rgb(255 255 255 / 0.07)"
    textColor: "{colors.ink}"
  seg-tab:
    textColor: "{colors.ink-3}"
    typography: "{typography.label}"
    rounded: "7px"
    padding: "0 0.875rem"
    height: "2.25rem"
  seg-tab-selected:
    backgroundColor: "rgb(255 255 255 / 0.08)"
    textColor: "{colors.ink}"
  note:
    backgroundColor: "{colors.night-raised}"
    textColor: "{colors.ink-2}"
    typography: "{typography.meta}"
    rounded: "{rounded.inner}"
    padding: "0.75rem 1rem"
---

# Design System: UniHub

## Overview

**Creative North Star: "The Quiet Operating System"**

UniHub is a category-standard product landing executed at Linear's level of craft: a near-black surface, hairline white-alpha borders, Inter throughout, white primary buttons, and a single indigo accent that marks what is live. The world is deliberately quiet so that the product itself, shown as an illustrative skeleton frame, carries the story. Nothing is decorative for its own sake; every glow, dot and highlight is indigo because it means "this part is active".

Motion is the second material of this world, not a garnish. One signature curve (a long, soft expo-out) governs almost everything; the page has one authored moment (scattered module chips docking into the product frame's sidebar as the visitor scrolls), a self-running product frame that tours its own modules, and quiet one-shot reveals for sections. Loops breathe slowly and rest when off screen. Content never depends on scripts to become visible, and reduced motion shows the finished, docked state.

Density is calm: large section padding, centered hero, two-column splits on wide screens, generous line length limits. The illustrative frames use skeleton bars and real module names only; they never show invented data.

**Key Characteristics:**
- Near-black base (night) with two lifted tones (night-raised, panel) and white-alpha hairlines instead of colored borders.
- One accent, indigo, reserved for state and liveness: dots, checks, active slots, focus, the brand node.
- Inter at weight 600 with tight negative tracking for display; 400 at 1.6 for body.
- White (ink) primary buttons, ghost secondaries, pill chips for modules.
- Motion on one curve, `cubic-bezier(0.16, 1, 0.3, 1)`; reveals that are progressive enhancement; loops paused off screen; reduced motion lands on the end state.
- Brand mark: four strands converging into one indigo node.

### Motion System

Motion is a core part of this world. It follows these tokens and rules.

- **Signature curve** (`--ease: cubic-bezier(0.16, 1, 0.3, 1)`): a long expo-out used for almost every entrance, reveal, hover and indicator. `--ease-inout` (`cubic-bezier(0.65, 0, 0.35, 1)`) is only for back-and-forth loops (drift, bob, wave, breathe, typing, pulse, shake). `--ease-in` is defined but unused. Continuous rotations (CTA halo, spinner) are linear.
- **Duration bands:** state changes 120-200ms (color, border, press); components 240-520ms (underlines, tab and sidebar indicators, view swaps, role swaps); reveals 600-900ms; hero stage entrance 1300ms; ambient loops 1-22s. Tokens exist as `--dur-quick` 140ms, `--dur-std` 320ms, `--dur-slow` 700ms.
- **Stagger:** index-driven via `--i`, 35-110ms per item, usually after a 150-500ms lead.
- **Entrance vocabulary:** rise (translateY 10-28px plus fade), blur-rise (adds 4-10px blur; the hero headline arrives word by word at 70ms steps), scale-in (chips from 0.8), draw (SVG strokes via `pathLength="1"` and dashoffset), slide (translateX -12px).
- **Hero load order:** words from 80ms, lede at 520ms, buttons at 620ms, stage from 480ms (1300ms), chips from 900ms.

#### Motion Named Rules
**The Progressive Reveal Rule.** Scroll reveals hide content only under `.can-reveal` (set by the component) and only until the section gets `is-in` from the in-view observer (10% bottom inset). Without scripts or without IntersectionObserver, everything is visible. Reveals are one-shot.

**The Resting Loop Rule.** Every infinite animation pauses (`animation-play-state: paused`) while its section or frame lacks `is-visible`; the product tour also stops on hover and in hidden tabs.

**The End-State Rule.** Under `prefers-reduced-motion: reduce`, animations and transitions collapse to 1ms and one iteration, scroll behavior is instant, the hero shows the docked frame, and the product tour does not start. Reduced motion shows the finished state, never a blank one.

**The One Moment Rule.** Each page has at most one scroll-driven, authored moment; everything else is short reveals and quiet loops.

### Operate Surfaces

The authenticated workspaces (first: the Rectoría workspace) live in the same world with the volume turned down. The landing shows the product working; the workspace is the product working. Same night ladder, same hairlines, same Inter, same single indigo for selection and focus, but no ambient light, no reveals, no loops: a side navigation, a frosted top bar carrying the period selector, and pages built from panels, KPI cards, line charts and dense tables. Every number is real and is read against the previous period. Creation and editing open in place inside the panel that owns the data; nothing opens a modal.

#### Operate Motion
- **State changes** (120-200ms on the signature curve): row hover 120ms, chart marker growth 120ms, hover-revealed remove buttons 120ms, nav link and input border 140ms, segmented tabs 160ms, input focus halo 200ms.
- **Containers** (200-260ms): inline panels enter with the page motion at 200ms; the page itself at 240ms; the mobile drawer slides and its scrim fades at 260ms.
- **Page entrance** (240ms): every page fades in from a 6px rise, once. No staggers, no word-by-word or blur entrances, no section reveals.
- **Loading:** skeleton blocks shimmer (1.4s linear) only while data is in flight.
- **Reduced motion:** the global collapse to 1ms applies; nothing in a workspace depends on motion to be understood.

**The Quiet Workspace Rule.** On Operate surfaces motion only answers a state change or a page change. The 240ms page fade is the only entrance; there is no load choreography, no stagger and no ambient loop.

**The One Exception: first run.** The rectoría welcome (shown only while the institution has no faculties) is the single workspace surface that choreographs itself, because its whole subject is an empty panel filling in. It gets one rise-and-fade stagger (560ms on the signature curve, 48ms apart), example figures that count up once (900ms ease-out), a line that draws itself via `pathLength="1"` and a single slow indigo light behind the hero. It disappears for good the moment real data exists, so no daily view ever carries it.

## Colors

A monochrome near-black ladder with white-alpha lines and text, lit by a single indigo.

### Primary
- **Signal Indigo** (indigo): the only accent. Brand-mark node, chip dots, checked boxes, active schedule slots (as indigo-wash with an indigo inset line), in-scope role dots, indicator line icons, input focus border, text selection. Also the hue of every ambient light (hero drift, CTA halo, access-page glow, card spotlight) at 12-20% alpha.
- **Lifted Indigo** (indigo-bright): focus-visible outline (2px, 3px offset), input caret, the secondary lobe of ambient gradients.
- **Indigo Wash** (indigo-wash): filled-but-quiet surfaces inside illustrations: own chat bubble, active slots, tag and button skeletons.

### Neutral
- **Night** (night): page background, input fill, the fade at the bottom of the product frame.
- **Night Raised** (night-raised): cards, product frame body, role panel, tab track; bento cards run a vertical gradient from night-raised to night.
- **Panel** (panel): insets inside cards (bento visuals, frame cards, call stage), module chips at 88% alpha.
- **Hairline** (hairline): default borders, section dividers, list rules.
- **Hairline Strong** (hairline-strong): borders that must read: ghost buttons, frame outline, chips, inputs, hover state of hairline borders. Hover escalates further to white at 24-28% alpha.
- **Ink** (ink): primary text and the light button fill.
- **Ink 2** (ink-2): ledes, card body copy, secondary list text.
- **Ink 3** (ink-3): nav links at rest, footer, captions, out-of-scope items, placeholders.
- **Skeleton** (skeleton): placeholder bars and blocks in illustrative frames.

### Status
- **Danger** (danger): input error border, error message text, error focus halo at 18% alpha.
- **Success** (success): the drawn success check; success card border at 35% alpha.

### Data (Operate surfaces)
- **Series One** (series-1): the line of every single-series chart and the fill of inline meters in tables. Shares the indigo hue on purpose: a lone series is "the" figure, not a category.
- **Series Two** (series-2): a burnt orange that appears only as the second line of a two-series chart (billed vs collected). Chosen with a colorblind and contrast validator for the night-raised surface (all checks pass; 4.9:1 against night-raised).
- **Change tones:** success marks a change in the good direction, danger a change in the bad one, ink-2 a flat or neutral change, ink-3 a missing comparison. Status dots use success (active), danger (withdrawn) and lifted indigo (graduated), ink-3 otherwise.

### Named Rules
**The One Light Rule.** Indigo is the only chromatic color on a surface (status colors excepted, in forms and as data tones; see The Data Exception Rule). If something is indigo, it is live, selected, or the brand node; never use it for decoration or body text.

**The White-Alpha Line Rule.** Borders and dividers are white at 8% (hairline) or 14% (hairline-strong) alpha, never a gray hex and never a colored stroke outside state.

**The Data Exception Rule.** On Operate surfaces the only chroma beyond indigo is data: series-2 only as a chart's second line, success and danger only as change tones and status dots. Each is paired with a non-color carrier (arrow and signed text, the status word, a legend), and none is ever used for decoration or UI chrome.

## Typography

**Display Font:** Inter (with system-ui, -apple-system, sans-serif)
**Body Font:** Inter
**Label/Mono Font:** Inter; no mono face in use.

**Character:** One family, loaded as a variable font (opsz 14-32, weights 400-700) with `cv11` and `ss01` on globally. Hierarchy comes from weight 600 and tight negative tracking at large sizes, not from a second family.

### Hierarchy
- **Display** (600, clamp 2.75-4.75rem, 1.04, -0.035em): the hero headline only; max 14em, balanced wrapping.
- **Headline** (600, clamp 1.875-3rem, 1.1, -0.03em): section titles; max 18em, balanced. The access card title uses the same treatment at a fixed 1.75rem.
- **Title** (600, 1.25rem, -0.02em): bento card titles and the role scope line (-0.015em).
- **Lede** (400, clamp 1.0625-1.25rem, 1.55, ink-2): hero lede (max 34rem); section ledes use 1.0625rem, max 36rem, pretty wrapping.
- **Body** (400, 1rem, 1.6): running text.
- **Label** (500, 0.875rem): buttons (0.9375rem), nav links, chips, tabs, form labels. Small print in frames and tags drops to 0.8125rem or 0.75rem, never below 0.6875rem (frame weekday labels).

### Named Rules
**The One Family Rule.** Inter carries every role. New surfaces get hierarchy from weight (400/500/600) and tracking, never from a second typeface.

**The Sentence Case Rule.** No uppercase labels, no tracked-out small caps, no eyebrow lines above headings. Headings stand on their own.

### Operate Hierarchy
- **Page title** (600, 1.5rem, 1.2, -0.025em): one per page, above a one-line ink-3 description at 0.875rem; a breadcrumb (0.8125rem, ink-3 with ink-2 links) may sit above it.
- **KPI value** (600, clamp 1.375-1.75rem, 1.15, -0.03em, tabular): the headline figure of a KPI card; a unit sits beside it at 0.875rem 500 in ink-3.
- **Panel title** (600, 0.9375rem): panel headers; an optional ink-3 line at 0.8125rem below.
- **Data** (400, 0.875rem, tabular): table cells and form controls. Table headers drop to 0.75rem 500 ink-3.
- **Meta** (400, 0.8125rem): KPI labels (500, ink-3), deltas, notes, form labels (500, ink-2), errors, footers. Secondary lines (emails under names, hints, semester labels) use 0.75rem; chart axes use 11px.

**The Tabular Figures Rule.** Every figure that can be compared (KPI values, deltas, table cells, chart axes and tooltips, page counts) uses tabular numerals, and numeric table columns are right-aligned so digits stack.

## Layout

A single centered container (`min(100% - 3rem, 72rem)`) holds everything. The sticky header is 4rem tall (`--nav-h`); sections carry `scroll-margin-top` equal to it. Sections stack with clamp(4.5rem, 3rem + 5vw, 8rem) vertical padding and a hairline top border (none between hero and first section).

The hero is centered text (headline, lede, two buttons with a 0.75rem gap) above the full-width product frame stage, which sits clamp(4.5-7rem) below. Content sections use a two-column split at 900px and up (5rem gap, 3rem stacked) or a full-width title block followed by a grid. The bento grid is two columns at 900px with the first card spanning both, 1rem gap.

Responsive: at 720px and below, header section links hide (brand and "Entrar" remain), the product frame drops its sidebar and collapses to one column, module chips shrink, two-column list rows stack, role tabs scroll horizontally. Spacing rhythm is rem-based in steps of 0.25rem, clustering at 0.5, 0.75, 1, 1.25, 1.75, 2.5 and 3rem.

### Workspace (Operate)
The shell is a two-column grid: a sticky 15rem side navigation on night-raised with a hairline right edge, and a main column whose sticky 3.5rem top bar holds the university name and, right-aligned, the period selector. Content sits in an area capped at 82rem with 1.75rem top, 1.5rem side and 3rem bottom padding. A page is a single vertical grid with 1.5rem gaps: page header, optional notes, a KPI grid, a chart grid, then panels. KPI cards auto-fill at a 12.5rem minimum with 0.75rem gaps; charts sit three across from 1100px with 0.75rem gaps, stacked below. Panels pad 1.25rem (header 1rem by 1.25rem, footer 0.875rem by 1.25rem). Wide content (tables, the semester board) scrolls horizontally inside its panel; the page never scrolls sideways.

Responsive: at 960px and below the side navigation becomes a drawer (min(18rem, 85vw)) over a black 50% scrim, opened by a menu icon button in the top bar and closed by the scrim or Escape; the university name hides and the area padding drops to 1.25rem / 1rem / 2.5rem. At 600px and below KPI cards go two across, every form field and button in a form row takes the full width, and panels, inline panels and table cells tighten their side padding to 1rem. A skip link ("Saltar al contenido") moves focus to the content area.

## Elevation & Depth

Depth is mostly tonal: night, night-raised and panel step upward, and hairlines separate them. Shadows appear only on things that float above the page, and they are long, soft and black, never colored. Light, not shadow, is the atmosphere: large blurred indigo radial or conic gradients sit behind key moments at low alpha.

### Shadow Vocabulary
- **Stage lift** (`box-shadow: 0 40px 80px -30px rgb(0 0 0 / 0.8), 0 0 0 1px rgb(0 0 0 / 0.4)`): the product frame.
- **Card lift** (`box-shadow: 0 40px 80px -40px rgb(0 0 0 / 0.9)`): the access card.
- **Float** (`box-shadow: 0 14px 30px -14px rgb(0 0 0 / 0.9)`): floating module chips, with an 8px backdrop blur.
- **Inset line** (`box-shadow: inset 0 0 0 1px rgb(255 255 255 / 0.05)`): sliding highlights (tab indicator, sidebar indicator); indigo at 35% for active slots.
- **Focus halo** (`box-shadow: 0 0 0 4px rgb(91 115 255 / 0.2)`): around a focused input.
- **Compact focus halo** (`box-shadow: 0 0 0 3px rgb(91 115 255 / 0.18)`): focused inputs and selects on Operate surfaces.
- **Tooltip lift** (`box-shadow: 0 12px 30px -12px rgb(0 0 0 / 0.8)`): the chart tooltip, the only floating element inside a workspace page.

### Named Rules
**The Light Not Shadow Rule.** Atmosphere comes from blurred indigo light at 12-35% alpha behind content, never from colored shadows or glows on components.

**The Frosted Header Rule.** The header is transparent at the top and becomes night at 80% with `saturate(140%) blur(12px)` and a hairline bottom border once the page scrolls.

Workspaces are flat: panels and cards sit on night with hairlines and no shadow. The top bar is frosted (night at 85% with a 10px blur) and the mobile drawer floats over a black 50% scrim rather than casting a shadow. Table rows, hovered nav links and selected tabs lift by white alpha (2.5%, 4-7%, 8%), never by shadow.

## Shapes

Gently rounded rectangles with a nested ladder: outer cards and the product frame 12px, insets inside them 10px, buttons and inputs 8px, tab pills 7px, small tags and skeleton blocks 6px or 5px, checkboxes and skeleton bars 4px. Chips, quote pills and status dots are fully round. Every container carries a 1px white-alpha border. Chat bubbles use one tighter corner (10/10/10/4) to show direction.

**The Nested Radius Rule.** An element inside a bordered container takes a smaller radius than its parent (12 outside, 10 inside, 8 for controls).

On Operate surfaces the same ladder holds: panels 12px; KPI cards, notes, error states, skeleton blocks and the segmented track 10px; inputs, selects, buttons, pénsum subject cards and the chart tooltip 8px; segmented tabs 7px; nav links, icon buttons and the chart focus ring 6px; meters 3px; legend swatches 2px. Avatars and status dots are round, and the university short name is a hairline pill. A dashed border marks the one optional variant in the data (elective subjects).

## Components

### Buttons
Crisp, bright, and quick to respond.
- **Shape:** gently rounded (8px), min height 2.75rem (2.25rem small), 500 weight, 0.9375rem.
- **Light (primary):** ink fill, night text. On hover the fill goes pure white and a single diagonal sheen sweeps across once (700ms on the signature curve). A trailing arrow SVG nudges 2px right on hover.
- **Ghost (secondary):** transparent with a hairline-strong border; hover lifts the border to white 28% and adds a white 4% fill.
- **Press:** scales to 0.98 over 120ms.
- **Busy:** `aria-disabled`, progress cursor, 75% opacity, a 1rem spinner in night on the light fill.
- **Focus:** global 2px indigo-bright outline, 3px offset.

### Chips
- **Module chip:** pill, panel at 88% with 8px blur, hairline-strong border, float shadow, an indigo dot (0.4rem) before the name. Enters with a scale-up and bobs 5px on a 5.5s loop.
- **Question pill:** pill, hairline border, ink-2 text at 0.875rem; hover lifts border and text.
- **Tag:** 6px radius, white 5% fill, ink-2 at 0.8125rem; lists what a pillar contains.

### Cards / Containers
- **Corner Style:** 12px outer, 10px inset.
- **Background:** vertical gradient night-raised to night (bento), flat night-raised (role panel, frame); insets on panel.
- **Shadow Strategy:** none at rest; see Elevation for floating exceptions.
- **Border:** hairline; hairline-strong on hover.
- **Internal Padding:** 1.75rem (bento), 2rem (role panel, 1.5rem on small screens), 1.25rem insets, 1rem frame cards.
- **Pointer spotlight:** bento cards show a 420px indigo radial (12%) that follows the pointer on hover.

### Inputs / Fields
- **Style:** night fill, hairline-strong border, 8px radius, 2.875rem tall, 1rem text, indigo-bright caret, ink-3 placeholder; label above in 500 at 0.875rem.
- **Hover:** border to white 24%.
- **Focus:** border becomes indigo, plus a 4px indigo halo at 20% on the wrapper.
- **Error:** danger border, danger halo at 18%, message below in danger at 0.875rem with `role="alert"`; the field shakes once (380ms, decaying 6/5/3px).

### Navigation
- **Header:** sticky, brand mark left, section links (ink-3, 0.875rem) next to it, a small light button ("Entrar") pushed right. Links turn ink on hover while a 1px underline grows from the left (280ms). Frosted once scrolled.
- **Tabs:** a segmented track (night-raised, hairline border, 10px radius, 0.25rem padding) with one white-8% indicator that slides and resizes to the selected tab (460ms). Tabs are ink-3, ink when selected. Arrow keys, Home and End move selection.
- **Footer:** hairline top border, small brand mark, ink-3 at 0.875rem.

### Brand Mark
Four strands (outer two full, inner two at 55% opacity, 1.6 stroke, round caps) in currentColor converging from the left into one indigo node. With the "UniHub" wordmark in Inter 600, -0.015em. Sizes seen: 28 (header), 22 (footer), 20 (in-frame), 40 (access card, mark only).

### Product Frame (signature)
An illustrative app window: three neutral chrome dots, a 13rem sidebar listing the nine real modules, and a main area that changes view. Everything inside is skeleton bars, indigo-wash fills and real module names; a caption states it is illustrative with no real data. A bottom fade melts it into night.
- **Self-running tour:** every 3.4s it advances through Inicio, Horario, Tareas, Avisos, Reuniones. The sidebar highlight slides to the current module (520ms); the title and view enter with a blur-rise (420-520ms). Each view has its own small life: slots light up in a staggered wave, tasks tick themselves off, notices slide in with the newest pulsing, the meeting speaker's ring breathes.
- **It only runs when useful:** the tour advances only while the frame is on screen, not hovered, and the tab is visible. Under reduced motion it never starts and stays on Inicio.

### Scroll Docking (signature moment)
In the hero, nine module chips float scattered around the frame, which starts tilted back (rotateX 22deg, scale 0.94). Scroll progress `--p` runs from 0 to 1 over the first 55% of the viewport height. As it rises, the frame straightens to flat and full scale, and each chip travels to its own sidebar item (staggered 0.035 per chip, eased with a cubic in-out, shrinking by 18%) and fades as it arrives; the sidebar items fade in as their chips land, and the sidebar highlight appears last (from p 0.85). Scroll work is batched in one requestAnimationFrame. Targets are re-measured on resize and after fonts load. Reduced motion sets `--p` to 1: the docked product is shown and chips are hidden.

### Workspace Shell (Operate)
Calm, fixed chrome that never competes with the data.
- **Side navigation:** brand mark (24) with the university short name as a hairline pill (0.6875rem 600, ink-2); a role label (0.75rem 500, ink-3, sentence case); then links 2.25rem tall, 6px radius, 0.875rem ink-2 with a 1rem line icon in ink-3 (1.4 stroke, round caps). Hover: white 4% fill, ink text. Active (`aria-current="page"`): white 7% fill, ink text, icon in lifted indigo. Transitions 140ms.
- **User footer:** hairline top, a 2rem round avatar (indigo-wash fill, lifted-indigo initials at 0.75rem 600), name (0.8125rem 500) and email (0.75rem ink-3) truncated with ellipsis, and a sign-out icon button.
- **Top bar:** sticky, frosted, hairline bottom; university name in ink-2 at 0.875rem; the period selector right-aligned with an inline "Período" label (0.8125rem ink-3) and a compact select listing periods with data, newest first, the running one marked "(en curso)".
- **Mobile:** drawer slides in from the left (260ms), menu icon button with `aria-expanded`, Escape and scrim close it.

### KPI Card
One indicator, read in one glance.
- **Shape:** 10px radius, hairline border, night-raised, 1.125rem by 1.25rem padding, 0.375rem internal gap.
- **Content order:** label (meta 500, ink-3), value (KPI value, tabular) with optional unit, delta, optional hint (0.75rem ink-3) for an exact figure or a count that has no comparison.

### Delta
Change against the previous period, never readable by color alone.
- **Form:** a 0.75rem arrow (up, down, or a flat dash), the signed change, then "vs <period>" in ink-3; 0.8125rem, tabular. Percent changes read "+5,9 %", rate changes in points read "+1,3 pts", grades use two decimals.
- **Tone:** success when the change goes the good way, danger when it goes the bad way, ink-2 when flat or when the metric is neutral, ink-3 "Sin período anterior" when there is nothing to compare.
- **Direction semantics:** up is good by default. Desertion and outstanding balance are inverted (down is good). Professors with groups, billed amount and scholarships are neutral: they show direction without judgement.
- **In tables:** the delta follows the figure with a 0.75rem gap and never wraps.

**The Three Signals Rule.** A change always carries arrow, signed text and the comparison period; color only reinforces, and the good direction is decided per metric, never assumed.

### Line Chart
Evolution over periods, honest at small multiples.
- **Frame:** 180px tall SVG that tracks its container width (minimum 240px); one y-axis on the left with three ticks (bottom, middle, top), period labels below, hairline grid lines, 11px ink-3 tabular axis text.
- **Scale:** counts and money start at zero and round the top up to the next round number (1, 1.2, 1.5, 2, 2.5, 3, 4, 5, 6, 8 or 10 x 10^k) above 110% of the maximum. The ladder is deliberately fine: a coarser one sends a maximum of 5.302 all the way to 10.000 and leaves half the plot empty. Rates and grades fit the data around its middle, with a minimum visible span (0.5 for grades) so small variations are not drawn as cliffs.
- **Marks:** 2px lines with round joins; 8px markers (r 4) stroked 2px in night-raised so they cut through the line, growing to r 5 on the hovered period (120ms). Missing values break the line.
- **Color:** a single series is always series-1. Two series use series-1 then series-2 and get a legend (10px swatches, 2px radius, 0.8125rem ink-2); one series gets no legend, the panel title names it.
- **Reading:** pointer or focus selects the nearest period and draws a hairline-strong crosshair plus a tooltip (panel fill, hairline-strong border, 8px radius, tooltip lift) listing each series with its value; it flips to the left near the right edge. The plot is focusable: focus selects the last period, arrow keys step through periods, the focus ring is 2px lifted indigo.
- **Accessibility:** the plot is an image with the chart title as its label, and a visually hidden table carries every period and value.

**The One Axis Rule.** A chart has one y-axis and at most two series; series that need different scales go in separate charts.

### Data Table
Dense, aligned, scannable.
- **Cells:** data type (0.875rem, tabular), 0.625rem by 1.25rem padding (1rem sides on small screens), vertically centered, hairline row rules, row hover white 2.5% (120ms).
- **Header:** 0.75rem 500 ink-3, sticky, night-raised, hairline bottom. Sortable headers are bare buttons with `aria-pressed`; the active one turns ink.
- **Alignment:** numeric columns right-aligned; the first column keeps a 11rem minimum.
- **Links:** ink 500 without underline; hover lifted indigo with underline.
- **Person cell:** name over email (0.75rem ink-3).
- **Meter:** a 4rem by 6px track (white 6%, 3px radius) filled in series-1 by the row's share of the column maximum, followed by the figure.
- **Status:** a 0.4rem dot before the status word (0.8125rem).
- **Footer:** hairline top, 0.8125rem ink-3, tabular page count.
- **Empty:** a single muted row spanning the table, saying what is missing and where to create it.

**The Wrap Text, Not Figures Rule.** Names and text may wrap; headers, figures, meters and deltas never do. When the columns no longer fit, the table scrolls horizontally inside its panel.

### Forms (Operate)
Compact controls for data entry inside panels.
- **Field:** label above (0.8125rem 500, ink-2, 0.375rem gap); controls fill the field.
- **Input / select:** 2.5rem minimum height, 0.75rem side padding, hairline-strong border, 8px radius, night fill, 0.875rem ink, ink-3 placeholder. Hover: border to white 24%. Focus: indigo border plus the compact focus halo. Selects draw their own small ink-3 chevron.
- **Row:** fields sit in a wrapping row aligned to the bottom with 0.75rem gaps, the submit button at the end; on small screens each takes the full width.
- **Feedback:** errors below the row in danger at 0.8125rem with `role="alert"`; confirmations as a success line at 0.8125rem.

### Inline Panel and Confirm-in-place
Edit where the data lives.
- **Inline panel:** a create or edit form opens inside the owning panel, directly under its header: 1.25rem padding, white 1.5% fill, hairline bottom, entering with the page motion at 200ms. The toggle is a small ghost (or small light, for the page's main creation) button with `aria-expanded` whose label becomes "Cerrar".
- **Confirm-in-place:** destructive actions never fire on first press. A hover-revealed remove icon button (always visible on touch) is replaced in the same card by a small danger-ghost "Quitar" and a small ghost "No".

**The Inline Not Modal Rule.** Create, edit and confirm happen inside the panel that owns the data; workspaces have no modal dialogs.

### Buttons (Operate additions)
- **Small:** 2.25rem tall, 0 0.875rem, 0.875rem; panel-header actions are small ghost buttons.
- **Danger ghost:** transparent border and fill, ink-3 text; hover turns the text danger over a danger 8% fill. Only for the confirming press of a destructive action.
- **Icon button:** 2rem square, 6px radius, ink-3 1rem line icon; hover white 6% fill and ink. Always carries an `aria-label`.
- **Accent:** deep indigo fill (#4054d8, hover #4a5fe6) with white text commits inline forms ("Agregar al pénsum", "Guardar cambios"). The darker fill keeps the white label at 6.0:1 (5.2:1 on hover), passing AA; the brighter brand indigo stays for accents, focus and charts, never behind text.

### Segmented Tabs (Operate)
A static variant of the landing tabs: the same 10px night-raised track with 0.25rem padding, 2.25rem tabs at 7px, ink-3 to ink on hover, the selected tab filled white 8% (160ms). No sliding indicator. Used to switch a panel between peer lists (deans, directors, professors).

### Notes, Loading and Errors
- **Note:** night-raised strip with hairline border, 10px radius, 0.75rem by 1rem padding, meta text in ink-2 led by a 1rem lifted-indigo line icon. States a condition of the data (a running period, restricted access), never marketing.
- **Skeleton block:** 10px radius, skeleton fill with a white 10% shimmer, sized to the content it replaces (KPI cards, chart areas, table rows).
- **Empty state:** left-aligned, a 0.9375rem ink title over 0.875rem ink-2 text, 2rem by 1.25rem padding.
- **Error state:** danger 35% border, danger 6% fill, 10px radius, ink text, `role="alert"`, telling the user what to do next.

### Semester Board (pénsum)
Semesters as columns (minimum 13rem) that scroll horizontally inside the panel; the scroller is focusable with an inset 2px lifted-indigo ring. Each semester has a 0.75rem 500 ink-3 heading and a stack of subject cards: panel fill, hairline border, 8px radius, name at 0.8125rem 500, code and credits at 0.75rem ink-3. Electives take a dashed border and say "electiva" in text.

### Access Flow
The access card runs one decision at a time: email first, then either the password step or the activation step. Activation asks for the activation code (only when required, with a one-line hint), a new password with its rule as a hint, and a confirmation. Each step keeps the institutional email visible in the intro, offers "Usar otro correo" to go back, and uses the light block button whose busy label names the action ("Verificando", "Entrando", "Activando").

## Do's and Don'ts

### Do:
- **Do** use indigo only for live state, selection, focus and the brand node; keep everything else in the night and ink ladder.
- **Do** draw borders as white-alpha hairlines (8% default, 14% where they must read).
- **Do** animate on `cubic-bezier(0.16, 1, 0.3, 1)` and keep in-out easing for loops.
- **Do** gate every hiding reveal behind `.can-reveal` plus the in-view `is-in` class, and pause every loop off screen.
- **Do** show product structure with skeleton bars, indigo-wash fills and real module names, and label illustrative frames as having no real data.
- **Do** make the reduced-motion path land on the end state (docked, revealed, static).
- **Do** use white (ink) fill for the primary action and a hairline ghost for the secondary.
- **Do** show every change with arrow, signed text and "vs <period>", and set its good direction per metric (desertion and outstanding balance down; professors, billed and scholarships neutral).
- **Do** set figures in tabular numerals, right-align numeric columns, and let only text cells wrap.
- **Do** use series-1 for every single-series chart and add series-2 only as a second line with a legend.
- **Do** open create and edit forms inline under the owning panel's header, and confirm destructive actions in place.
- **Do** keep Operate motion to state changes (120-200ms) and the single 240ms page fade.

### Don't:
- **Don't** introduce a second accent hue or a second typeface.
- **Don't** put invented numbers, names or charts in illustrative frames.
- **Don't** hide content in a way that needs JavaScript to undo.
- **Don't** leave infinite animations running while they are off screen.
- **Don't** use colored drop shadows or hard offset shadows; depth is tonal plus long soft black shadows on floating elements only.
- **Don't** add uppercase eyebrows or kicker labels above headings.
- **Don't** bring back the retired portal world (WebGL field, Anybody/Hanken type, ember accent).
- **Don't** open modal dialogs on Operate surfaces.
- **Don't** give a chart a second y-axis or more than two series.
- **Don't** use series-2, success or danger as decoration or UI chrome; they encode data only.
- **Don't** stagger, reveal or loop anything on page load in a workspace.
