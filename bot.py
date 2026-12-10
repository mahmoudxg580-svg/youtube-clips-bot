import asyncio
import html
import json
import logging
import os
import re
import shutil
import time
import uuid
from urllib.parse import urlparse

from aiogram import Bot, Dispatcher, F, Router
from aiogram.client.default import DefaultBotProperties
from aiogram.types import Message, FSInputFile
from aiogram.filters import Command
from aiogram.enums import ParseMode

import config
from downloader import get_info, download, download_direct
from segments import pick_segments
from editor import make_clip

logger = logging.getLogger("clipsbot")

router = Router()
bot = Bot(
    config.BOT_TOKEN,
    default=DefaultBotProperties(parse_mode=ParseMode.HTML),
)
dp = Dispatcher()
dp.include_router(router)

# يقبل watch?v= و shorts و live و embed و m./music. و youtu.be، مع أو بدون https://
URL_RE = re.compile(
    r"(?:https?://)?(?:www\.|m\.|music\.)?"
    r"(?:youtube\.com/(?:watch\?(?:[^\s#]*&)?v=|shorts/|live/|embed/)|youtu\.be/)"
    r"([A-Za-z0-9_-]{11})"
)


def youtube_url(text: str) -> str | None:
    """يرجّع رابط يوتيوب موحّد من أي نص، أو None إذا ما فيه رابط."""
    m = URL_RE.search(text or "")
    return f"https://youtu.be/{m.group(1)}" if m else None


ANY_URL_RE = re.compile(r"https?://[^\s<>\"']+")


def direct_url(text: str) -> str | None:
    """رابط مش يوتيوب: ملف فيديو مباشر أو m3u8. بيرجّع None لو فيه رابط يوتيوب."""
    if youtube_url(text or ""):
        return None
    m = ANY_URL_RE.search(text or "")
    return m.group(0) if m else None

# صيغ الفيديو المقبولة كملف مباشر
VIDEO_EXTS = {".mp4", ".mov", ".mkv", ".webm", ".m4v", ".avi", ".mpeg", ".mpg"}
# حد Bot API لتنزيل ملف عبر getFile
MAX_FILE_MB = 20

# سقف الشغل: لو المهمة عدّت المدة دي نوقف ونقول للمستخدم
# على استضافة بمعالج بطيء (Render المجاني) اظبط JOB_TIMEOUT_MIN=45
JOB_TIMEOUT = int(os.getenv("JOB_TIMEOUT_MIN", "12")) * 60
# ملف المهام اللي شغالة، عشان نعرف نصلّح الرسائل المعلّقة بعد أي restart
JOBS_FILE = os.path.join("run", "jobs.json")
RECOVERY_TEXT = (
    "⚠️ السيرفر وقف وأنا في نص الشغل، فالمقاطع ما كملتش.\n"
    "ابعت الفيديو تاني لو لسه محتاجه."
)
TIMEOUT_TEXT = (
    f"⏱️ الشغل عدّى {JOB_TIMEOUT // 60} دقيقة فوقفت، غالبًا الفيديو طويل أو الجودة عالية.\n"
    "جرّب فيديو أقصر أو نسخة 720p."
)


def _jobs_load() -> dict:
    try:
        with open(JOBS_FILE, encoding="utf-8") as f:
            return json.load(f)
    except Exception:
        return {}


def _jobs_save(jobs: dict) -> None:
    try:
        os.makedirs(os.path.dirname(JOBS_FILE), exist_ok=True)
        tmp = JOBS_FILE + ".tmp"
        with open(tmp, "w", encoding="utf-8") as f:
            json.dump(jobs, f)
        os.replace(tmp, JOBS_FILE)
    except Exception as e:
        logger.warning("jobs file write failed: %s", type(e).__name__)


def job_start(chat_id: int, message_id: int) -> str:
    jobs = _jobs_load()
    jid = uuid.uuid4().hex[:12]
    jobs[jid] = {"chat_id": chat_id, "message_id": message_id, "started": time.time()}
    _jobs_save(jobs)
    return jid


def job_end(jid: str) -> None:
    jobs = _jobs_load()
    if jobs.pop(jid, None) is not None:
        _jobs_save(jobs)


async def recover_jobs() -> None:
    """أي مهمة فضلت في الملف معناها إن العملية ماتت في نصها: نصلّح رسالتها ونفضّي الملف."""
    jobs = _jobs_load()
    if not jobs:
        return
    logger.warning("recovering %d interrupted job(s)", len(jobs))
    for jid, j in jobs.items():
        try:
            await bot.edit_message_text(
                chat_id=j.get("chat_id"), message_id=j.get("message_id"), text=RECOVERY_TEXT
            )
        except Exception as e:
            logger.warning("recovery edit failed for %s: %s", jid, type(e).__name__)
    _jobs_save({})


def human(sec: float) -> str:
    m, s = divmod(int(sec), 60)
    return f"{m}:{s:02d}"


