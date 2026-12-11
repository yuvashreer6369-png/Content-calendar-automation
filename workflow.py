import json
import time
from datetime import datetime, timezone
from pathlib import Path

BASE_DIR = Path(__file__).parent
INPUT_FILE = BASE_DIR / "data" / "sample_events.json"
OUTPUT_DIR = BASE_DIR / "output"
CALENDAR_OUT = OUTPUT_DIR / "calendar_records.json"
LOGS_OUT = OUTPUT_DIR / "workflow_logs.json"
MAX_RETRIES = 3


def now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def redact_secrets(event: dict) -> dict:
    safe_event = dict(event)
    if "api_token" in safe_event:
        safe_event["api_token"] = "***REDACTED***"
    return safe_event


def validate_event(event: dict, seen_ids: set) -> tuple[bool, str]:
    event_id = event.get("event_id", "")
    status = event.get("status", "")
    publish_date = (event.get("publish_date") or "").strip()

    if not event_id:
        return False, "REJECTED: missing event_id"
    if event_id in seen_ids:
        return False, f"DUPLICATE_IGNORED: {event_id} already processed"
    if status != "approved":
        return False, f"REJECTED: status is '{status}' (must be 'approved')"
    if not publish_date:
        return False, "REJECTED: missing publish_date"

    return True, "VALID"


def transform_to_calendar_record(event: dict, index: int) -> dict:
    return {
        "calendar_id": f"cal_rec_{index:03d}",
        "source_event_id": event["event_id"],
        "draft_id": event["draft_id"],
        "title": event["title"],
        "channel": event.get("channel", "General"),
        "scheduled_date": event["publish_date"],
        "calendar_status": "scheduled_mock",
        "created_at": now_iso(),
    }


def mock_calendar_connector(record: dict, attempt: int) -> bool:
    if record["source_event_id"] == "evt_101" and attempt == 1:
        raise TimeoutError("Mock calendar service timed out (simulated)")
    return True


def save_with_bounded_retries(record: dict, logs: list) -> tuple[bool, int, str]:
    for attempt in range(1, MAX_RETRIES + 1):
        try:
            mock_calendar_connector(record, attempt)
            logs.append({
                "timestamp": now_iso(),
                "event_id": record["source_event_id"],
                "level": "INFO",
                "status": "SAVED_TO_MOCK_CALENDAR",
                "attempt": attempt,
                "calendar_id": record["calendar_id"],
            })
            return True, attempt, "SAVED_TO_MOCK_CALENDAR"
        except Exception as exc:
            msg = f"Mock connector attempt {attempt}/{MAX_RETRIES} failed: {exc}"
            print(f"[RETRY {attempt}/{MAX_RETRIES}] {record['source_event_id']} failed: {exc}")
            logs.append({
                "timestamp": now_iso(),
                "event_id": record["source_event_id"],
                "level": "WARN",
                "status": "RETRY",
                "attempt": attempt,
                "detail": msg,
            })
            if attempt < MAX_RETRIES:
                time.sleep(0.5)

    logs.append({
        "timestamp": now_iso(),
        "event_id": record["source_event_id"],
        "level": "ERROR",
        "status": "FAILED_AFTER_MAX_RETRIES",
        "attempts": MAX_RETRIES,
    })
    return False, MAX_RETRIES, "FAILED_AFTER_MAX_RETRIES"


def main():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

    with open(INPUT_FILE, "r", encoding="utf-8") as f:
        events = json.load(f)

    seen_ids = set()
    calendar_records = []
    logs = []
    human_approved = True

    for event in events:
        safe_view = redact_secrets(event)
        event_id = event.get("event_id", "")
        is_valid, reason = validate_event(event, seen_ids)

        if not is_valid:
            print(f"[SKIPPED/REJECTED] {event_id} -> {reason} | data={safe_view}")
            logs.append({
                "timestamp": now_iso(),
                "event_id": event_id,
                "level": "INFO" if reason.startswith("DUPLICATE") else "WARN",
                "status": reason,
                "payload": safe_view,
            })
            continue

        seen_ids.add(event_id)

        if not human_approved:
            print(f"[PAUSED] {event_id} -> waiting for human approval")
            logs.append({
                "timestamp": now_iso(),
                "event_id": event_id,
                "level": "INFO",
                "status": "PENDING_HUMAN_APPROVAL",
                "payload": safe_view,
            })
            continue

        record = transform_to_calendar_record(event, len(calendar_records) + 1)
        ok, attempts_used, outcome = save_with_bounded_retries(record, logs)

        if ok:
            calendar_records.append(record)
            print(f"[SUCCESS] {event_id} -> {outcome} in {attempts_used} attempt(s) | record={record}")
        else:
            print(f"[ERROR] {event_id} -> {outcome} | data={safe_view}")

    with open(CALENDAR_OUT, "w", encoding="utf-8") as f:
        json.dump(calendar_records, f, indent=2)

    with open(LOGS_OUT, "w", encoding="utf-8") as f:
        json.dump(logs, f, indent=2)

    print(f"\nSaved {len(calendar_records)} calendar record(s) to {CALENDAR_OUT}")
    print(f"Saved {len(logs)} log entry(ies) to {LOGS_OUT}")


if __name__ == "__main__":
    main()