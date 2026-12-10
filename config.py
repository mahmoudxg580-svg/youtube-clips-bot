import os
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = os.getenv("BOT_TOKEN", "").strip()
ADMIN_IDS = {int(x) for x in os.getenv("ADMIN_IDS", "").split(",") if x.strip().isdigit()}
WORK_DIR = os.getenv("WORK_DIR", "./work")
MIN_CLIP = int(os.getenv("MIN_CLIP", 25))
MAX_CLIP = int(os.getenv("MAX_CLIP", 60))
MAX_CLIPS = int(os.getenv("MAX_CLIPS", 3))
BURN_SUBS = os.getenv("BURN_SUBS", "0") in ("1", "true", "True")

os.makedirs(WORK_DIR, exist_ok=True)