def is_admin(user_id: int) -> bool:
    """مسموح فقط للمشرفين إذا حُدّدوا."""
    if not config.ADMIN_IDS:
        return True
    return user_id in config.ADMIN_IDS


async def deny_if_needed(msg: Message) -> bool:
    """يرجّع True إذا المستخدم مش مشرف (والرد انبعت)."""
    if is_admin(msg.from_user.id):
        return False
    await msg.answer("⛔️ هذا البوت للاستخدام الخاص.")
    return True


@router.message(Command("start"))
async def start(msg: Message):
    if await deny_if_needed(msg):
        return
    await msg.answer(
        "🎬 <b>قاطع الفيديوهات</b>\n\n"
        "ابعتلي رابط يوتيوب (أفضل جهد)، أو ملف فيديو حتى ٢٠ ميجا، وأنا أطلعلك مقاطع عمودية ٩:١٦.\n\n"
        "/help — المساعدة\n"
        "/cancel — إلغاء"
    )


@router.message(Command("help"))
async def help_(msg: Message):
    if await deny_if_needed(msg):
        return
    await msg.answer(
        "📖 <b>طريقة الاستخدام</b>\n\n"
        "• رابط يوتيوب: أفضل جهد — بعض الفيديوهات يوتيوب بيرفضها من السيرفر.\n"
        f"• ملف فيديو: mp4 / mov / mkv / webm، أقصى حجم {MAX_FILE_MB} ميجا.\n\n"
        f"⚙️ مدة المقطع: {config.MIN_CLIP}-{config.MAX_CLIP} ثانية — "
        f"أقصى عدد مقاطع: {config.MAX_CLIPS}\n\n"
        "💡 اختر فيديو فيه كلام واضح."
    )


@router.message(Command("cancel"))
async def cancel(msg: Message):
    if await deny_if_needed(msg):
        return
    await msg.answer("تم الإلغاء ✅")


@router.message(Command("clips"))
async def clips_cmd(msg: Message):
    """نفس مسار الرابط، لكن عبر الأمر /clips <رابط> المذكور في /start."""
    if await deny_if_needed(msg):
        return
    if not youtube_url(msg.text or ""):
        await msg.answer("ابعت الأمر مع رابط يوتيوب:\n/clips https://youtu.be/XXXXXXXXXXX")
        return
    await handle_url(msg)


async def _render_clips(msg: Message, status, src: str, title: str, total: float | None = None) -> None:
    """يقص المقاطع من ملف محلي ويرسلها. مشترك بين مسار الرابط ومسار الملف."""
    work = os.path.dirname(src)
    if not total:
        total = await asyncio.to_thread(_probe_duration, src)
    segs = pick_segments(src, total, config.MIN_CLIP, config.MAX_CLIP, config.MAX_CLIPS)
    if not segs:
        await status.edit_text("❌ ما قدرت ألاقي مقاطع مناسبة في الفيديو ده.")
        return
    files = []
    for i, s in enumerate(segs, 1):
        out = os.path.join(work, f"clip_{i}.mp4")
        await asyncio.to_thread(make_clip, src, s.start, s.end, out)
        files.append((out, s))
    await status.edit_text(f"✅ جاهز! {len(files)} مقطع 📦")
    for out, s in files:
        cap = f"✂️ {human(s.start)} — {human(s.end)}\n🎬 {html.escape(title)}"
        await msg.answer_video(FSInputFile(out), caption=cap, supports_streaming=True)


@router.message(lambda msg: bool(msg.text and youtube_url(msg.text)))
async def handle_url(msg: Message):
    if await deny_if_needed(msg):
        return
    url = youtube_url(msg.text)
    logger.info("url from user=%s: %s", msg.from_user.id, url)
    work = os.path.join(config.WORK_DIR, uuid.uuid4().hex)
    os.makedirs(work, exist_ok=True)
    status = await msg.answer("⏳ جارٍ التحميل من يوتيوب…")
    jid = job_start(msg.chat.id, status.message_id)

    async def _job():
        info = await asyncio.to_thread(get_info, url)
        title = info.get("title", "video")
        duration = float(info.get("duration") or 0)
        await status.edit_text(f"🎬 <b>{html.escape(title)}</b>\n⏳ جارٍ التحميل والتحضير…")
        path, _dl_info = await asyncio.to_thread(download, url, work)
        await _render_clips(msg, status, path, title, duration or None)

    try:
        await asyncio.wait_for(_job(), timeout=JOB_TIMEOUT)
    except asyncio.TimeoutError:
        await status.edit_text(TIMEOUT_TEXT)
    except Exception as e:
        await status.edit_text(f"❌ صار خطأ: {type(e).__name__}: {html.escape(str(e)[:300])}")
    finally:
        job_end(jid)
        shutil.rmtree(work, ignore_errors=True)


