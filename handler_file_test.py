"""اختبار مسار الملف (فيديو مبعوت للبوت) بدون تليجرام: bot.download مزيّف ينسخ ملف محلي."""
import asyncio, os, shutil, sys, types

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import bot as b

SRC = os.environ.get("TEST_SRC", "/tmp/test_src.mp4")


class Status:
    def __init__(self):
        self.n = 0
        self.message_id = 1
    async def edit_text(self, text, **kw):
        self.n += 1
        print(f"[status {self.n}] {str(text)[:180]}", flush=True)


class FakeMsg:
    def __init__(self, media):
        self.video = None
        self.document = media
        self.text = None
        self.from_user = types.SimpleNamespace(id=8532272549)
        self.chat = types.SimpleNamespace(id=8532272549)
        self.status = Status()
    async def answer(self, text=None, **kw):
        print(f"[answer] {str(text)[:220]}", flush=True)
        return self.status
    async def answer_video(self, file, caption=None, **kw):
        p = getattr(file, "path", None)
        size = os.path.getsize(p) if p and os.path.exists(p) else -1
        print(f"[video] {os.path.basename(p or '?')} {size} bytes | {str(caption)[:90]}", flush=True)


class FakeBot:
    async def get_file(self, file_id):
        return types.SimpleNamespace(file_path="documents/file_1.mp4")
    async def download(self, media, destination=None, **kw):
        shutil.copy(SRC, destination)
        return destination


b.bot = FakeBot()
b.JOBS_FILE = "/tmp/test_jobs_handler.json"
if os.environ.get("TEST_TIMEOUT"):
    b.JOB_TIMEOUT = int(os.environ["TEST_TIMEOUT"])


async def main():
    size = os.path.getsize(SRC)
    print(f"source {SRC} {size} bytes", flush=True)
    media = types.SimpleNamespace(file_name="test.mp4", mime_type="video/mp4",
                                  file_size=size, file_id="fake-file-id")
    print("_media_of picks it up:", b._media_of(FakeMsg(media)) is not None, flush=True)
    await b.handle_file(FakeMsg(media))

    print("--- oversize branch ---", flush=True)
    big = types.SimpleNamespace(file_name="big.mp4", mime_type="video/mp4",
                                file_size=25 * 1024 * 1024, file_id="fake-big")
    await b.handle_file(FakeMsg(big))

    print("--- non-video document ignored ---", flush=True)
    txt = types.SimpleNamespace(file_name="notes.txt", mime_type="text/plain",
                                file_size=100, file_id="fake-txt")
    print("_media_of(txt) is None:", b._media_of(FakeMsg(txt)) is None, flush=True)
    print("jobs file at end:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)
    print("FILE_TEST_DONE", flush=True)


asyncio.run(main())
