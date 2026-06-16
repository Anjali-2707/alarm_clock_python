import json
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

import alarm


class TestTimeParsing(unittest.TestCase):
    def setUp(self):
        self.now = datetime(2026, 6, 16, 12, 0, 0)

    def test_parse_absolute_time_for_today_when_future(self):
        result = alarm.parse_alarm_time("13:30", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 16, 13, 30, 0))

    def test_parse_absolute_time_for_tomorrow_when_time_already_passed(self):
        result = alarm.parse_alarm_time("07:30", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 17, 7, 30, 0))

    def test_parse_absolute_time_equal_to_now_moves_to_tomorrow(self):
        result = alarm.parse_alarm_time("12:00", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 17, 12, 0, 0))

    def test_parse_relative_minutes(self):
        result = alarm.parse_alarm_time("in 10m", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 16, 12, 10, 0))

    def test_parse_relative_hours(self):
        result = alarm.parse_alarm_time("in 2h", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 16, 14, 0, 0))

    def test_parse_relative_time_with_extra_spaces(self):
        result = alarm.parse_alarm_time("in   15   m", now=self.now)

        self.assertEqual(result, datetime(2026, 6, 16, 12, 15, 0))

    def test_invalid_time_values_raise_error(self):
        invalid_values = [
            "",
            "abc",
            "25:00",
            "12:60",
            "in 0m",
            "in -5m",
            "10 minutes",
            "tomorrow 7am",
        ]

        for value in invalid_values:
            with self.subTest(value=value):
                with self.assertRaises(alarm.AlarmError):
                    alarm.parse_alarm_time(value, now=self.now)


class TestAlarmCreation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alarms.json"
        self.now = datetime(2026, 6, 16, 12, 0, 0)

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_add_alarm_creates_alarm_with_expected_fields(self):
        created = alarm.add_alarm(
            "in 10m",
            label="Take a break",
            file_path=self.file_path,
            now=self.now,
        )

        self.assertEqual(created.id, 1)
        self.assertEqual(created.label, "Take a break")
        self.assertEqual(created.status, "active")
        self.assertEqual(
            created.scheduled_at(),
            datetime(2026, 6, 16, 12, 10, 0),
        )

    def test_add_alarm_persists_to_json_file(self):
        alarm.add_alarm(
            "in 10m",
            label="Take a break",
            file_path=self.file_path,
            now=self.now,
        )

        loaded = alarm.load_alarms(self.file_path)

        self.assertEqual(len(loaded), 1)
        self.assertEqual(loaded[0].id, 1)
        self.assertEqual(loaded[0].label, "Take a break")
        self.assertEqual(loaded[0].status, "active")

    def test_add_multiple_alarms_assigns_incremental_ids(self):
        first = alarm.add_alarm(
            "in 10m",
            label="First",
            file_path=self.file_path,
            now=self.now,
        )
        second = alarm.add_alarm(
            "in 20m",
            label="Second",
            file_path=self.file_path,
            now=self.now,
        )

        self.assertEqual(first.id, 1)
        self.assertEqual(second.id, 2)

    def test_add_alarm_strips_label_spaces(self):
        created = alarm.add_alarm(
            "in 10m",
            label="   Morning workout   ",
            file_path=self.file_path,
            now=self.now,
        )

        self.assertEqual(created.label, "Morning workout")

    def test_add_alarm_rejects_label_longer_than_100_characters(self):
        long_label = "a" * 101

        with self.assertRaises(alarm.AlarmError):
            alarm.add_alarm(
                "in 10m",
                label=long_label,
                file_path=self.file_path,
                now=self.now,
            )