def _media_of(msg: Message):
    """يرجّع الفيديو/الملف لو الرسالة فيها فيديو، وإلا None."""
    if msg.video is not None:
        return msg.video
    doc = msg.document
    if doc is None:
        return None
    mime = (doc.mime_type or "").lower()
    ext = os.path.splitext(doc.file_name or "")[1].lower()
    if mime.startswith("video/") or ext in VIDEO_EXTS:
        return doc
    return None


@router.message(lambda msg: _media_of(msg) is not None)
async def handle_file(msg: Message):
    """مسار الملف: فيديو مبعوت للبوت مباشرة، بدون يوتيوب."""
    if await deny_if_needed(msg):
        return
    media = _media_of(msg)
    title = media.file_name or "فيديو"
    size = media.file_size or 0
    logger.info("file from user=%s: %s (%s bytes)", msg.from_user.id, title, size)
    if size > MAX_FILE_MB * 1024 * 1024:
        await msg.answer(
            f"❌ الملف {size / 1048576:.1f} ميجا، وتليجرام ما بتنزّلش للبوت أكتر من {MAX_FILE_MB} ميجا.\n"
            "ابعت نسخة أقصر أو بجودة أقل (720p مثلًا)، أو ابعت لينك تحميل مباشر للفيديو وأنا أنزّله بنفسي."
        )
        return
    work = os.path.join(config.WORK_DIR, uuid.uuid4().hex)
    os.makedirs(work, exist_ok=True)
    status = await msg.answer("⏳ جارٍ تنزيل الملف…")
    jid = job_start(msg.chat.id, status.message_id)
    ext = os.path.splitext(title)[1].lower() or ".mp4"
    src = os.path.join(work, "input" + ext)

    async def _job():
        await bot.download(media, destination=src)
        await status.edit_text(f"🎬 <b>{html.escape(title)}</b>\n⏳ جارٍ القص…")
        await _render_clips(msg, status, src, title)

    try:
        await asyncio.wait_for(_job(), timeout=JOB_TIMEOUT)
    except asyncio.TimeoutError:
        await status.edit_text(TIMEOUT_TEXT)
    except Exception as e:
        await status.edit_text(f"❌ صار خطأ: {type(e).__name__}: {html.escape(str(e)[:300])}")
    finally:
        job_end(jid)
        shutil.rmtree(work, ignore_errors=True)


@router.message(lambda msg: bool(msg.text and direct_url(msg.text)))
async def handle_direct(msg: Message):
    """رابط تحميل مباشر (mp4/webm/m3u8) — للفيديوهات اللي أكبر من سقف تليجرام."""
    if await deny_if_needed(msg):
        return
    url = direct_url(msg.text)
    title = os.path.basename(urlparse(url).path) or "video"
    logger.info("direct url from user=%s: %s", msg.from_user.id, url)
    work = os.path.join(config.WORK_DIR, uuid.uuid4().hex)
    os.makedirs(work, exist_ok=True)
    status = await msg.answer("⏳ جارٍ تنزيل الرابط…")
    jid = job_start(msg.chat.id, status.message_id)

    async def _job():
        src = await asyncio.to_thread(download_direct, url, work)
        await status.edit_text(f"🎬 <b>{html.escape(title)}</b>\n⏳ جارٍ القص…")
        await _render_clips(msg, status, src, title)

    try:
        await asyncio.wait_for(_job(), timeout=JOB_TIMEOUT)
    except asyncio.TimeoutError:
        await status.edit_text(TIMEOUT_TEXT)
    except Exception as e:
        await status.edit_text(f"❌ صار خطأ: {type(e).__name__}: {html.escape(str(e)[:300])}")
    finally:
        job_end(jid)
        shutil.rmtree(work, ignore_errors=True)


def _probe_duration(path: str) -> float:
    import subprocess
    out = subprocess.run(
        ["ffprobe", "-v", "quiet", "-show_entries", "format=duration",
         "-of", "default=noprint_wrappers=1:nokey=1", path],
        capture_output=True, text=True)
    try:
        return float(out.stdout.strip())
    except Exception:
        return 0.0


@router.message()
async def log_unmatched(msg: Message):
    """تشخيص فقط: يسجّل أي رسالة ما طابقها أي هاندلر، ولا يرد على المستخدم."""
    try:
        body = msg.text or msg.caption or ""
        logger.warning(
            "unmatched message: user=%s type=%s len=%d text=%r",
            msg.from_user.id if msg.from_user else None,
            msg.content_type,
            len(body),
            body[:200],
        )
    except Exception:
        pass


async def main():
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    # سيرفر صغير للاستضافة اللي بتطلب بورت + self-ping (مش بيعمل حاجة محليًا)
    try:
        import healthserver
        srv = healthserver.start()
        if srv:
            logger.info("health server on port %s", os.environ.get("PORT"))
    except Exception as e:
        logger.warning("health server failed: %s", type(e).__name__)
    await recover_jobs()
    await dp.start_polling(bot)


if __name__ == "__main__":
    asyncio.run(main())
