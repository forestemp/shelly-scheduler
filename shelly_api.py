from datetime import datetime, timedelta
from loguru import logger
import requests
from requests.auth import HTTPDigestAuth
from config import WEEKDAYS, g
import json


def send_rpc(payload: dict) -> dict:
    """Sends an RPC request to Shelly with optional Digest Auth and error logging."""
    auth = (
        HTTPDigestAuth(g.SHELLY_USER, g.shelly_password)
        if g.USE_SHELLY_PW
        else None
    )

    response = requests.post(g.RPC_URL, json=payload, auth=auth, timeout=5)
    if response.status_code != 200:
        logger.error(f"Shelly RPC failed ({payload.get('method')}): {response}")
        raise RuntimeError(
            f"Unexpected HTTP status code: {response.status_code}"
        )

    return response.json()

def create_schedule(
    minutes: str, hour: str, weekday: str, switch_on: bool
) -> str:
    """Creates a single Schedule.Create job on Shelly via send_rpc and returns

    a formatted report line for email notifications.
    """
    payload = {
        "id": 1,
        "method": "Schedule.Create",
        "params": {
            "enable": True,
            "timespec": f"0 {minutes} {hour} * * {weekday}",
            "calls": [
                {"method": "Switch.Set", "params": {"id": 0, "on": switch_on}}
            ],
        },
    }

    logger.info(f"JSON to send: {json.dumps(payload)}")
    report = f"{weekday} {hour} {minutes}  Switch ON: {switch_on}"

    if g.DEBUG_MODE:
        logger.info("Debug mode: not setting schedules.")
        return f"Debug mode: not sending to shelly schedule:  {report}"

    # send_rpc handles auth, timeout, status check, and raises RuntimeError on failure
    result = send_rpc(payload)
    # Extra safeguard: verify Shelly actually assigned a schedule ID (max 20 limit)
    job_id = result.get("result", {}).get("id")
    if job_id is None:
        logger.warning(
            f"Shelly did not return a job ID (20-schedule limit may be full): {result}"
        )
    else:
        logger.info(f"Created schedule ID {job_id}: {report}")

    return report

#not in use now
def delete_schedules() -> None:
    """Deletes all existing schedules on the Shelly device using Schedule.DeleteAll."""
    payload = {
        "id": 1,
        "method": "Schedule.DeleteAll",
    }

    # send_rpc handles auth, timeout, status check, and raises RuntimeError on failure
    send_rpc(payload)
    logger.info("All old schedules deleted from Shelly.")


def cleanup_old_schedules() -> int:
    """Deletes schedules that have already passed, keeping today's future

    schedules and tomorrow's schedules intact.
    """
    now = datetime.now()
    today_str = WEEKDAYS[now.weekday()]
    tomorrow_str = WEEKDAYS[(now.weekday() + 1) % 7]

    data = send_rpc({"id": 1, "method": "Schedule.List"})
    jobs = data.get("result", {}).get("jobs", [])

    deleted_count = 0

    for job in jobs:
        job_id = job["id"]
        parts = job["timespec"].split()

        if len(parts) < 6:
            continue

        minute = int(parts[1])
        hour = int(parts[2])
        weekday = parts[5].upper()

        should_delete = False

        if weekday == today_str:
            if (hour, minute) <= (now.hour, now.minute):
                should_delete = True
        elif weekday != tomorrow_str:
            should_delete = True

        if should_delete:
            send_rpc(
                {
                    "id": 1,
                    "method": "Schedule.Delete",
                    "params": {"id": job_id},
                }
            )
            deleted_count += 1
            logger.info(f"Deleted past schedule ID {job_id}: {job['timespec']}")
        else:
            logger.debug(
                f"Kept upcoming schedule ID {job_id}: {job['timespec']}"
            )

    logger.info(f"Cleanup finished: {deleted_count} old schedules deleted.")
    return deleted_count

def fetch_remaining_today_and_clear() -> list[dict]:
    """Reads today's upcoming schedule events AND tomorrow's 00:00 shutoff from Shelly,

    deletes all schedules on the device, and returns the remaining events.
    """
    now = datetime.now()
    today_str = WEEKDAYS[now.weekday()]
    tomorrow_str = WEEKDAYS[(now.weekday() + 1) % 7]

    # 1. Fetch existing schedules
    data = send_rpc({"id": 1, "method": "Schedule.List"})
    jobs = data.get("result", {}).get("jobs", [])

    remaining_events = []

    for job in jobs:
        if not job.get("enable", True):
            continue

        parts = job["timespec"].split()
        if len(parts) < 6:
            continue

        minute = int(parts[1])
        hour = int(parts[2])
        weekday = parts[5].upper()

        # Keep today's future events AND tomorrow's midnight (00:00) shutoff
        is_today_future = weekday == today_str and (hour, minute) > (
            now.hour,
            now.minute,
        )
        is_tomorrow_midnight = (
            weekday == tomorrow_str and hour == 0 and minute == 0
        )

        if is_today_future or is_tomorrow_midnight:
            target_dt = now if weekday == today_str else now + timedelta(days=1)
            for call in job.get("calls", []):
                if call.get("method") == "Switch.Set":
                    state = call.get("params", {}).get("on")
                    event_dt = target_dt.replace(
                        hour=hour, minute=minute, second=0, microsecond=0
                    )
                    remaining_events.append({"time": event_dt, "on": state})

    # 2. Wipe all old schedules clean (safe now that future events are saved in memory)
    delete_schedules()
    logger.info(
        f"Cleared all schedules. Saved {len(remaining_events)} remaining events."
    )

    return remaining_events


