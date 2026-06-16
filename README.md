# Python CLI Alarm Clock

A simple command-line alarm clock built with Python standard library only.

This project was designed as a realistic MVP for a Senior Software Engineer assignment. It focuses on clear CLI design, JSON persistence, input validation, and a simple run loop without using any external dependencies, database, web UI, or background service.

---

## Features

* Add alarms using absolute time.
* Add alarms using relative time.
* List all alarms.
* Cancel an alarm.
* Snooze an alarm.
* Run a simple alarm checking loop.
* Store alarms locally in a JSON file.
* Validate user input and corrupted JSON data.
* Uses Python standard library only.

---

## Tech Used

This project uses only Python built-in modules:

* `argparse` for CLI commands
* `datetime` for time handling
* `json` for local persistence
* `pathlib` for file paths
* `time.sleep()` for the run loop
* `unittest` for testing

No external packages are required.

---

## Project Structure

```text
alarm-clock-cli/
│
├── alarm.py
├── alarms.json
├── test_alarm.py
└── README.md
```

`alarm.py` contains the main CLI alarm clock implementation.

`alarms.json` stores the alarm data locally.

`test_alarm.py` contains unit tests.

---

## Alarm Data Format

Alarms are stored in `alarms.json` as a JSON list.

Example:

```json
[
  {
    "id": 1,
    "time": "2026-06-16T07:30:00",
    "label": "Morning workout",
    "status": "active"
  }
]
```

Each alarm contains:

| Field    | Description                        |
| -------- | ---------------------------------- |
| `id`     | Unique alarm ID                    |
| `time`   | Scheduled alarm time in ISO format |
| `label`  | Optional alarm label               |
| `status` | Current alarm status               |

Allowed statuses:

```text
active
cancelled
triggered
```

---

## How to Run

Make sure Python is installed.

Check Python version:

```bash
python --version
```

On Windows, you can also use:

```bash
py --version
```

---

## Commands

### 1. Add an Alarm

Add alarm using absolute time:

```bash
python alarm.py add 07:30 --label "Morning workout"
```

On Windows:

```bash
py alarm.py add 07:30 --label "Morning workout"
```

If the given time has already passed today, the alarm is automatically scheduled for tomorrow.

Example:

```bash
python alarm.py add 23:15 --label "Sleep reminder"
```

---

### 2. Add a Relative Alarm

Add alarm after some minutes:

```bash
python alarm.py add "in 10m" --label "Take a break"
```

Add alarm after some hours:

```bash
python alarm.py add "in 2h" --label "Meeting reminder"
```

Supported relative formats:

```text
in 10m
in 2h
```

---

### 3. List Alarms

```bash
python alarm.py list
```

Example output:

```text
ID   Time                  Status      Label
-------------------------------------------------------
1    2026-06-16 07:30      active      Morning workout
2    2026-06-16 14:10      cancelled   Take a break
```

---

### 4. Cancel an Alarm

```bash
python alarm.py cancel 1
```

This does not delete the alarm. It marks the alarm as:

```text
cancelled
```

This keeps alarm history available in the JSON file.

---

### 5. Snooze an Alarm

```bash
python alarm.py snooze 1 --minutes 5
```

This updates the alarm time to current time plus the given snooze duration.

Example:

```bash
python alarm.py snooze 1 --minutes 10
```

If the alarm was already triggered, snoozing it sets the status back to:

```text
active
```

Cancelled alarms cannot be snoozed.

---

### 6. Run the Alarm Clock

```bash
python alarm.py run
```

The app starts a simple loop and checks alarms every second.

Example output:

```text
Alarm clock running. Press Ctrl+C to stop.
```

When an alarm is due:

```text
========================================
ALARM RINGING: Morning workout
Scheduled time: 2026-06-16 07:30:00
========================================
```

The app also uses the terminal bell character:

```text
\a
```

Note: Some terminals may mute or ignore the bell sound. The alarm message will still be printed.

Stop the run loop using:

```text
Ctrl + C
```

---

## Input Validation

The app validates common invalid inputs.

Invalid time examples:

```bash
python alarm.py add 25:00
python alarm.py add 12:60
python alarm.py add abc
python alarm.py add "in 0m"
python alarm.py add "in -5m"
```

Example error:

```text
Error: Invalid time format. Use HH:MM, "in 10m", or "in 2h".
```

Invalid cancel examples:

```bash
python alarm.py cancel 999
python alarm.py cancel 0
```

Example errors:

```text
Error: Alarm 999 not found.
Error: Alarm id must be a positive integer.
```

Invalid snooze examples:

```bash
python alarm.py snooze 1 --minutes 0
python alarm.py snooze 1 --minutes -5
```

Example error:

```text
Error: Snooze minutes must be greater than 0.
```

---

## Running Tests

Run all tests:

```bash
python -m unittest test_alarm.py
```

On Windows:

```bash
py -m unittest test_alarm.py
```

The tests cover:

* Time parsing
* Alarm creation
* JSON persistence
* Cancellation behavior
* Snooze behavior
* Invalid input handling
* Corrupted JSON handling

---

## Design Decisions

### Why JSON instead of a database?

The assignment does not require a database. JSON is enough for a local CLI MVP because it is simple, readable, and easy to inspect manually.

### Why a simple run loop?

The app uses a simple polling loop:

```text
load alarms
check due alarms
trigger active alarms
sleep for 1 second
```

This is easy to understand and test. It also allows changes from other CLI commands to be picked up while the run loop is active.

### Why not use OS notifications or audio libraries?

Those features are platform-specific and would add unnecessary complexity. For a CLI-only MVP, printing a clear alarm message and using the terminal bell is enough.

### Why not support recurring alarms?

Recurring alarms introduce more edge cases around scheduling, dates, and missed alarms. For a 30-minute assignment, one-time alarms are a better scope.

---

## Trade-offs

Included:

* Simple CLI interface
* Local JSON storage
* Basic validation
* Human-readable alarm list
* Testable functions
* Standard library only

Avoided:

* Web UI
* React
* Database
* Authentication
* Background daemon
* Recurring alarms
* Time zone handling
* Platform-specific notifications
* External audio dependencies

---

## Example Workflow

```bash
python alarm.py add "in 1m" --label "Test alarm"
python alarm.py list
python alarm.py run
```

After one minute, the alarm will ring in the terminal.

Cancel an alarm:

```bash
python alarm.py cancel 1
```

Snooze an alarm:

```bash
python alarm.py snooze 1 --minutes 5
```

---

## Future Improvements

Possible improvements if more time is available:

* Atomic JSON writes
* Duplicate alarm ID validation
* Recurring alarms
* Better terminal sound support
* Optional notification integration
* Export alarm history
* More flexible time formats like `7:30am`
* Separate command handler functions
* More detailed logging

---

## Summary

This CLI alarm clock is intentionally small, readable, and focused. It demonstrates practical engineering trade-offs by solving the core problem without overengineering the solution.
