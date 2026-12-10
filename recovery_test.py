"""اختبار استرجاع المهام المعلّقة بعد restart، بدون أي اتصال بتليجرام."""
import asyncio, json, os, sys

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, ROOT)
os.chdir(ROOT)
import bot as b

# ملف مهام منفصل عشان ما نلمسش ملف البوت الشغّال
b.JOBS_FILE = "/tmp/test_jobs_recovery.json"


class FakeBot:
    def __init__(self):
        self.calls = []
    async def edit_message_text(self, **kw):
        self.calls.append(kw)


async def main():
    fb = FakeBot()
    b.bot = fb

    # 1) مهمة معلّقة من تشغيل سابق
    with open(b.JOBS_FILE, "w", encoding="utf-8") as f:
        json.dump({"abc123": {"chat_id": 8532272549, "message_id": 4242, "started": 0}}, f)
    print("seeded:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)
    await b.recover_jobs()
    print("edit calls:", fb.calls, flush=True)
    print("jobs file after recovery:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)

    # 2) دورة عادية: start ثم end
    jid = b.job_start(11, 22)
    print("after start:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)
    b.job_end(jid)
    print("after end:", open(b.JOBS_FILE, encoding="utf-8").read(), flush=True)

    # 3) ملف فاضي = مفيش أي تعديل
    before = len(fb.calls)
    await b.recover_jobs()
    print("no-op recovery added calls:", len(fb.calls) - before, flush=True)
    print("RECOVERY_TEST_DONE", flush=True)


asyncio.run(main())
