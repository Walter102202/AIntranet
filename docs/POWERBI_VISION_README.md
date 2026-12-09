# Power BI reports in the chat

Optional and off by default. When it is on, the chat agent can list the
Power BI reports registered in the intranet and answer questions about one:
the server opens the report in a headless browser, takes a screenshot and
sends it to a vision-capable model. Filters are covered in
[`POWERBI_FILTERS_GUIDE.md`](POWERBI_FILTERS_GUIDE.md).

No test opens a real report or calls a vision model.

## Turn it on

The Docker image does not include Playwright, so run the app outside Docker
(see "Run the app" in [`AGENTS.md`](../AGENTS.md)) and add:

```bash
pip install -r requirements-powerbi.txt
python -m playwright install chromium
```

Then set, in `.env`:

```bash
POWERBI_ENABLED=true
LLM_API_KEY=your-key
LLM_MODEL=gpt-5.1        # any model with vision and function calling
# GPT-5.1 only: reasoning effort for the image call (default low).
LLM_VISION_REASONING_EFFORT=low
```

With `POWERBI_ENABLED` anything other than `true`, the three Power BI tools
are neither offered to the model nor run, and `/kpis/screenshot/<id>` answers
404.

## Add a report

Sign in as `admin`, open **KPIs** and create a report: title, description,
category and the report's URL. The headless browser does not sign in to
Power BI, so the URL must open without a login, for example a **Publish to
web** link.

## Use it

Every role can use the Power BI tools when they are on. Ask the agent, for
example:

- "Which Power BI reports do we have?" (`list_powerbi_reports`)
- "Summarize the KPIs in the sales report." (`analyze_powerbi_report`)
- "Which month had the highest sales in report 2?"

The analysis answers in the user's language. These tools only read, so they
run without a Confirm step.

## How it works

1. `analyze_powerbi_report` in `modules/chatbot/tools.py` loads the report
   and refuses it if it is inactive.
2. `ScreenshotService.capture_powerbi_report` in
   `modules/chatbot/screenshot_service.py` opens the URL in headless Chromium
   at 1920x1080, waits for the page to load (30 s timeout) and 8 s more for
   the visuals, and takes a full-page screenshot. Images over 5 MB are resized
   and saved as JPEG.
3. `LLMClient.chat_completion_with_vision` in `modules/chatbot/llm_client.py`
   sends the image with the report's title, description and the question.
4. The tool returns the model's analysis to the chat.

Screenshots are not stored. They are sent to the model provider you set in
`LLM_API_BASE`.

## Troubleshooting

- **"No module named playwright"**: install `requirements-powerbi.txt`.
- **"Executable doesn't exist"**: run `python -m playwright install chromium`.
- **Timeouts or a blank analysis**: open the URL in a private browser window;
  if it asks for a login, the headless browser sees the login page too.
- **Test the capture alone**: signed in, open `/kpis/screenshot/<report id>`.
  It returns JSON with the screenshot in base64, or the error.
