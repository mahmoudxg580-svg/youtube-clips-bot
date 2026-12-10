"""End-to-end test of the real handle_url path without touching Telegram."""
import asyncio, os, sys, types

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import bot as b


class Status:
    def __init__(self): self.n = 0
    async def edit_text(self, text, **kw):
        self.n += 1
        print(f"[status {self.n}] {str(text)[:160]}", flush=True)


class FakeMsg:
    def __init__(self, text, uid):
        self.text = text
        self.from_user = types.SimpleNamespace(id=uid)
        self.status = Status()
    async def answer(self, text=None, **kw):
        print(f"[answer] {str(text)[:160]}", flush=True)
        return self.status
    async def answer_video(self, file, caption=None, **kw):
        p = getattr(file, "path", None)
        size = os.path.getsize(p) if p and os.path.exists(p) else -1
        print(f"[video] {p} {size} bytes | caption={str(caption)[:100]}", flush=True)


async def main():
    url = sys.argv[1]
    print("extracted url:", b.youtube_url(url), flush=True)
    msg = FakeMsg(url, 8532272549)
    print("admin allowed:", not await b.deny_if_needed(msg), flush=True)
    import traceback
    try:
        await b.handle_url(msg)
    except BaseException:
        traceback.print_exc()
    print("HANDLER_TEST_DONE", flush=True)


asyncio.run(main())
