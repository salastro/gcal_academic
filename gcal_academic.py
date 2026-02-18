#!/usr/bin/env python3
"""
Unified CLI tool for managing academic calendar events in Google Calendar.

> pip install google-api-python-client google-auth google-auth-oauthlib google-auth-httplib2

Copyright © 2025 SalahDin Rezk

This program is free software; you can redistribute it and/or modify
it under the terms of the GNU General Public License as published by
the Free Software Foundation; either version 2 of the License, or
(at your option) any later version.

This program is distributed in the hope that it will be useful,
but WITHOUT ANY WARRANTY; without even the implied warranty of
MERCHANTABILITY or FITNESS FOR A PARTICULAR PURPOSE. See the
GNU General Public License for more details.

You should have received a copy of the GNU General Public License
along with this program; if not, see <http://www.gnu.org/licenses/>.
"""

import argparse
import json
import os.path
import sys
from datetime import datetime, timedelta
from typing import Optional

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

# ============================================================================
# CONSTANTS
# ============================================================================

SCOPES = ["https://www.googleapis.com/auth/calendar"]
TIMEZONE = "Africa/Cairo"
TOKEN_FILE = "token.json"
CLIENT_SECRET_FILE = "client_secret.json"

WEEKDAY_INDEX = {
    "Monday": 0,
    "Tuesday": 1,
    "Wednesday": 2,
    "Thursday": 3,
    "Friday": 4,
    "Saturday": 5,
    "Sunday": 6,
}

# Ramadan time mapping (normal time -> compressed time)
RAMADAN_BOUNDARY_MAP = {
    "08:10": "09:10",
    "09:00": "09:40",
    "09:10": "09:45",
    "10:00": "10:15",
    "10:10": "10:20",
    "11:00": "10:50",
    "11:10": "10:55",
    "12:00": "11:25",
    "12:10": "11:30",
    "13:00": "12:00",
    "13:10": "12:15",
    "14:00": "12:45",
    "14:10": "12:50",
    "15:00": "13:20",
    "15:10": "13:25",
    "16:00": "13:55",
}

# ============================================================================
# AUTHENTICATION
# ============================================================================


def authenticate_google_calendar():
    """Authenticate and return the Google Calendar API service."""
    creds = None

    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            # Try multiple client secret file patterns
            client_files = [
                CLIENT_SECRET_FILE,
                "client_secret_325183619342-oronc2peiiafusm6t7koi5c0mcu2l6l9.apps.googleusercontent.com.json",
            ]
            client_file = None
            for f in client_files:
                if os.path.exists(f):
                    client_file = f
                    break

            if not client_file:
                print(f"Error: No client secret file found. Expected one of: {client_files}")
                sys.exit(1)

            flow = InstalledAppFlow.from_client_secrets_file(client_file, SCOPES)
            creds = flow.run_local_server(port=0)

        with open(TOKEN_FILE, "w") as token:
            token.write(creds.to_json())

    return build("calendar", "v3", credentials=creds)


# ============================================================================
# SCHEDULE UTILITIES
# ============================================================================


def load_schedule(schedule_file: str) -> dict:
    """Load schedule from a JSON file."""
    with open(schedule_file, "r", encoding="utf-8") as f:
        return json.load(f)


def normalize_schedule_entry(entry: dict) -> dict:
    """Normalize a schedule entry to a standard format."""
    return {
        "course": entry.get("course") or entry.get("code"),
        "title": entry.get("title") or entry.get("name"),
        "type": entry.get("type") or entry.get("sectionType"),
        "start": entry.get("start") or entry.get("startTime"),
        "end": entry.get("end") or entry.get("endTime"),
        "location": entry.get("location", ""),
    }


def strip_schedule(raw_schedule: dict) -> dict:
    """Strip and normalize an academic schedule."""
    if not isinstance(raw_schedule, dict):
        raise TypeError(f"Expected dict at top level, got {type(raw_schedule).__name__}")

    stripped = {}
    for day, entries in raw_schedule.items():
        if entries is None or not isinstance(entries, list):
            stripped[day] = []
            continue

        cleaned = []
        for entry in entries:
            if isinstance(entry, dict):
                cleaned.append(normalize_schedule_entry(entry))
        stripped[day] = cleaned

    return stripped


