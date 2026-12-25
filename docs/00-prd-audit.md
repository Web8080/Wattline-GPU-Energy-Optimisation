# Wattline PRD audit

Author: Victor Ibhafidon
Licence: MIT
Date: 25 December 2026

Status labels used throughout: Implemented in this release, Customer
deployment design, Roadmap. This audit records the documentation state
before the 25 December 2026 fill, what the fill adds, and what honestly
remains open. No customers, users, revenue or realised outcomes exist yet.

## Before state

Four documents existed: product-requirements (508 words),
architecture-security-api (1,031 words), commercial-launch-plan (368 words)
and competitive-analysis (395 words), plus a 3,733-word README. Strengths
already present: a generated Mermaid erDiagram with a dbdiagram DBML file
and drift check, ASCII architecture and state machine drill-downs, basis
labelling (measured, attributed, estimated, unavailable), security and API
detail, commercial arithmetic labelled as assumptions, and competitive
analysis with unverified items listed. Gaps: no independent documents for
most of the 17 PRD areas, no numbered functional requirements with
acceptance criteria, no UX document, no non-functional requirements
document with targets, no analytics, delivery, testing or launch
documents, no traceability matrix, no architecture decision records, no
Known, Assumed, Missing, Conflicting summary, no self-assessment, and the
README had no table of contents and no Mermaid high-level or low-level
system design diagrams.

## Audit table: 17 areas

| # | Area | Before | Gap | Action in this fill | Remaining |
|---|---|---|---|---|---|
| 1 | Product definition | Part of product-requirements | No standalone definition | Independent document 01 | Roadmap: pricing validation |
| 2 | Business case | Commercial plan, 368 words | Thin, arithmetic only | Independent document 02 | [Open question] willingness to pay |
| 3 | Scope | Non-scope list only | No in/out boundary detail | Independent document 03 | Roadmap: Slurm, AMD, Intel |
| 4 | Users and workflows | Buyer and users named | No workflow detail | Independent document 04 | Customer deployment design: SSO roles |
| 5 | Functional requirements | Unnumbered status table | No IDs or acceptance criteria | Document 05, FR groups FR-01 to FR-15 expanded | Roadmap items stay labelled |
| 6 | UX and UI | Dashboard described in README | No UX document | Independent document 06 | [Assumption] operator task fit untested with users |
| 7 | Data model | erDiagram plus DBML, generated | No narrative document | Document 07 around generated artefacts | Customer deployment design: PostgreSQL |
| 8 | System design | ASCII drill-downs | No HLD or LLD Mermaid | Document 08, HLD and LLD added | Customer deployment design: node agent |
| 9 | Integrations | Section in architecture doc | No standalone contract | Independent document 09 | Roadmap: facility meter, Slurm |
| 10 | AI and ML strategy | Short section, deterministic logic | No strategy document | Independent document 10 | Roadmap: models never override envelopes |
| 11 | Security, privacy, compliance | Strong section in architecture doc | No standalone document | Independent document 11 | Customer deployment design: mTLS, signed policy |
| 12 | Non-functional requirements | Short paragraph | No targets | Document 12 with targets | [Assumption] targets unproven at fleet scale |
| 13 | Analytics and measurement | Pilot criteria listed | No KPI or event definitions | Document 13 in this fill | Roadmap: facility reconciliation |
| 14 | Delivery plan | Build week in README | No plan document | Document 14 in this fill | Finish gate 28 December 2026 |
| 15 | Testing and acceptance | Test count in README | No strategy or gates | Document 15 in this fill | Roadmap: hardware, load, penetration tests |
| 16 | Launch and operations | Runbook section in README | No operations document | Document 16 in this fill | Customer deployment design: Kubernetes |
| 17 | Appendices | None | No glossary, ADRs, traceability | Document 17 in this fill | Kept current with each release |

## Known, Assumed, Missing, Conflicting

Known: the evaluation build is Implemented in this release with simulated
telemetry, 128 simulated GPUs, deterministic logic, basis labelling, deny
by default control on a simulated actuator, and 72 automated tests. The
live demo is on Cloudflare Pages by direct upload. No real GPU has been
measured or controlled.

Assumed: [Assumption] power-constrained operators value auditable,
administrator-governed control enough to pilot read-only first.
[Assumption] counter-delta energy plus declared attribution is trusted
enough to price on after a measured pilot. [Assumption] the commercial
arithmetic inputs are illustrative only.

Missing: real hardware evidence, customer discovery evidence, pricing
tests, facility meter reconciliation, load and penetration test results,
and independent verification of reference vendor claims.

Conflicting: none found inside the repository. Where vendor-reported
figures exist they are labelled vendor claims and never used as Wattline
results, so no conflict is imported into Wattline claims.

## Self-assessment

Strongest: basis labelling discipline, generated data model with drift
check, deny-by-default policy with guardrails and rollback, and test
coverage of the simulated paths. Weakest: zero real-hardware or customer
evidence, so every value claim rests on simulation and labelled
assumptions; UX and non-functional targets are unvalidated with operators.

Top assumptions to validate: operators will enable bounded control after
an observe-first pilot; attribution coverage is high enough to price on;
measured savings survive a matched baseline with a confidence interval
excluding zero. Next step: pass the 28 December 2026 finish gate, then
seek one read-only pilot on a subset of nodes before any control claim.
