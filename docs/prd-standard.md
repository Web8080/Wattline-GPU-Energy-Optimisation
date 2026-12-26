# Wattline comprehensive PRD standard

Author: Victor Ibhafidon
Licence: MIT
Governing standard for product specification in this repository.
Written in our own words. No third-party text is copied.

## The rule in one paragraph

17 independent documents, one per area, linked from a table of contents
in the README immediately after the dashboard picture. Problem and
evidence before solution. Every claim carries its basis. Unbuilt items
are labelled Customer deployment design or Roadmap. The repository check
fails if the table of contents, any document, any link, the HLD or the
LLD is missing.

## Lifecycle order

Product work runs in this order, and the documents are read in this order:

1. Determine: what outcome are we pursuing, and what is the market doing?
2. Discover: what is the real problem, and what evidence proves it?
3. Define: is this solution worth building, for whom, and how is it positioned?
4. Develop: how does the chosen solution become buildable, testable work?
5. Deliver: how is it priced, launched, measured and retired well?
6. Drive: how do stakeholders decide, and who owns each decision?


## Evidence discipline

- Problem and evidence before solution. No solution section is written
  until the problem, the people affected and the evidence are stated.
- Guided context capture before generation. Before drafting, separate what
  is Known, Assumed, Missing and Conflicting, recap it, and ask or tag
  only what remains unresolved. Never re-ask what was already supplied.
  Never pass a guess off as a fact.
- Inline gap tags. Every gap is tagged where it appears, not buried at
  the end: [Assumption] for plausible but unvalidated, [Open question]
  for unknown and needing discovery or a decision.
- Research claim labels. Every research claim is labelled Fact,
  Inference or Assumption, with its source. Vendor-reported figures stay
  labelled vendor-reported and are never restated as our results.
- Measurable value. Every value claim names a baseline, a target, an
  attribution method and kill criteria. Forecast costs and ROI are
  labelled forecasts with their assumptions. Measured, attributed and
  estimated figures are kept separate everywhere.
- No invented proof. No customers, users, revenue, testimonials, client
  wins, integrations, model performance or realised outcomes that do not
  exist. Simulated data and simulated integrations are labelled as such,
  separately from production ones.

## Decision discipline

- Adaptive decision ladder. At each decision point, present ranked
  recommendations, recommended first, each with trade-offs and
  use-this-when reasoning. The human decides. The document records the
  decision and the alternatives rejected.
- Cross-section consistency checks. After each document, check it against
  the earlier documents: buyer against pricing, scope against
  requirements, requirements against data model and system design,
  metrics against instrumentation, launch claims against implemented
  behaviour. Contradictions are tagged [Conflicting] until resolved.
- Requirement traceability. Every numbered requirement traces to its
  design document, its test and its release, in a traceability matrix in
  the appendices. A requirement with no test is not done. A test with no
  requirement is questioned.
- Review before sharing: name the weakest document and the top
  assumptions to validate.

## Documents

One document per area, numbered, under docs/:

1. Product definition: problem, vision, target customers, economic buyer,
   daily users, jobs to be done, value proposition, alternatives,
   differentiation.
2. Business case: market, manual-process cost, measurable value, baseline
   and target KPIs, pricing, implementation cost, ROI forecast with
   assumptions, pilot success and kill criteria.
3. Scope: MVP, later phases, explicit non-scope, assumptions,
   dependencies, constraints.
4. Users and workflows: personas, roles, permissions, journeys,
   end-to-end workflows, exception paths, human-approval points.
5. Functional requirements: numbered requirements, business rules, state
   transitions, notifications, reporting, acceptance criteria for every
   requirement.
6. UX and UI: information architecture, screens, components, loading,
   empty and error states, responsive behaviour, accessibility, design
   system.
7. Data model: entities, fields, types, keys, relationships, generated
   Mermaid erDiagram from the actual schema, dbdiagram DBML link for drag
   and zoom, ownership, provenance, retention, migration, simulated data
   labelled. The diagram is generated, never hand-edited, and a drift
   check fails CI if it diverges from the schema.
8. System design: High-Level Design as a Mermaid flowchart of services,
   components, database selection, communication, scalability and first
   bottleneck; Low-Level Design as a Mermaid classDiagram in UML style
   with main classes, key methods, design patterns actually used and
   relationships; components, APIs, events, queues, storage, capacity
   arithmetic, consistency per data type, scaling, failure recovery,
   deployment topology. Both diagrams accurate to the built code, updated
   in the same commit as any architecture change.
9. Integrations: each external system, authentication, data contract,
   synchronisation, idempotency, retries, rate limits, failure handling,
   simulated separated from production.
10. AI and ML strategy: use cases, model selection, training and
    evaluation data, quality thresholds, confidence handling, human
    escalation, prompt and model versioning, cost and latency limits,
    fallback, drift monitoring, audit evidence. Agents: approved tools
    only, explicit permissions, deny by default, human approval for
    sensitive actions. No language model where deterministic software or
    conventional ML is more appropriate.
11. Security, privacy and compliance: threat model, authentication,
    RBAC, tenant isolation, encryption, secrets, audit logging,
    retention, regulatory duties, customer prerequisites.
12. Non-functional requirements: performance, availability, durability,
    backup, RPO, RTO, observability, SLOs, accessibility, supported
    devices and browsers, each with a target or a gap tag.
13. Analytics and measurement: events, dashboards, KPI definitions,
    attribution method, pilot measurement, reporting cadence.
14. Delivery plan: roadmap, milestones, dependencies, owners, estimates,
    risks, decisions, open questions.
15. Testing and acceptance: unit, integration, end-to-end, security,
    load, accessibility and user-acceptance testing, release gates, what
    is not tested stated plainly.
16. Launch and operations: deployment, migration, onboarding, support,
    incident response, rollback, runbooks, commercial launch plan.
17. Appendices: glossary, competitor analysis, research sources,
    architecture decision records, change log, traceability matrix.

This standard is linked before the 17 documents.

## README rule

README order: title, live URL immediately under the title, logo,
dashboard picture, table of contents linking the standard and
all 17 documents, then the product narrative. The README also carries a
System design section with the HLD flowchart and LLD classDiagram, ASCII
drill-down diagrams for architecture and core workflow state machine, and
the generated data model erDiagram plus DBML link. No logo specification
or brand narration. No visible author footer in the product dashboard;
Author and Licence live in code headers, README and LICENSE.

## Enforcement

The repository check, run in CI, fails when: the table of contents is
missing or not immediately after the dashboard picture; any of the 17
documents is missing; any table-of-contents link does not resolve; the
HLD flowchart or LLD classDiagram is missing from the README; the data
model diagram or DBML drifts from the schema; script headers are missing;
em dashes, excluded wording or process-diary phrases appear.

## The test

An engineer can build it, a designer can design it, a tester can verify
it and a buyer can judge it, without guessing. If any of them must guess,
the gap is tagged [Assumption] or [Open question] until it is closed.

## Writing

Short, technical sentences. No process diary: no build dates, no
schedule or milestone narration, no deployment
incident stories, no task checklists. State what the system does, its limits and its
evidence basis. Commit messages are subject line only.