# ============================================================================
# WEEK EVENTS
# ============================================================================


def cmd_weeks(args):
    """Create week-long events in Google Calendar."""
    service = authenticate_google_calendar()
    start_date = datetime.strptime(args.start_date, "%Y-%m-%d")
    calendar_id = args.calendar_id

    for week in range(1, args.num_weeks + 1):
        end_date = start_date + timedelta(days=6)
        event = {
            "summary": f"Week {week}",
            "start": {
                "date": start_date.strftime("%Y-%m-%d"),
                "timeZone": "UTC",
            },
            "end": {
                "date": (end_date + timedelta(days=1)).strftime("%Y-%m-%d"),
                "timeZone": "UTC",
            },
            "colorId": args.color_id,
            "reminders": {"useDefault": False, "overrides": []},
            "transparency": "transparent",
        }
        event = service.events().insert(calendarId=calendar_id, body=event).execute()
        print(f"Created: Week {week} → {event.get('htmlLink')}")
        start_date = end_date + timedelta(days=1)


# ============================================================================
# SCHEDULE EVENTS
# ============================================================================


def cmd_schedule(args):
    """Create recurring class events from a schedule file."""
    service = authenticate_google_calendar()
    schedule = load_schedule(args.schedule_file)
    semester_start = datetime.strptime(args.start_date, "%Y-%m-%d")
    calendar_id = args.calendar_id

    for day, classes in schedule.items():
        if day not in WEEKDAY_INDEX:
            continue

        weekday_offset = (WEEKDAY_INDEX[day] - semester_start.weekday()) % 7
        first_class_date = semester_start + timedelta(days=weekday_offset)

        for cls in classes:
            # Support both tuple-style and dict-style entries
            if isinstance(cls, (list, tuple)):
                if len(cls) >= 5:
                    course, name, kind, start_time, end_time = cls[:5]
                    location = cls[5] if len(cls) > 5 else ""
                else:
                    continue
            elif isinstance(cls, dict):
                course = cls.get("course", "")
                name = cls.get("title", "")
                kind = cls.get("type", "")
                start_time = cls.get("start", "")
                end_time = cls.get("end", "")
                location = cls.get("location", "")
            else:
                continue

            title = f"{course}: {name} {kind}"
            start_dt = datetime.strptime(
                f"{first_class_date.date()} {start_time}",
                "%Y-%m-%d %H:%M",
            )
            end_dt = datetime.strptime(
                f"{first_class_date.date()} {end_time}",
                "%Y-%m-%d %H:%M",
            )

            event = {
                "summary": title,
                "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
                "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
                "colorId": args.color_id,
                "recurrence": [f"RRULE:FREQ=WEEKLY;COUNT={args.repeat_count}"],
                "reminders": {"useDefault": False, "overrides": []},
            }

            if location:
                event["location"] = location

            created = service.events().insert(calendarId=calendar_id, body=event).execute()
            print(f"Created: {title} → {created.get('htmlLink')}")


# ============================================================================
# DELETE EVENTS
# ============================================================================


def cmd_delete(args):
    """Delete events matching specified titles."""
    service = authenticate_google_calendar()
    calendar_id = args.calendar_id

    time_min = datetime.fromisoformat(args.start_date).isoformat() + "Z"
    time_max = datetime.fromisoformat(args.end_date).isoformat() + "Z"

    deleted = set()

    for title in args.titles:
        page_token = None
        while True:
            events = (
                service.events()
                .list(
                    calendarId=calendar_id,
                    q=title,
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    pageToken=page_token,
                )
                .execute()
            )

            for event in events.get("items", []):
                event_id = event.get("id")
                if event_id in deleted:
                    continue

                service.events().delete(calendarId=calendar_id, eventId=event_id).execute()
                deleted.add(event_id)
                print(f"Deleted: {event.get('summary')}")

            page_token = events.get("nextPageToken")
            if not page_token:
                break

    print(f"\nTotal deleted events: {len(deleted)}")