class TestAlarmCancellation(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alarms.json"
        self.now = datetime(2026, 6, 16, 12, 0, 0)

        self.first_alarm = alarm.add_alarm(
            "in 10m",
            label="First",
            file_path=self.file_path,
            now=self.now,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_cancel_active_alarm_marks_it_cancelled(self):
        cancelled = alarm.cancel_alarm(self.first_alarm.id, self.file_path)

        self.assertEqual(cancelled.status, "cancelled")

        loaded = alarm.load_alarms(self.file_path)
        self.assertEqual(loaded[0].status, "cancelled")

    def test_cancel_unknown_alarm_raises_error(self):
        with self.assertRaises(alarm.AlarmError):
            alarm.cancel_alarm(999, self.file_path)

    def test_cancel_already_cancelled_alarm_raises_error(self):
        alarm.cancel_alarm(self.first_alarm.id, self.file_path)

        with self.assertRaises(alarm.AlarmError):
            alarm.cancel_alarm(self.first_alarm.id, self.file_path)

    def test_cancel_triggered_alarm_raises_error(self):
        alarms = alarm.load_alarms(self.file_path)
        alarms[0].status = "triggered"
        alarm.save_alarms(alarms, self.file_path)

        with self.assertRaises(alarm.AlarmError):
            alarm.cancel_alarm(self.first_alarm.id, self.file_path)

    def test_cancel_with_invalid_id_raises_error(self):
        with self.assertRaises(alarm.AlarmError):
            alarm.cancel_alarm(0, self.file_path)

        with self.assertRaises(alarm.AlarmError):
            alarm.cancel_alarm(-1, self.file_path)


class TestSnoozeBehaviour(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alarms.json"
        self.now = datetime(2026, 6, 16, 12, 0, 0)

        self.existing_alarm = alarm.add_alarm(
            "in 10m",
            label="Test alarm",
            file_path=self.file_path,
            now=self.now,
        )

    def tearDown(self):
        self.temp_dir.cleanup()

    def test_snooze_active_alarm_updates_time(self):
        snooze_now = datetime(2026, 6, 16, 12, 5, 0)

        snoozed = alarm.snooze_alarm(
            self.existing_alarm.id,
            minutes=5,
            file_path=self.file_path,
            now=snooze_now,
        )

        self.assertEqual(snoozed.status, "active")
        self.assertEqual(
            snoozed.scheduled_at(),
            datetime(2026, 6, 16, 12, 10, 0),
        )

    def test_snooze_triggered_alarm_sets_it_back_to_active(self):
        alarms = alarm.load_alarms(self.file_path)
        alarms[0].status = "triggered"
        alarm.save_alarms(alarms, self.file_path)

        snooze_now = datetime(2026, 6, 16, 12, 5, 0)

        snoozed = alarm.snooze_alarm(
            self.existing_alarm.id,
            minutes=10,
            file_path=self.file_path,
            now=snooze_now,
        )

        self.assertEqual(snoozed.status, "active")
        self.assertEqual(
            snoozed.scheduled_at(),
            datetime(2026, 6, 16, 12, 15, 0),
        )

    def test_snooze_cancelled_alarm_raises_error(self):
        alarm.cancel_alarm(self.existing_alarm.id, self.file_path)

        with self.assertRaises(alarm.AlarmError):
            alarm.snooze_alarm(
                self.existing_alarm.id,
                minutes=5,
                file_path=self.file_path,
                now=self.now,
            )

    def test_snooze_unknown_alarm_raises_error(self):
        with self.assertRaises(alarm.AlarmError):
            alarm.snooze_alarm(
                999,
                minutes=5,
                file_path=self.file_path,
                now=self.now,
            )

    def test_snooze_with_zero_or_negative_minutes_raises_error(self):
        for minutes in [0, -1, -10]:
            with self.subTest(minutes=minutes):
                with self.assertRaises(alarm.AlarmError):
                    alarm.snooze_alarm(
                        self.existing_alarm.id,
                        minutes=minutes,
                        file_path=self.file_path,
                        now=self.now,
                    )

    def test_snooze_with_invalid_alarm_id_raises_error(self):
        with self.assertRaises(alarm.AlarmError):
            alarm.snooze_alarm(
                0,
                minutes=5,
                file_path=self.file_path,
                now=self.now,
            )


class TestInvalidInputHandling(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.file_path = Path(self.temp_dir.name) / "alarms.json"

    def tearDown(self):
        self.temp_dir.cleanup()

    def write_json(self, value):
        self.file_path.write_text(value, encoding="utf-8")

    def test_load_missing_file_returns_empty_list(self):
        result = alarm.load_alarms(self.file_path)

        self.assertEqual(result, [])

    def test_load_empty_file_returns_empty_list(self):
        self.write_json("")

        result = alarm.load_alarms(self.file_path)

        self.assertEqual(result, [])

    def test_load_invalid_json_raises_error(self):
        self.write_json("{ invalid json")

        with self.assertRaises(alarm.AlarmError):
            alarm.load_alarms(self.file_path)

    def test_load_non_list_json_raises_error(self):
        self.write_json('{"id": 1}')

        with self.assertRaises(alarm.AlarmError):
            alarm.load_alarms(self.file_path)

    def test_load_record_missing_required_field_raises_error(self):
        self.write_json(
            json.dumps(
                [
                    {
                        "id": 1,
                        "time": "2026-06-16T12:10:00",
                        "label": "Missing status",
                    }
                ]
            )
        )

        with self.assertRaises(alarm.AlarmError):
            alarm.load_alarms(self.file_path)

    def test_load_record_with_invalid_status_raises_error(self):
        self.write_json(
            json.dumps(
                [
                    {
                        "id": 1,
                        "time": "2026-06-16T12:10:00",
                        "label": "Bad status",
                        "status": "pending",
                    }
                ]
            )
        )

        with self.assertRaises(alarm.AlarmError):
            alarm.load_alarms(self.file_path)

    def test_load_record_with_invalid_time_raises_error(self):
        self.write_json(
            json.dumps(
                [
                    {
                        "id": 1,
                        "time": "bad-time",
                        "label": "Bad time",
                        "status": "active",
                    }
                ]
            )
        )

        with self.assertRaises(alarm.AlarmError):
            alarm.load_alarms(self.file_path)

    def test_load_record_with_invalid_id_raises_error(self):
        invalid_ids = [0, -1, "1", 1.5, True]

        for invalid_id in invalid_ids:
            with self.subTest(invalid_id=invalid_id):
                self.write_json(
                    json.dumps(
                        [
                            {
                                "id": invalid_id,
                                "time": "2026-06-16T12:10:00",
                                "label": "Bad id",
                                "status": "active",
                            }
                        ]
                    )
                )

                with self.assertRaises(alarm.AlarmError):
                    alarm.load_alarms(self.file_path)

    def test_format_alarms_returns_message_for_empty_list(self):
        result = alarm.format_alarms([])

        self.assertEqual(result, "No alarms found.")


if __name__ == "__main__":
    unittest.main()