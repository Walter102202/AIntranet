# 0001. Record decisions in docs/decisions

Date: 2026-12-09. Status: accepted.

## Context

Humans and coding agents work on this repository, often in parallel and
without each other's context. When something is unclear, waiting for an
answer blocks the work, and a decision made silently is lost: the next person
cannot tell whether it was deliberate.

## Decision

When something is unclear, decide, then record the decision in
`docs/decisions/NNNN-<slug>.md`, numbered in
order, with four sections: context, decision, alternatives, consequences.
Ask the maintainer only when the answer needs their credentials or money, or
changes what the product is.

A record is short: enough for someone with no context to understand why, six
months later. It uses absolute dates. When a later decision replaces an
earlier one, the new record says which, and the old one gets
"Status: superseded by NNNN".

## Alternatives

- Ask before deciding: safest per decision, but it blocks parallel work.
- Explain decisions only in commit messages: the history keeps them, but
  nobody finds them when reading the code.

## Consequences

Work does not stop on open questions. Reviewers can check each decision
against its stated reasons and reverse it with a new record.
