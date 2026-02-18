# gcal-academic

A unified CLI tool for managing academic calendar events in Google Calendar.

## Features

- **Week Events**: Create week-long academic week markers
- **Class Schedule**: Create recurring class events from a JSON schedule
- **Key Events**: Add important academic dates (exams, deadlines, etc.)
- **Ramadan Schedule**: Create compressed Ramadan timing events
- **Patch Locations**: Update locations of existing events
- **Colors**: List or test available calendar colors
- **Strip Schedule**: Normalize schedule JSON files

## Installation

```bash
pip install google-api-python-client google-auth google-auth-oauthlib google-auth-httplib2
```

## Setup

1. Create a Google Cloud project and enable the Calendar API
2. Download the OAuth client credentials as `client_secret.json`
3. Run any command - it will prompt for authentication on first use

## Usage

```bash
# Show help
python gcal_academic.py --help

# Create 16 academic week markers starting Feb 8, 2026
python gcal_academic.py weeks 2026-02-08 16

# Create recurring class events from schedule
python gcal_academic.py schedule schedule.json 2026-02-08

# Create key academic dates
python gcal_academic.py key-events key_events.json

# Create Ramadan schedule with compressed times
python gcal_academic.py ramadan schedule.json 2026-02-19 2026-03-19 --delete-existing

# Update locations of existing events
python gcal_academic.py patch-locations schedule.json

# Delete events matching titles
python gcal_academic.py delete 2026-02-01 2026-06-30 "Event Title"

# List available colors
python gcal_academic.py colors

# Create test events for each color
python gcal_academic.py colors --test

# Strip/normalize a schedule JSON
python gcal_academic.py strip raw_sched.json -o clean_sched.json
```

## Schedule JSON Format

```json
{
  "Sunday": [
    {
      "course": "CIE 405",
      "title": "Electric Machines",
      "type": "Tutorial",
      "start": "08:10",
      "end": "11:00",
      "location": "S033-D"
    }
  ],
  "Monday": [],
  ...
}
```

## Key Events JSON Format

```json
[
  {
    "title": "Midterm Exams",
    "start": "2026-03-28",
    "end": "2026-04-05",
    "color_id": "10"
  }
]
```

## Options

- `--calendar-id`: Target calendar (default: `primary`)
- `--color-id`: Event color ID
- `--repeat-count`: Number of weekly repetitions for recurring events

## License

GPL v2 or later. Copyright © 2025 SalahDin Rezk
