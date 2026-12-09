# 0006. Negotiate and remember interface language

Date: 2026-12-09. Status: accepted.

## Context

The UI is in English and Spanish. The language comes from the user's choice
stored in the session, then the browser's Accept-Language, then English. Werkzeug's exact-match pass can pick lower-quality
`en` over preferred `es-CL` if only bare language codes are offered. Logout
clears the session, and the language switch takes its return target from the
referrer.

## Decision

Make regional forms of supported languages eligible for Werkzeug's
`best_match`, then store or return only the canonical code. Preserve only a
valid explicit language choice across logout; still clear the auth session.
Accept HTTP(S) referrers for the current host and return only a safe local path
and query; fall back to `/` for missing, malformed, or unsafe destinations.

## Alternatives

- Match only bare codes and accept the lower-priority English result.
- Forget the explicit choice on logout, or store it in a separate cookie.
- Redirect to the raw referrer or accept a caller-supplied return URL.

## Consequences

A preferred regional language wins without another catalog. The language
switch neither restores authentication after logout nor changes hosts.
Only the path and query are preserved; fragment identifiers are not.
