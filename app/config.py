import os
from dataclasses import dataclass
from dotenv import load_dotenv

load_dotenv()

@dataclass(frozen=True)
class Config:
    bot_token: str
    database_url: str
    admin_ids: set[int]

def load_config() -> Config:
    bot_token = os.getenv("BOT_TOKEN", "").strip()
    database_url = os.getenv("DATABASE_URL", "").strip()
    admin_raw = os.getenv("ADMIN_IDS", "").strip()

    admins: set[int] = set()
    if admin_raw:
        for x in admin_raw.split(","):
            x = x.strip()
            if x:
                admins.add(int(x))

    if not bot_token:
        raise RuntimeError("BOT_TOKEN is empty (.env)")
    if not database_url:
        raise RuntimeError("DATABASE_URL is empty (.env)")

    return Config(bot_token=bot_token, database_url=database_url, admin_ids=admins)