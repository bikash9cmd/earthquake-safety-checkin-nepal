"""Open an event by hand: a drill, a quake USGS hasn't published yet, or an activator outage.

    python scripts/open_event.py --label drill --mag 0 --place "Kathmandu drill" --region ap-south-1
    python scripts/open_event.py --label gorkha --mag 6.4 --place "Gorkha" --usgs-id us7000abcd

The event id is built from the current time (e.g. 2026-12-01T0412Z-drill), the same format the
activator uses, so the event sorts correctly in the banner and in status lookups.
Severity follows config.MAJOR_MAGNITUDE: M5.5 and above pages the on-call phone.
Pass --usgs-id once USGS has published the quake, so the activator doesn't open it a second time.
"""

from __future__ import annotations

import argparse
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from surakshit.activation import manual_event  # noqa: E402


def main(argv: list[str] | None = None, store=None, now_ms: int | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    p.add_argument("--label", default="manual", help="short tag for the id: lowercase, digits, hyphens")
    p.add_argument("--mag", type=float, required=True)
    p.add_argument("--place", required=True)
    p.add_argument("--usgs-id", help="USGS event id, if USGS has already published the quake")
    p.add_argument("--region", default="ap-south-1")
    a = p.parse_args(argv)
    try:
        event = manual_event(a.label, a.mag, a.place, now_ms or int(time.time() * 1000), a.usgs_id)
    except ValueError as e:
        p.error(str(e))
    if store is None:
        import boto3

        from surakshit.store import DynamoStore

        store = DynamoStore("surakshit-checkins", "surakshit-meta",
                            resource=boto3.resource("dynamodb", region_name=a.region))
    if not store.create_event(event):
        print(f"event {event['event_id']} already exists; nothing changed", file=sys.stderr)
        return 1
    print(f"opened {event['event_id']} ({event['severity']})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
