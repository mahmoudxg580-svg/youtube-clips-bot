"""اختبار مسار الرابط المباشر عبر سيرفر HTTP محلي، بدون تليجرام."""
import asyncio, os, sys, types

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import bot as b

b.JOBS_FILE = "/tmp/test_jobs_direct.json"
URL = os.environ.get("TEST_URL", "http://127.0.0.1:8765/test_src.mp4")


class Status:
    def __init__(self):
        self.n = 0
        self.message_id = 7
    async def edit_text(self, text, **kw):
        self.n += 1
        print(f"[status {self.n}] {str(text)[:180]}", flush=True)


class FakeMsg:
    def __init__(self, text):
        self.text = text
        self.video = None
        self.document = None
        self.from_user = types.SimpleNamespace(id=8532272549)
        self.chat = types.SimpleNamespace(id=8532272549)
        self.status = Status()
    async def answer(self, text=None, **kw):
        print(f"[answer] {str(text)[:180]}", flush=True)
        return self.status
    async def answer_video(self, file, caption=None, **kw):
        p = getattr(file, "path", None)
        size = os.path.getsize(p) if p and os.path.exists(p) else -1
        print(f"[video] {os.path.basename(p or '?')} {size} bytes | {str(caption)[:90]}", flush=True)


async def main():
    msg = FakeMsg(URL)
    print("direct_url picks it up:", b.direct_url(msg.text), flush=True)
    await b.handle_direct(msg)
    print("jobs file at end:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)
    print("DIRECT_TEST_DONE", flush=True)


asyncio.run(main())
