# Content Calendar Workflow Prototype (ASSESSMENT AUTO-040)

## Overview
A standalone Python prototype that converts approved content drafts into mock calendar records without connecting to real external platforms.

## Key Features
- **Input & Trigger:** Reads synthetic draft events from `data/sample_events.json`.
- **Validation & Deduplication:** Checks `event_id`, `status == "approved"`, non-empty `publish_date`, and ignores duplicate `event_id` entries.
- **Human Approval Gate:** Checks an explicit approval flag before writing to the mock calendar connector.
- **Mock Connector & Bounded Retries:** Simulates a mock calendar endpoint with up to 3 retries (`MAX_RETRIES = 3`) on temporary failures.
- **Secret Redaction & Structured Logging:** Masks sensitive fields (`api_token` -> `***REDACTED***`) and writes outputs to `output/calendar_records.json` and `output/workflow_logs.json`.

## Tools Used
- Python 3
- Standard library (`json`, `time`, `datetime`, `pathlib`)
- VS Code

## How to Run
```bash
python workflow.py
