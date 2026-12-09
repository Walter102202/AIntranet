# 0010. Deny unrecognized chatbot roles and tools

Date: 2026-12-09. Status: accepted.

## Context

The old discovery code offered common tools even for a role outside the four
defined by the application. The execution path used a separate dispatch map.
Power BI is now off by default (`POWERBI_ENABLED`), and nothing said how to
read a malformed flag value.

## Decision

Keep the four supported roles' allowlists and tool order as before. Offer no
tools to an unknown role, and return the same localized denial for unknown and
disallowed tools. Require an explicit `true` value for `POWERBI_ENABLED`
(ignoring case and surrounding whitespace); apply it to discovery and
execution. Keep the existing method-level checks and dispatch bindings.

## Alternatives

- Treat an unknown role as an employee, preserving the previous common tools.
- Opt into Power BI for other truthy spellings, or hide tools in discovery
  without also gating execution.

## Consequences

An unsupported role or flag value cannot silently grant access. An installation
that wants Power BI must enable it explicitly. Confirmed chat actions go
through the same policy, checked again when they run.
