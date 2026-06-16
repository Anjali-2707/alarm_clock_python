from __future__ import annotations

import argparse
import json
import re
import sys
import time
from dataclasses import asdict, dataclass
from datetime import datetime, timedelta
from pathlib import Path
from typing import List, Optional


DEFAULT_ALARM_FILE = Path(__file__).with_name("alarms.json")
VALID_STATUSES = {"active", "cancelled", "triggered"}


class AlarmError(Exception):
    """User-friendly error for expected alarm clock failures."""


@dataclass
class Alarm:
    id: int
    time: str
    label: str = ""
    status: str = "active"

    def scheduled_at(self) -> datetime:
        return datetime.fromisoformat(self.time)


def load_alarms(file_path: Path = DEFAULT_ALARM_FILE) -> List[Alarm]:
    if not file_path.exists():
        return []

    try:
        content = file_path.read_text(encoding="utf-8").strip()
        if not content:
            return []

        data = json.loads(content)

    except json.JSONDecodeError as exc:
        raise AlarmError(f"Invalid JSON in {file_path}.") from exc
    except OSError as exc:
        raise AlarmError(f"Could not read {file_path}: {exc}") from exc

    if not isinstance(data, list):
        raise AlarmError(f"Invalid alarm file format. Expected a JSON list in {file_path}.")

    alarms = [validate_alarm_record(record) for record in data]
    validate_unique_ids(alarms)
    return alarms

    # return [validate_alarm_record(record) for record in data]

def validate_unique_ids(alarms: List[Alarm]) -> None:
    seen = set()

    for alarm in alarms:
        if alarm.id in seen:
            raise AlarmError(f"Duplicate alarm id found: {alarm.id}.")
        seen.add(alarm.id)

def save_alarms(alarms: List[Alarm], file_path: Path = DEFAULT_ALARM_FILE) -> None:
    try:
        file_path.parent.mkdir(parents=True, exist_ok=True)
        data = [asdict(alarm) for alarm in alarms]
        # file_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temp_path = file_path.with_suffix(file_path.suffix + ".tmp")
        temp_path.write_text(json.dumps(data, indent=2), encoding="utf-8")
        temp_path.replace(file_path)
    except OSError as exc:
        raise AlarmError(f"Could not save alarms to {file_path}: {exc}") from exc


def validate_alarm_record(record: object) -> Alarm:
    if not isinstance(record, dict):
        raise AlarmError("Invalid alarm record. Each alarm must be a JSON object.")

    required_fields = {"id", "time", "label", "status"}
    missing_fields = required_fields - set(record.keys())

    if missing_fields:
        raise AlarmError(f"Invalid alarm record. Missing fields: {', '.join(missing_fields)}.")

    alarm_id = record["id"]
    alarm_time = record["time"]
    label = record["label"]
    status = record["status"]

    if type(alarm_id) is not int or alarm_id <= 0:
        raise AlarmError("Invalid alarm record. Alarm id must be a positive integer.")

    if not isinstance(alarm_time, str):
        raise AlarmError("Invalid alarm record. Alarm time must be a string.")

    try:
        datetime.fromisoformat(alarm_time)
    except ValueError as exc:
        raise AlarmError(f"Invalid alarm record. Bad time value: {alarm_time}.") from exc

    if not isinstance(label, str):
        raise AlarmError("Invalid alarm record. Label must be a string.")

    if status not in VALID_STATUSES:
        raise AlarmError(
            f"Invalid alarm record. Status must be one of: {', '.join(sorted(VALID_STATUSES))}."
        )

    return Alarm(
        id=alarm_id,
        time=alarm_time,
        label=label,
        status=status,
    )


def parse_alarm_time(value: str, now: Optional[datetime] = None) -> datetime:
    now = now or datetime.now()
    value = value.strip().lower()

    if not value:
        raise AlarmError("Time value cannot be empty.")

    relative_match = re.fullmatch(r"in\s+(\d+)\s*([mh])", value)

    if relative_match:
        amount = int(relative_match.group(1))
        unit = relative_match.group(2)

        if amount <= 0:
            raise AlarmError("Relative time must be greater than 0.")

        if unit == "m":
            return now + timedelta(minutes=amount)

        if unit == "h":
            return now + timedelta(hours=amount)

    clock_match = re.fullmatch(r"([01]?\d|2[0-3]):([0-5]\d)", value)

    if clock_match:
        hour = int(clock_match.group(1))
        minute = int(clock_match.group(2))

        alarm_time = now.replace(hour=hour, minute=minute, second=0, microsecond=0)

        if alarm_time <= now:
            alarm_time += timedelta(days=1)

        return alarm_time

    raise AlarmError('Invalid time format. Use HH:MM, "in 10m", or "in 2h".')


def get_next_alarm_id(alarms: List[Alarm]) -> int:
    if not alarms:
        return 1

    return max(alarm.id for alarm in alarms) + 1


def add_alarm(
    time_value: str,
    label: str = "",
    file_path: Path = DEFAULT_ALARM_FILE,
    now: Optional[datetime] = None,
) -> Alarm:
    label = label.strip()

    if len(label) > 100:
        raise AlarmError("Label cannot be longer than 100 characters.")

    alarms = load_alarms(file_path)
    alarm_time = parse_alarm_time(time_value, now=now)

    if alarm_time <= (now or datetime.now()):
        raise AlarmError("Alarm time must be in the future.")

    alarm = Alarm(
        id=get_next_alarm_id(alarms),
        time=alarm_time.isoformat(timespec="seconds"),
        label=label,
        status="active",
    )

    alarms.append(alarm)
    save_alarms(alarms, file_path)

    return alarm