# ============================================================================
# KEY EVENTS
# ============================================================================


def cmd_key_events(args):
    """Create key academic events from a JSON file."""
    service = authenticate_google_calendar()
    calendar_id = args.calendar_id

    with open(args.events_file, "r", encoding="utf-8") as f:
        events_data = json.load(f)

    for item in events_data:
        title = item["title"]
        start_date = item["start"]
        end_date = item["end"]
        color_id = item.get("color_id", "7")

        event = {
            "summary": title,
            "start": {"date": start_date, "timeZone": TIMEZONE},
            "end": {"date": end_date, "timeZone": TIMEZONE},
            "colorId": color_id,
        }

        created = service.events().insert(calendarId=calendar_id, body=event).execute()
        print(f"Created key date: {title} → {created.get('htmlLink')}")


# ============================================================================
# RAMADAN SCHEDULE
# ============================================================================


def convert_to_ramadan_times(start_time: str, end_time: str) -> tuple:
    """Convert normal times to Ramadan compressed times."""
    return (
        RAMADAN_BOUNDARY_MAP.get(start_time),
        RAMADAN_BOUNDARY_MAP.get(end_time),
    )


def cmd_ramadan(args):
    """Create Ramadan schedule with compressed times."""
    service = authenticate_google_calendar()
    schedule = load_schedule(args.schedule_file)
    calendar_id = args.calendar_id

    ramadan_start = datetime.strptime(args.start_date, "%Y-%m-%d")
    ramadan_end = datetime.strptime(args.end_date, "%Y-%m-%d")

    # Delete existing events in the Ramadan period if requested
    if args.delete_existing:
        time_min = f"{args.start_date}T00:00:00+02:00"
        time_max = f"{args.end_date}T23:59:59+02:00"

        # Collect class titles from schedule
        class_titles = set()
        for day, classes in schedule.items():
            for cls in classes:
                if isinstance(cls, (list, tuple)) and len(cls) >= 3:
                    course, name, kind = cls[:3]
                elif isinstance(cls, dict):
                    course = cls.get("course", "")
                    name = cls.get("title", "")
                    kind = cls.get("type", "")
                else:
                    continue
                class_titles.add(f"{course}: {name} {kind}")

        page_token = None
        while True:
            events_result = (
                service.events()
                .list(
                    calendarId=calendar_id,
                    timeMin=time_min,
                    timeMax=time_max,
                    singleEvents=True,
                    pageToken=page_token,
                )
                .execute()
            )

            for event in events_result.get("items", []):
                summary = event.get("summary", "")
                if summary in class_titles:
                    service.events().delete(
                        calendarId=calendar_id, eventId=event["id"]
                    ).execute()
                    print(f"Deleted: {summary}")

            page_token = events_result.get("nextPageToken")
            if not page_token:
                break

    # Create Ramadan events
    until_str = ramadan_end.strftime("%Y%m%dT235959Z")

    for day, classes in schedule.items():
        if day not in WEEKDAY_INDEX:
            continue

        offset = (WEEKDAY_INDEX[day] - ramadan_start.weekday()) % 7
        first_date = ramadan_start + timedelta(days=offset)

        for cls in classes:
            if isinstance(cls, (list, tuple)):
                if len(cls) >= 5:
                    course, name, kind, start, end = cls[:5]
                    location = cls[5] if len(cls) > 5 else ""
                else:
                    continue
            elif isinstance(cls, dict):
                course = cls.get("course", "")
                name = cls.get("title", "")
                kind = cls.get("type", "")
                start = cls.get("start", "")
                end = cls.get("end", "")
                location = cls.get("location", "")
            else:
                continue

            title = f"{course}: {name} {kind}"
            new_start, new_end = convert_to_ramadan_times(start, end)

            if not new_start or not new_end:
                print(f"Warning: Missing Ramadan time mapping for {title}, skipping")
                continue

            start_dt = datetime.strptime(f"{first_date.date()} {new_start}", "%Y-%m-%d %H:%M")
            end_dt = datetime.strptime(f"{first_date.date()} {new_end}", "%Y-%m-%d %H:%M")

            event = {
                "summary": title,
                "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
                "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
                "colorId": args.color_id,
                "recurrence": [f"RRULE:FREQ=WEEKLY;UNTIL={until_str}"],
            }

            if location:
                event["location"] = location

            service.events().insert(calendarId=calendar_id, body=event).execute()
            print(f"Created: {title}" + (f" @ {location}" if location else ""))

    print("Ramadan schedule sync complete.")


