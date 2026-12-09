# 0011. Protect the existing POST paths without rewiring Collections

Date: 2026-12-09. Status: accepted.

## Context

Removing the CSRF exemptions assumed a browser caller for the Collections ML
comparison POST (`cobranzas.api_ml_comparar_modelos`).
The current comparison instead renders in `ml_results_tab.html` from the
existing customer-results GET response; there is no POST caller in templates
or static code. The exemption string did not bypass the installed Flask-WTF
check for this route, though the chatbot blueprint exemption did.

## Decision

Remove both exemptions and keep the existing Collections UI and endpoint.
Require the CSRF token on direct POSTs to the endpoint, and migrate only the
three current browser POST callers, all in the chatbot. The shared helper
sends the token only in same-origin requests. Existing HTML POST forms already
have token fields and need no change.

## Alternatives

- Switch the existing comparison UI to the POST endpoint solely to exercise it.
- Remove the unused POST endpoint.

## Consequences

The Collections UI keeps its existing requests and behavior. Future browser
callers of the POST endpoint can use the same helper without changing its API.
