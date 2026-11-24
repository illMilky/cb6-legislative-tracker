# Universal Tracker Standard v1.0.0

## Contract
Each independent tracker MUST publish UTF-8 JSON at integration/latest.json conforming to schemas/1.0.0.json. Vendor the approved schema locally; pin its version. Existing native files, reports, schedules and history remain intact. No runtime dependency on another repository.

## Semantics
- tracker_id is stable and unique across trackers. IDs within sources, metrics, changes and events must be unique and stable; source_id references a declared source (nullable only for non-source errors).
- last_checked_at is the completed attempt time; last_successful_update is the most recent fully successful attempt, null before first success. UTC timestamps end in Z. Observation dates are source dates, not retrieval dates.
- healthy: required sources successfully checked; degraded: partial failure or required stale data; failed: no usable refresh. Retain last valid observations on failure; never convert failures into removals or no-change claims. Record sanitized errors. An empty changes array on failure does not mean no changes.
- Metrics: preserve units, source and observation date; previous_value is the prior comparable successful observation, delta is numeric difference in the same units or null. Missing values are null; stale values retain their last known value. Source-specific freshness rules must be documented.
- Changes: meaningful changes detected during the current attempt against previous successful source observations; stable IDs and record IDs; revisions distinguished from new records. Preserve change history separately.
- Events: date-only when time unknown; UTC when time known. End may be null; document date-only end conventions. Do not invent times. Keep separate meetings separate.
- data: domain-specific object; document its shape and retain original detail where permitted. Empty arrays mean no available entries; interpret with health and errors.
- Sources must be authorized and verifiable; respect licensing. No secrets or sensitive unnecessary data in exports.

## Operation
Use independently configurable GitHub Actions schedules and manual dispatch. Preserve native historical observations and reports; validate exports before atomic publication. On invalid export retain prior valid file and fail the workflow visibly. Monitor workflow failures separately because a terminated job cannot publish health. Keep mobile-friendly Markdown and source links. Use least privilege and private repositories. Test success, unchanged, partial failure, total failure, stale and missing data, duplicates and revisions.

## Governance
Breaking changes require a new major version and owner approval; compatible additions require a versioned schema and migration plan. Do not silently change meaning. Existing trackers adopt via additive adapters, not rewrites.
