import os
import sys
from pydantic_settings import BaseSettings, SettingsConfigDict

# Global constants
WEEKDAYS = ("MON", "TUE", "WED", "THU", "FRI", "SAT", "SUN")
TOMORROW_URL = "https://api.spot-hinta.fi/DayForward"
TODAY_URL = "https://api.spot-hinta.fi/Today"

# Path management (works both as .py script and compiled .exe)
if getattr(sys, "frozen", False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.dirname(os.path.abspath(__file__))

dotenv_path = os.path.join(BASE_DIR, ".env")


class GeneralConf(BaseSettings):
    DEBUG_MODE: bool = False
    DAY_PRICE_ADD: float = 0.0
    CHEAPEST_PERIODS: int = 4
    TIME_15: bool = True

    USE_SHELLY_PW: bool = False
    SHELLY_USER: str = "admin"
    SHELLY_DEVICE_NAME: str = "Oletus"
    SHELLY_IP: str = "192.168.1.100"

    USE_EMAIL: bool = False
    MAIL_ADDRESS: str = "jotain@gmail.com"

    SHELLY_PW: str | None = None
    MAIL_PASSWORD: str | None = None

    @property
    def RPC_URL(self) -> str:
        return f"http://{self.SHELLY_IP}/rpc"

    @property
    def shelly_password(self) -> str | None:
        if self.SHELLY_PW and self.SHELLY_PW.strip():
            return self.SHELLY_PW
        import keyring

        return keyring.get_password("shelly_rpc", self.SHELLY_USER)

    @property
    def email_password(self) -> str | None:
        if not self.USE_EMAIL:
            return None
        if self.MAIL_PASSWORD and self.MAIL_PASSWORD.strip():
            return self.MAIL_PASSWORD
        import keyring

        return keyring.get_password("mail", self.MAIL_ADDRESS)

    model_config = SettingsConfigDict(
        env_file=dotenv_path,
        env_prefix="",
        extra="ignore",
        case_sensitive=False,
    )


g = GeneralConf(_env_file=dotenv_path)