# ============================================================================
# PATCH LOCATIONS
# ============================================================================


def build_locations_from_schedule(schedule: dict) -> dict:
    """Build a title -> location mapping from a schedule."""
    locations = {}
    for day, classes in schedule.items():
        for cls in classes:
            if isinstance(cls, (list, tuple)):
                if len(cls) >= 5:
                    course, name, kind = cls[:3]
                    location = cls[5] if len(cls) > 5 else ""
                else:
                    continue
            elif isinstance(cls, dict):
                course = cls.get("course", "")
                name = cls.get("title", "")
                kind = cls.get("type", "")
                location = cls.get("location", "")
            else:
                continue

            if location:
                title = f"{course}: {name} {kind}"
                locations[title] = location

    return locations


def cmd_patch_locations(args):
    """Update locations of existing events."""
    service = authenticate_google_calendar()
    calendar_id = args.calendar_id

    # Load locations from schedule file
    schedule = load_schedule(args.schedule_file)
    locations = build_locations_from_schedule(schedule)

    now = datetime.utcnow().isoformat() + "Z"

    events = (
        service.events()
        .list(
            calendarId=calendar_id,
            timeMin=now,
            singleEvents=False,
            maxResults=2500,
        )
        .execute()
        .get("items", [])
    )

    updated_count = 0
    for event in events:
        summary = event.get("summary")
        if summary not in locations:
            continue

        new_location = locations[summary]
        if event.get("location") == new_location:
            continue

        service.events().patch(
            calendarId=calendar_id,
            eventId=event["id"],
            body={"location": new_location},
        ).execute()

        print(f"Updated: {summary} → {new_location}")
        updated_count += 1

    print(f"\nTotal updated events: {updated_count}")


# ============================================================================
# COLORS
# ============================================================================


def cmd_colors(args):
    """List or test available calendar colors."""
    service = authenticate_google_calendar()
    colors = service.colors().get().execute()

    if args.test:
        # Create test events for each color
        current_start = datetime.fromisoformat(args.test_datetime)
        event_colors = colors.get("event", {})

        for color_id in sorted(event_colors.keys(), key=int):
            start_dt = current_start
            end_dt = start_dt + timedelta(hours=1)

            event = {
                "summary": f"Color {color_id}",
                "start": {"dateTime": start_dt.isoformat(), "timeZone": TIMEZONE},
                "end": {"dateTime": end_dt.isoformat(), "timeZone": TIMEZONE},
                "colorId": color_id,
                "reminders": {"useDefault": False, "overrides": []},
            }

            created = (
                service.events()
                .insert(calendarId=args.calendar_id, body=event)
                .execute()
            )
            print(f"Created test event for color {color_id} → {created.get('htmlLink')}")
            current_start = end_dt
    else:
        print("Event colors:")
        for cid, c in colors.get("event", {}).items():
            print(f"  {cid}: bg={c['background']} fg={c['foreground']}")

        print("\nCalendar colors:")
        for cid, c in colors.get("calendar", {}).items():
            print(f"  {cid}: bg={c['background']} fg={c['foreground']}")


# ============================================================================
# STRIP SCHEDULE
# ============================================================================


def cmd_strip(args):
    """Strip and normalize a schedule JSON file."""
    with open(args.input_file, "r", encoding="utf-8") as f:
        raw_schedule = json.load(f)

    stripped = strip_schedule(raw_schedule)

    if args.output_file:
        with open(args.output_file, "w", encoding="utf-8") as f:
            json.dump(stripped, f, indent=2)
        print(f"Stripped schedule written to {args.output_file}")
    else:
        print(json.dumps(stripped, indent=2))


