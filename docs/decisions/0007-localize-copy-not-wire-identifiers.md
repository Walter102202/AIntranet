# 0007. Localize copy, not wire identifiers or stored content

Date: 2026-12-09. Status: accepted.

## Context

When the UI became bilingual, the text the model reads became English, while
identifiers, schema values and the contracts that the security and
confirmation code relies on had to stay stable. Some existing tool names
and argument keys are Spanish, including `buscar_cliente` and
`request_vacation.fecha_inicio`. Existing enum displays mix bare codes and
prose labels, and some pages display database or provider content.

## Decision

Translate model instructions and schema descriptions to English. Keep tool and
argument identifiers, enum values, SQL, form values, response keys, and CSS
hooks unchanged. Translate enum labels at the presentation boundary and leave
unknown values untouched. Put JavaScript copy in the Flask-Babel catalog using
stable keys and named placeholders. Keep date formats and stored/user-authored
content as-is. Treat unexpected chatbot HTTP exceptions as localized generic
errors; keep diagnostic details in server logs instead of the JSON response.

## Alternatives

- Rename model-facing identifiers, or add aliases and adapters, as part of
  the translation.
- Translate stored data or change date formatting with the interface language.
- Maintain a separate JavaScript translation file or expose exception details
  as user-facing text.

## Consequences

Later changes can reuse the existing tool contracts and add their own
messages to the same catalog. A language switch does not rewrite old chat messages,
database records, vendor content, or technical codes used by the model.
An explicit form-copy correction takes precedence over preserving wording
that promised email delivery or stated the wrong password minimum.
