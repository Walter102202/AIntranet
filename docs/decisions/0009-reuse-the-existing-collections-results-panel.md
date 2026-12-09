# 0009. Reuse the existing Collections results panel

Date: 2026-12-09. Status: accepted.

## Context

Two Collections routes rendered missing templates. The main ML tab and the
standalone ML route describe the same results, but the main tab never received
its active-model count. A legitimate missing result also triggered a generic
JavaScript error instead of the existing empty state.

## Decision

Restore the localized shared error view and wrap the existing ML panel for the
standalone route. Supply the active-model count to both views, use the
existing translated empty state on HTTP 404, and escape API-provided text at
the panel's existing HTML rendering boundary.

## Alternatives

- Drop the standalone route or redirect it to the main Collections dashboard.
- Duplicate the ML panel or change the API's status codes and payload shape.

## Consequences

Bookmarks and permissions are preserved. The main tab adds one model lookup;
both views render the same localized panel without duplicating its renderer.
