# 0013. Restore and clear pending chatbot actions

Date: 2026-12-09. Status: accepted.

## Context

History returns a flat list of open proposals, with no assistant message ID.
Clearing history deletes the messages but keeps the session active; without an
explicit policy, outstanding proposals reappear on reload after being cleared.

## Decision

On reload, show pending cards beneath the latest visible assistant message or
in a standalone assistant bubble if there is none. Keep each summary in the
language in which it was proposed. Clearing history cancels all open proposals
for that owner and session before deleting the messages. Starting a new
conversation still archives the previous session; an already open tab can
decide an archived proposal until its TTL, but it is not returned in the new
session's history.

## Alternatives

- Store a message pointer for each proposal: exact placement after reload, but
  it adds schema and API changes for a display preference.
- Leave proposals live after clearing, or delete their rows: the former
  resurrects cleared UI; the latter loses the terminal decision and changes a
  stale tab's response from 409 to 404.

## Consequences

Multiple outstanding cards can share an assistant bubble after reload. A stale
tab cannot execute a cleared proposal unless its confirmation claimed the row
before the clear operation. Switching locale translates the controls and new
outcome text, not summaries already stored as conversation content.