# ============================================================================
# CLI PARSER
# ============================================================================


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="gcal-academic",
        description="Unified CLI tool for managing academic calendar events in Google Calendar.",
    )
    parser.add_argument(
        "--calendar-id",
        default="primary",
        help="Google Calendar ID (default: primary)",
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # weeks command
    weeks_parser = subparsers.add_parser("weeks", help="Create week-long academic week events")
    weeks_parser.add_argument("start_date", help="Start date (YYYY-MM-DD)")
    weeks_parser.add_argument("num_weeks", type=int, help="Number of weeks to create")
    weeks_parser.add_argument("--color-id", default="9", help="Color ID for events (default: 9)")
    weeks_parser.set_defaults(func=cmd_weeks)

    # schedule command
    schedule_parser = subparsers.add_parser("schedule", help="Create recurring class events")
    schedule_parser.add_argument("schedule_file", help="JSON file containing the schedule")
    schedule_parser.add_argument("start_date", help="Semester start date (YYYY-MM-DD)")
    schedule_parser.add_argument(
        "--repeat-count", type=int, default=15, help="Number of weekly repetitions (default: 15)"
    )
    schedule_parser.add_argument("--color-id", default="1", help="Color ID for events (default: 1)")
    schedule_parser.set_defaults(func=cmd_schedule)

    # delete command
    delete_parser = subparsers.add_parser("delete", help="Delete events matching titles")
    delete_parser.add_argument("start_date", help="Start date (YYYY-MM-DD)")
    delete_parser.add_argument("end_date", help="End date (YYYY-MM-DD)")
    delete_parser.add_argument("titles", nargs="+", help="Event titles to delete")
    delete_parser.set_defaults(func=cmd_delete)

    # key-events command
    key_events_parser = subparsers.add_parser("key-events", help="Create key academic dates")
    key_events_parser.add_argument("events_file", help="JSON file with key events")
    key_events_parser.set_defaults(func=cmd_key_events)

    # ramadan command
    ramadan_parser = subparsers.add_parser("ramadan", help="Create Ramadan schedule with compressed times")
    ramadan_parser.add_argument("schedule_file", help="JSON file containing the schedule")
    ramadan_parser.add_argument("start_date", help="Ramadan start date (YYYY-MM-DD)")
    ramadan_parser.add_argument("end_date", help="Ramadan end date (YYYY-MM-DD)")
    ramadan_parser.add_argument(
        "--delete-existing", action="store_true", help="Delete existing events in the period first"
    )
    ramadan_parser.add_argument("--color-id", default="1", help="Color ID for events (default: 1)")
    ramadan_parser.set_defaults(func=cmd_ramadan)

    # patch-locations command
    patch_parser = subparsers.add_parser("patch-locations", help="Update locations of existing events")
    patch_parser.add_argument(
        "schedule_file", help="JSON schedule file to extract locations from"
    )
    patch_parser.set_defaults(func=cmd_patch_locations)

    # colors command
    colors_parser = subparsers.add_parser("colors", help="List or test calendar colors")
    colors_parser.add_argument("--test", action="store_true", help="Create test events for each color")
    colors_parser.add_argument(
        "--test-datetime",
        default="2026-01-01T00:00:00",
        help="Start datetime for test events (default: 2026-01-01T00:00:00)",
    )
    colors_parser.set_defaults(func=cmd_colors)

    # strip command
    strip_parser = subparsers.add_parser("strip", help="Strip and normalize a schedule JSON")
    strip_parser.add_argument("input_file", help="Input JSON file")
    strip_parser.add_argument("-o", "--output-file", help="Output JSON file (prints to stdout if omitted)")
    strip_parser.set_defaults(func=cmd_strip)

    return parser


def main():
    parser = build_parser()
    args = parser.parse_args()

    if args.command is None:
        parser.print_help()
        sys.exit(1)

    args.func(args)


if __name__ == "__main__":
    main()
