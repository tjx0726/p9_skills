#!/usr/bin/env python3
"""Compare canonical rota rows offline; never access or mutate a calendar."""

import argparse
from collections import Counter
from datetime import date, datetime, timedelta
import json
from pathlib import Path
import re
from zoneinfo import ZoneInfo


FIELDS = (
    "date", "employee", "calendar_id", "location", "title", "all_day",
    "start", "end", "colour",
)


def require(condition, message):
    if not condition:
        raise ValueError(message)


def nonempty(obj, key):
    value = obj.get(key)
    require(isinstance(value, str) and bool(value.strip()), f"Missing string: {key}")
    return value


def london_timestamp(value, zone):
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    require(parsed.tzinfo is not None, "Timed rows need an explicit UTC offset")
    local = parsed.astimezone(zone)
    require(
        local.replace(tzinfo=None) == parsed.replace(tzinfo=None)
        and local.utcoffset() == parsed.utcoffset(),
        "Timestamp must use the selected zone's valid local time and offset",
    )
    return parsed


def canonical(row, role, zone, first, stop, calendars):
    require(isinstance(row, dict), "Each shift must be an object")
    values = {key: nonempty(row, key) for key in FIELDS if key != "all_day"}
    require(type(row.get("all_day")) is bool, "all_day must be a boolean")
    values["all_day"] = row["all_day"]
    nonempty(row, "source_ref" if role == "expected" else "event_id")
    day = date.fromisoformat(values["date"])
    require(first <= day < stop, "Shift date is outside the authorised window")
    require(values["calendar_id"] in calendars, "Shift calendar is outside scope")
    person = values["employee"].strip().casefold()
    values["employee"] = "steven" if person == "stephen" else person
    require(re.fullmatch(r"#[0-9a-fA-F]{6}", values["colour"]), "Invalid hex colour")
    values["colour"] = values["colour"].lower()
    if values["all_day"]:
        begin = date.fromisoformat(values["start"])
        end = date.fromisoformat(values["end"])
        require(begin == day and end == day + timedelta(days=1),
                "All-day rows need their date and exclusive next-day end")
        values["start"], values["end"] = begin.isoformat(), end.isoformat()
    else:
        begin = london_timestamp(values["start"], zone)
        end = london_timestamp(values["end"], zone)
        require(begin.date() == day, "Start time does not match shift date")
        require(end.timestamp() > begin.timestamp(), "End must follow start")
        values["start"], values["end"] = begin.isoformat(), end.isoformat()
    return tuple(values[key] for key in FIELDS)


def describe(counter):
    return [dict(zip(FIELDS, row), count=count)
            for row, count in sorted(counter.items())]


def audit(data):
    require(isinstance(data, dict), "Audit input must be an object")
    require(data.get("coverage_complete") is True,
            "Complete calendar coverage must be confirmed before comparison")
    zone = ZoneInfo(nonempty(data, "time_zone"))
    window = data.get("window")
    require(isinstance(window, dict), "Missing window")
    first = date.fromisoformat(nonempty(window, "start"))
    stop = date.fromisoformat(nonempty(window, "end"))
    require(first < stop, "Window end must follow start")
    calendars = data.get("calendar_ids")
    require(isinstance(calendars, list) and bool(calendars)
            and all(isinstance(c, str) and c.strip() for c in calendars),
            "calendar_ids must list the scoped calendars")
    require(len(set(calendars)) == len(calendars), "Duplicate scoped calendar ID")
    counts = {}
    actual_ids = set()
    colours = {}
    for role in ("expected", "actual"):
        rows = data.get(role)
        require(isinstance(rows, list), f"{role} must be a list")
        result = Counter()
        for row in rows:
            key = canonical(row, role, zone, first, stop, calendars)
            result[key] += 1
            if role == "actual":
                identity = (row["calendar_id"], row["event_id"])
                require(identity not in actual_ids,
                        "Repeated readback event ID; reconcile pagination first")
                actual_ids.add(identity)
            else:
                person, colour = key[1], key[-1]
                require(person not in colours or colours[person] == colour,
                        "Expected employee has inconsistent colours")
                colours[person] = colour
        counts[role] = result
    require(all(n == 1 for n in counts["expected"].values()),
            "Expected plan contains duplicate shifts")
    require(len(set(colours.values())) == len(colours),
            "Expected employees must have distinct colours")
    protected = [name in data for name in ("protected_before", "protected_after")]
    require(protected[0] == protected[1], "Supply both protection snapshots")
    changed = []
    if protected[0]:
        before, after = data["protected_before"], data["protected_after"]
        require(isinstance(before, dict) and isinstance(after, dict),
                "Protection snapshots must be objects keyed by event identity")
        for event in sorted(set(before) | set(after)):
            if event not in before or event not in after or before[event] != after[event]:
                changed.append(event)
    unmapped = data.get("unmapped_events", [])
    require(isinstance(unmapped, list), "unmapped_events must be a list")
    missing = counts["expected"] - counts["actual"]
    unexpected = counts["actual"] - counts["expected"]
    return {
        "supplied_rows_match": not (missing or unexpected or changed or unmapped),
        "expected_count": sum(counts["expected"].values()),
        "actual_count": sum(counts["actual"].values()),
        "missing": describe(missing),
        "unexpected": describe(unexpected),
        "protected_check": "compared" if protected[0] else "unverified",
        "protected_changed": changed,
        "unmapped_events": unmapped,
        "live_calendar_verification": "not performed by this offline tool",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit_json", type=Path)
    args = parser.parse_args()
    try:
        result = audit(json.loads(args.audit_json.read_text(encoding="utf-8")))
    except (OSError, ValueError, TypeError, KeyError) as error:
        print(json.dumps({"input_error": str(error)}, ensure_ascii=False))
        return 2
    print(json.dumps(result, indent=2, ensure_ascii=False))
    return 0 if result["supplied_rows_match"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
