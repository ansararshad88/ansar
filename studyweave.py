"""Local study planning and spaced reviews. Run with python -m studyweave."""

import argparse
import json
import os
import sys
import tempfile
import uuid
from datetime import date, timedelta
from pathlib import Path


INTERVALS = (1, 3, 7, 14, 30, 60)


def parse_date(value):
    """Parse an ISO calendar date."""
    return date.fromisoformat(value)


def load(path):
    if not path.exists():
        raise ValueError("Study file not found. Run init first.")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict) or data.get("version") != 1 or not isinstance(data.get("topics"), list):
        raise ValueError("Unsupported study file format.")
    return data


def save(path, data):
    """Replace the study file after a complete write."""
    path.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=path.parent, delete=False) as handle:
        temporary = Path(handle.name)
        try:
            json.dump(data, handle, indent=2, ensure_ascii=False)
            handle.write("\n")
        except Exception:
            temporary.unlink(missing_ok=True)
            raise
    try:
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def add_topic(data, title, minutes, priority, today, deadline=None):
    title = title.strip()
    if not title or minutes < 1 or not 1 <= priority <= 5:
        raise ValueError("Provide a title, positive minutes and priority from 1 to 5.")
    if deadline and deadline < today:
        raise ValueError("Deadline cannot be in the past when adding a topic.")
    topic = {"id": uuid.uuid4().hex[:8], "title": title, "minutes": minutes,
             "priority": priority, "due": today.isoformat(), "stage": 0,
             "deadline": deadline.isoformat() if deadline else None, "reviews": []}
    data["topics"].append(topic)
    return topic


def find_topic(data, topic_id):
    matches = [t for t in data["topics"] if t["id"] == topic_id]
    if len(matches) != 1:
        raise ValueError("Topic ID not found or ambiguous.")
    return matches[0]


def review_topic(topic, result, today):
    if result not in ("again", "good", "easy"):
        raise ValueError("Review result must be again, good or easy.")
    stage = topic["stage"]
    if result == "again":
        stage, interval = 0, 1
    else:
        stage = min(stage + (2 if result == "easy" else 1), len(INTERVALS))
        interval = INTERVALS[stage - 1]
    topic["stage"] = stage
    topic["due"] = (today + timedelta(days=interval)).isoformat()
    topic["reviews"].append({"date": today.isoformat(), "result": result})


def make_plan(data, today, budget):
    if budget < 1:
        raise ValueError("Minutes must be positive.")
    due = [t for t in data["topics"] if parse_date(t["due"]) <= today]
    def rank(topic):
        deadline = parse_date(topic["deadline"]) if topic["deadline"] else date.max
        return (deadline, -topic["priority"], topic["due"], topic["title"].casefold(), topic["id"])
    chosen, deferred, remaining = [], [], budget
    for topic in sorted(due, key=rank):
        if topic["minutes"] <= remaining:
            chosen.append(topic)
            remaining -= topic["minutes"]
        else:
            deferred.append(topic)
    return chosen, deferred, remaining


def ics_escape(value):
    return str(value).replace("\\", "\\\\").replace("\n", "\\n").replace(";", "\\;").replace(",", "\\,").replace("\r", "")


def calendar(data, stamp):
    lines = ["BEGIN:VCALENDAR", "VERSION:2.0", "PRODID:-//StudyWeave//Study Planner//EN"]
    for topic in data["topics"]:
        due = parse_date(topic["due"])
        lines.extend(["BEGIN:VEVENT", f"UID:{topic['id']}@studyweave.local",
                      f"DTSTAMP:{stamp.strftime('%Y%m%dT%H%M%SZ')}",
                      f"DTSTART;VALUE=DATE:{due.strftime('%Y%m%d')}",
                      f"DTEND;VALUE=DATE:{(due + timedelta(days=1)).strftime('%Y%m%d')}",
                      f"SUMMARY:{ics_escape(topic['title'])}",
                      f"DESCRIPTION:{topic['minutes']} minutes of study", "END:VEVENT"])
    lines.append("END:VCALENDAR")
    return "\r\n".join(lines) + "\r\n"


def main(argv=None):
    parser = argparse.ArgumentParser(description="Plan study sessions and spaced reviews.")
    parser.add_argument("--file", type=Path, default=Path("studyweave.json"), help="study data file")
    parser.add_argument("--date", type=parse_date, default=None, help="override today's date (YYYY-MM-DD)")
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("init", help="create an empty study file")
    add = sub.add_parser("add", help="add a topic")
    add.add_argument("title")
    add.add_argument("--minutes", type=int, default=25)
    add.add_argument("--priority", type=int, default=3, help="1 (low) to 5 (high)")
    add.add_argument("--deadline", type=parse_date)
    sub.add_parser("list", help="list topics")
    plan = sub.add_parser("plan", help="build a plan for the selected day")
    plan.add_argument("--minutes", type=int, default=60)
    review = sub.add_parser("review", help="record a review and schedule the next one")
    review.add_argument("id")
    review.add_argument("result", choices=("again", "good", "easy"))
    export = sub.add_parser("export", help="export upcoming reviews to an iCalendar file")
    export.add_argument("output", type=Path)
    args = parser.parse_args(argv)
    today = args.date or date.today()
    try:
        if args.command == "init":
            if args.file.exists():
                raise ValueError("Study file already exists.")
            save(args.file, {"version": 1, "topics": []})
            print(f"Created {args.file}")
            return 0
        data = load(args.file)
        if args.command == "add":
            topic = add_topic(data, args.title, args.minutes, args.priority, today, args.deadline)
            save(args.file, data)
            print(f"Added {topic['id']}  {topic['title']}")
        elif args.command == "list":
            for t in data["topics"]:
                print(f"{t['id']}  {t['title']}  due {t['due']}  {t['minutes']} min")
        elif args.command == "plan":
            chosen, deferred, remaining = make_plan(data, today, args.minutes)
            for t in chosen:
                print(f"{t['minutes']:>3} min  {t['title']}  [{t['id']}]")
            print(f"Remaining: {remaining} min. Deferred: {len(deferred)}")
        elif args.command == "review":
            t = find_topic(data, args.id)
            review_topic(t, args.result, today)
            save(args.file, data)
            print(f"Next review: {t['due']}")
        elif args.command == "export":
            from datetime import datetime, timezone
            if args.output.resolve() == args.file.resolve():
                raise ValueError("Calendar output must differ from the study file.")
            args.output.write_bytes(calendar(data, datetime.now(timezone.utc)).encode("utf-8"))
            print(f"Exported {args.output}")
    except (ValueError, OSError, KeyError, TypeError) as error:
        print(f"Error: {error}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
