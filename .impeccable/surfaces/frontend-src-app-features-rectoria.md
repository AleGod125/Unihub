---
version: 1
slug: "frontend-src-app-features-rectoria"
primary_target: "frontend/src/app/features/rectoria"
related_targets: ["frontend/src/app/layout/app-shell"]
---

# Surface brief: rectoría workspace

Scope: authenticated workspace for the rector (`/rectoria/**`). Mode: Operate.
Audience: the rector of a Colombian university, at a desk, reviewing the institution between meetings; occasionally on a phone.
Task: understand the state of the university for a period against the previous one, drill into a faculty or program, appoint deans, maintain the pénsum, review people's performance and global finances.
Constraints: finances visible to the rector only (API-enforced); no invented claims; metrics are support for decisions, never automatic judgments about students.

## Direction

Inherits DESIGN.md (Linear-style world). Product UI vocabulary: fixed rem scale, side navigation + top bar with the period selector, KPI cards with change versus the previous period (arrow + signed text, color only as reinforcement, desertion/outstanding inverted), single-hue line charts with one y-axis, tooltips and a hidden data table, dense tables with figures right-aligned and tabular numerals, inline panels instead of modals for create/edit, skeletons while loading.
Motion: 150–250 ms state transitions only; no page-load choreography.