def find_alarm(alarms: List[Alarm], alarm_id: int) -> Alarm:
    for alarm in alarms:
        if alarm.id == alarm_id:
            return alarm

    raise AlarmError(f"Alarm {alarm_id} not found.")


def cancel_alarm(alarm_id: int, file_path: Path = DEFAULT_ALARM_FILE) -> Alarm:
    if alarm_id <= 0:
        raise AlarmError("Alarm id must be a positive integer.")

    alarms = load_alarms(file_path)
    alarm = find_alarm(alarms, alarm_id)

    if alarm.status == "cancelled":
        raise AlarmError(f"Alarm {alarm_id} is already cancelled.")

    if alarm.status == "triggered":
        raise AlarmError(f"Alarm {alarm_id} has already triggered.")

    alarm.status = "cancelled"
    save_alarms(alarms, file_path)

    return alarm


def snooze_alarm(
    alarm_id: int,
    minutes: int,
    file_path: Path = DEFAULT_ALARM_FILE,
    now: Optional[datetime] = None,
) -> Alarm:
    if alarm_id <= 0:
        raise AlarmError("Alarm id must be a positive integer.")

    if minutes <= 0:
        raise AlarmError("Snooze minutes must be greater than 0.")

    now = now or datetime.now()
    alarms = load_alarms(file_path)
    alarm = find_alarm(alarms, alarm_id)

    if alarm.status == "cancelled":
        raise AlarmError(f"Alarm {alarm_id} is cancelled and cannot be snoozed.")

    alarm.time = (now + timedelta(minutes=minutes)).isoformat(timespec="seconds")
    alarm.status = "active"

    save_alarms(alarms, file_path)

    return alarm


def format_alarms(alarms: List[Alarm]) -> str:
    if not alarms:
        return "No alarms found."

    lines = [
        f"{'ID':<5}{'Time':<22}{'Status':<12}Label",
        "-" * 55,
    ]

    for alarm in sorted(alarms, key=lambda item: item.id):
        scheduled_time = alarm.scheduled_at().strftime("%Y-%m-%d %H:%M")
        label = alarm.label or "-"
        lines.append(f"{alarm.id:<5}{scheduled_time:<22}{alarm.status:<12}{label}")

    return "\n".join(lines)


def ring_alarm(alarm: Alarm) -> None:
    label = alarm.label or f"Alarm {alarm.id}"

    print("\a", end="")
    print("\n" + "=" * 40)
    print(f"ALARM RINGING: {label}")
    print(f"Scheduled time: {alarm.scheduled_at().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 40)


def run_alarm_loop(file_path: Path = DEFAULT_ALARM_FILE, check_interval: int = 1) -> None:
    print("Alarm clock running. Press Ctrl+C to stop.")

    while True:
        alarms = load_alarms(file_path)
        now = datetime.now()
        changed = False

        for alarm in alarms:
            if alarm.status != "active":
                continue

            if alarm.scheduled_at() <= now:
                ring_alarm(alarm)
                alarm.status = "triggered"
                changed = True

        if changed:
            save_alarms(alarms, file_path)

        time.sleep(check_interval)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="A simple CLI alarm clock using JSON persistence."
    )

    parser.add_argument(
        "--file",
        default=str(DEFAULT_ALARM_FILE),
        help="Path to alarms JSON file. Defaults to alarms.json next to alarm.py.",
    )

    subparsers = parser.add_subparsers(dest="command", required=True)

    add_parser = subparsers.add_parser("add", help="Add a new alarm.")
    add_parser.add_argument(
        "time",
        help='Alarm time. Examples: 07:30, 23:15, "in 10m", "in 2h".',
    )
    add_parser.add_argument(
        "--label",
        default="",
        help="Optional alarm label.",
    )

    subparsers.add_parser("list", help="List all alarms.")

    cancel_parser = subparsers.add_parser("cancel", help="Cancel an active alarm.")
    cancel_parser.add_argument("id", type=int, help="Alarm id to cancel.")

    snooze_parser = subparsers.add_parser("snooze", help="Snooze an alarm.")
    snooze_parser.add_argument("id", type=int, help="Alarm id to snooze.")
    snooze_parser.add_argument(
        "--minutes",
        type=int,
        default=5,
        help="Snooze duration in minutes. Default is 5.",
    )

    subparsers.add_parser("run", help="Start the alarm checking loop.")

    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    file_path = Path(args.file)

    try:
        if args.command == "add":
            alarm = add_alarm(args.time, args.label, file_path)
            scheduled_time = alarm.scheduled_at().strftime("%Y-%m-%d %H:%M:%S")

            print(f"Added alarm {alarm.id} at {scheduled_time}.")
            if alarm.label:
                print(f"Label: {alarm.label}")

        elif args.command == "list":
            alarms = load_alarms(file_path)
            print(format_alarms(alarms))

        elif args.command == "cancel":
            alarm = cancel_alarm(args.id, file_path)
            print(f"Cancelled alarm {alarm.id}.")

        elif args.command == "snooze":
            alarm = snooze_alarm(args.id, args.minutes, file_path)
            scheduled_time = alarm.scheduled_at().strftime("%Y-%m-%d %H:%M:%S")
            print(f"Snoozed alarm {alarm.id} until {scheduled_time}.")

        elif args.command == "run":
            run_alarm_loop(file_path)

        return 0

    except KeyboardInterrupt:
        print("\nAlarm clock stopped.")
        return 0

    except AlarmError as exc:
        print(f"Error: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())