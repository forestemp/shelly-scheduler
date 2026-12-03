import os
import sys

# Add parent directory to sys.path so config and shelly_api can be imported
sys.path.append(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from config import g
from shelly_api import delete_schedules

if __name__ == "__main__":
    print(f"Deleting all schedules from Shelly at {g.RPC_URL}...")
    delete_schedules()
    print("Done! All schedules have been cleared.")
