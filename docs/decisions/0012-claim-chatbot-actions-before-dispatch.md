# 0012. Claim chatbot actions before dispatch

Date: 2026-12-09. Status: accepted.

## Context

A confirmation can arrive from two tabs or at the expiration boundary. The
existing write tools commit through their own database calls, and the dispatcher
wraps both successful and failed tool returns in a successful dispatch envelope.

## Decision

Use MySQL's clock for expiry and one conditional update as the decision point.
Commit the claim before dispatch so only one request can run the tool. If the
claim loses, mark an elapsed pending row expired with a guarded update and then
re-read to distinguish expiry from a prior decision. Reload the owner's active
account for the current role; the tool dispatcher owns authorization. Persist
the actual tool result, not the dispatch envelope, and attach the execution
audit to the corresponding completion message.

## Alternatives

- Check in Python and update unconditionally: two requests can both pass the
  check, and application and database clocks can disagree.
- Retry an incomplete dispatch or wrap every downstream tool in a shared
  transaction: retries can duplicate an already committed write, and a shared
  transaction would require redesigning the existing tool adapters.

## Consequences

Writes are at most once per pending action. A crash or persistence failure
after the claim can leave a confirmed record without a result; it must not be
retried automatically. A failed tool is a handled confirmation, not a successful
write. The response, history and audit distinguish the two.
