# Shelly Spot-Price Scheduler

An automated Python scheduler designed specifically for controlling a **domestic hot water boiler** via a **single Shelly Gen2+ relay switch** (`Switch.Set`, `id=0`). It fetches hourly or 15-minute electricity spot prices from [spot-hinta.fi](https://spot-hinta.fi) and configures optimal ON/OFF heating schedules on the device via its local RPC API.

## Features

- **Flexible Resolution (`TIME_15`)**: Supports both 1-hour and 15-minute electricity pricing intervals.
- **Sequential Period Merging**: Automatically merges consecutive cheap periods into continuous ON/OFF blocks to stay well within Shelly's 20-schedule hardware limit.
- **Seamless Midnight Rollover**: Preserves remaining schedules from the current day (including `00:00` shutoffs) and merges them with tomorrow's schedule so active heating periods don't bounce at midnight.
- **Secure Credential Handling**: Supports OS-level credential storage via Python `keyring` (Windows Credential Manager, macOS Keychain, Linux Secret Service) or `.env` configuration.
- **Price History & Daily Logging**: Automatically archives daily raw JSON price responses to `price_history/` and writes rotating daily execution logs to `logs/`.
- **Email Reporting & Debug Mode**: Optional email notifications for scheduled periods and errors, plus a dry-run `DEBUG_MODE` for safe testing.

## Project Structure

```text
shelly_scheduling/
├── config.py                     # Pydantic settings, paths, and keyring integration
├── shelly_api.py                 # Shelly Gen2+ RPC client, schedule cleanup, and creation
├── shelly_scheduler.py           # Main scheduler script (price fetching & logic)
├── test/
│   ├── test_scheduler.py         # Offline & live test helpers for schedule verification
│   └── delete_all_schedules.py   # Utility script to wipe all schedules from Shelly during testing
├── misc/
│   └── keyring_password.py       # Helper script for saving/checking credentials in keyring
├── .env.example                  # Example environment configuration template
├── requirements.txt              # Python dependencies
├── price_history/                # Auto-generated daily JSON price archives (git-ignored)
└── logs/                         # Auto-generated daily log files (git-ignored)
```

## Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/forestemp/shelly-scheduler.git
   cd shelly-scheduler
   ```

2. **Create a virtual environment and install dependencies:**
   ```bash
   python -m venv .venv
   # Windows:
   .venv\Scripts\activate
   # Linux/macOS:
   source .venv/bin/activate

   pip install -r requirements.txt
   ```

3. **Configure environment settings:**
   Copy `.env.example` to `.env` and adjust the values to match your setup:
   ```bash
   cp .env.example .env
   ```

## Configuration (`.env` & `keyring`)

| Variable | Default | Description |
| :--- | :--- | :--- |
| `DEBUG_MODE` | `False` | If `True`, simulates scheduling without sending changes to Shelly. |
| `CHEAPEST_PERIODS` | `4` | Number of cheapest hours or 15-minute slots to schedule. |
| `TIME_15` | `True` | `True` for 15-minute intervals, `False` for 1-hour intervals. |
| `DAY_PRICE_ADD` | `0.0` | Optional price margin added to spot prices. |
| `SHELLY_IP` | `192.168.1.100` | Local IP address of your Shelly Gen2+ device. |
| `SHELLY_USER` | `admin` | Shelly RPC username (default is `admin`). |
| `USE_SHELLY_PW` | `False` | Set to `True` if authentication is enabled on the Shelly device. |
| `SHELLY_PW` | *(empty)* | Leave empty to fetch password securely from `keyring`. |
| `USE_EMAIL` | `False` | Enable or disable email summaries and error alerts. |
| `MAIL_ADDRESS` | — | Sender/recipient email address. |
| `MAIL_PASSWORD` | *(empty)* | Leave empty to fetch password securely from `keyring`. |

### Enabling Authentication on the Shelly Device

If you want to protect your Shelly device with a password (`USE_SHELLY_PW=True`):

1. Open the Shelly local web interface in your browser: `http://<SHELLY_IP>/#/settings/authentication` (or navigate to **Settings -> Authentication**).
2. Check **Enable password protected device**.
3. Enter your desired password (Shelly uses `admin` as the fixed default username) and click **Save settings**.

### Email Security Note (App Passwords)

When enabling automated email reporting (`USE_EMAIL=True`), do **not** use your primary email account password. Instead, generate a dedicated **App Password** (e.g., via Google Account Security settings for Gmail) or use an equivalent restricted SMTP token for automated sending.

### Storing Passwords with `keyring` (Recommended)

Instead of storing plaintext passwords in `.env`, save them directly to your operating system's credential manager. You can do this either via the CLI or by using the helper script in `misc/keyring_password.py`:

**Option A: Command line**
```bash
# Store Shelly RPC password
keyring set shelly_rpc admin

# Store Email App Password (if USE_EMAIL=True)
keyring set mail your.email@gmail.com
```

**Option B: Helper script (`misc/keyring_password.py`)**
Edit the commented lines in `misc/keyring_password.py` with your credentials and run it once (remember not to commit your real passwords back to Git):
```bash
python misc/keyring_password.py
```

## Usage

Run the main scheduler script:
```bash
python shelly_scheduler.py
```

### Testing

- **Verify schedule logic & midnight rollover:**
  ```bash
  python test/test_scheduler.py
  ```

- **Clear all schedules from the Shelly device:**
  ```bash
  python test/delete_all_schedules.py
  ```
