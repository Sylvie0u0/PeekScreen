"""设置：全部从环境变量读（想用 .env 的话自己 load 进来）。"""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WEB = ROOT / "web"
DATA = Path(os.getenv("DATA_DIR", ROOT / "data"))
DB_PATH = DATA / "chat.db"
UPLOADS = DATA / "uploads"

# 两次查岗至少隔多久（秒）。默认 10 分钟：省钱，也别一直盯着。
GAP = float(os.getenv("CHECK_GAP", "600"))
# 聊天服务不跑在她那台 Mac 上时：指向身边那台 Mac 上的 tools/agent.py，比如 http://my-macbook:8790
AGENT = os.getenv("CHECKUP_AGENT", "").strip()
AGENT_TOKEN = os.getenv("CHECKUP_TOKEN", "").strip()
# 演示用：不是 Mac、或者不想真截屏时，画一张假的屏幕
FAKE = os.getenv("FAKE_CAPTURE", "").strip() not in ("", "0", "false")
