# Power BI filters in the chat

Part of the optional Power BI feature; set it up first with
[`POWERBI_VISION_README.md`](POWERBI_VISION_README.md).

The agent can filter a report before it takes the screenshot, for example
"the sales report for March only". The server adds a `filter` query parameter
to the report URL, in the syntax of Power BI URL filters
(`Table/Column eq 'Value'`). Whether a filter takes effect depends on the kind
of URL: check Microsoft's
[URL filter documentation](https://learn.microsoft.com/en-us/power-bi/collaborate-share/service-url-filters)
for yours.

Tests cover how filter URLs are built (`tests/test_powerbi_filters.py`,
`tests/test_filter_logic.py`), not a real report.

## Describe a report's filters

The model needs the real table and column names. Store them in the report's
`available_filters` column; the KPIs page has no field for it, so set it from
Python, from the repository root:

```python
from dotenv import load_dotenv; load_dotenv()
from models import PowerBIReport

PowerBIReport.update_filters(1, {
    "Month": {"table": "Calendar", "column": "MonthName",
              "values": ["January", "February", "March"], "type": "string"},
    "Year": {"table": "Calendar", "column": "Year",
             "values": [2025, 2026], "type": "number"},
})
```

`get_powerbi_report_filters` returns this list to the model, so it can pick a
table, a column and a valid value.

## Filter format

`analyze_powerbi_report` takes an optional `filtros` object. Each entry is
one condition, and the conditions are joined with `and`.

```json
{
  "Month": {"table": "Calendar", "column": "MonthName", "value": "March", "operator": "eq"},
  "Region": {"table": "Geography", "column": "Region", "value": ["North", "South"], "operator": "in"}
}
```

gives `Calendar/MonthName eq 'March' and Geography/Region in ('North', 'South')`.

A short form, `{"Month": "March"}`, uses the name as both table and column
(`Month/Month eq 'March'`), so it works only when they match.

| Operator | Meaning |
|---|---|
| `eq`, `ne` | equal, not equal |
| `gt`, `lt`, `ge`, `le` | greater, less, at least, at most |
| `in` | one of a list |

Strings are quoted and their single quotes doubled; numbers and booleans are
written as is; `null` for no value.

## Code

- URL building: `ScreenshotService.build_powerbi_filter_url` and
  `_build_filter_expression` in `modules/chatbot/screenshot_service.py`.
- Tools: `analyze_powerbi_report` and `get_powerbi_report_filters` in
  `modules/chatbot/tools.py`.
- Databases created before 2026-12-09 need
  `python -m scripts.migrate_powerbi_filters` to add the
  `available_filters` and `embed_type` columns.
