import sys
import os
import json
from datetime import datetime, timedelta

from config import WEEKDAYS, g
from shelly_api import create_schedule, delete_schedules

# Add parent directory to sys.path so config and shelly_api can be imported
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

# This works only if g.DEBUG_MODE is false
def create_test_schedules(
    custom_events: list[tuple[int, int, str, bool]] | None = None
):
    """Clears all schedules and seeds either custom schedules or default

    relative test schedules (2 past, 2 future) using shelly_api functions.
    """
    # 1. Clear all old schedules cleanly via shelly_api
    delete_schedules()

    events_to_create = []

    if custom_events:
        for hour, minute, weekday_str, state in custom_events:
            events_to_create.append(
                (str(minute), str(hour), weekday_str.upper(), state)
            )
    else:
        now = datetime.now()
        past_on = now - timedelta(hours=2)
        past_off = past_on + timedelta(minutes=30)
        future_on = now + timedelta(hours=2)
        future_off = future_on + timedelta(minutes=30)

        relative_events = [
            (past_on, True),
            (past_off, False),
            (future_on, True),
            (future_off, False),
        ]

        for dt, state in relative_events:
            weekday_str = WEEKDAYS[dt.weekday()]
            events_to_create.append(
                (str(dt.minute), str(dt.hour), weekday_str, state)
            )

    # 2. Send all events via shelly_api.create_schedule
    for minutes, hour, weekday, state in events_to_create:
        report = create_schedule(minutes, hour, weekday, state)
        print(f"Seeded -> {report}")


#TBD test against previously imported prices from spot-hinta.fi
def load_mock_prices(file_path: str) -> list[dict]:
    """Loads saved spot-price JSON files for offline testing."""
    with open(file_path, "r", encoding="utf-8") as f:
        return json.load(f)


if __name__ == "__main__":
    print(f"Testing against Shelly at {g.RPC_URL} (TIME_15={g.TIME_15})")
    #create_test_schedules()
    create_test_schedules(custom_events=[(23, 45, "TUE", True), (0, 0, "WED", False)])
    #cleanup_old_schedules()
