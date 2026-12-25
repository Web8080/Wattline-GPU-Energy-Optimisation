# Wattline UX and UI

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026
Status: Implemented in this release as the dashboard at https://wattline.pages.dev/ on simulated telemetry. Customer deployment design and Roadmap items are labelled where they appear.

## Information architecture

A persistent banner states that telemetry is simulated, no real hardware is controlled, and measured, attributed and estimated figures are labelled separately. A left sidebar carries the brand, navigation and a control-state side card. The main area carries the view title, subtitle and a viewer, operator and admin role selector. Navigation views, in order, are Overview, Fleet, Attribution and cost, Recommendations, Policy and control, Budgets and alerts, Benchmark and Audit. There is no visible author footer in the interface.

## Screens by view

Overview shows KPI cards, a fleet power chart and a basis legend. Fleet is a searchable table with class filter and per-GPU power, utilisation, cap and state, with idle, protected and saturated named in text. Attribution and cost shows workload and tenant energy, share, cost, estimated carbon, idle as its own line, receipts, tenant filter and tariff inputs. Recommendations is an exception queue with estimated effect, method, confidence, risk and approve or dismiss actions. Policy and control shows the envelope form, canary scope, apply and rollback controls and result messages. Budgets and alerts shows percent-used bars, status, acknowledgement, admin budget saving and evidence downloads. Benchmark shows the A/B result, ceiling replay chart with simulation disclosure, and saved runs. Audit shows event history.

## States and feedback

Every figure carries its basis tag. Denied actions explain the reason in place and are written to Audit. Buttons disable when the selected role cannot perform the action, for example evidence export below operator. Empty, warning, projected breach and breached budget states are named in words, not colour alone. [Assumption] Operators read basis tags before acting, so tags sit beside values rather than in a footnote. [Open question] Should a customer deployment add saved views per team? That is Roadmap, not implemented.

## Accessibility

Implemented: labelled navigation landmark, aria labels on role selector, search, filters and charts, note role on the banner, status roles on result messages, visible focus outlines, and state in text alongside colour. Customer deployment design: a full accessibility audit against the operator standard, including keyboard order through every control and chart data tables as a text alternative.

## Responsive behaviour

Above 900px the sidebar is 238px with four KPI columns. At or below 900px the shell stacks, navigation wraps, the side card hides and grids narrow. At or below 520px KPI grids become one column. Tables scroll inside their cards. Click-through tested at desktop and mobile widths.

## Design tokens as implemented

Tokens are defined in web/styles.css: navy #111F51 and navy-2 #1B2C6B for sidebar, headings and primary buttons, teal #19CEDA for accents, pills and focus outline, teal-dark #0B6E77 for attributed tags and budget bars, ink #17203A body text, muted #5A657D secondary text, line #D9DEEA borders, surface #FFFFFF cards, background #F3F5FA, good #0B6E4F, warn #9A5B00, bad #A61C1C, and a 12px radius. Type is Segoe UI with system fallbacks. Basis tags use tinted backgrounds: measured green tint, attributed teal tint, estimated amber tint, unavailable red tint.

## Known, Assumed, Missing, Conflicting

Known: the eight views, tokens and breakpoints above match the shipped dashboard. Assumed: [Assumption] a sidebar layout suits operators working at desktop width first. Missing: [Open question] dark mode and per-tenant branding, both Roadmap. Conflicting: density of evidence versus glanceability, resolved by KPI cards first and receipts one level down.
