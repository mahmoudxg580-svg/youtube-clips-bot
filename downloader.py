"""تنزيل صوت/فيديو من يوتيوب عبر yt-dlp."""
import os
import yt_dlp


def get_info(url: str) -> dict:
    opts = {
        "quiet": True,
        "no_warnings": True,
        "skip_download": True,
        "noplaylist": True,
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        return ydl.extract_info(url, download=False)


def download(url: str, outdir: str) -> tuple[str, dict]:
    """ينزّل الفيديو بصيغة mp4 ويارجع (مسار الملف, info)."""
    os.makedirs(outdir, exist_ok=True)
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "format": "bestvideo[height<=1080][ext=mp4]+bestaudio[ext=m4a]/best[ext=mp4]/best",
        "merge_output_format": "mp4",
        "outtmpl": os.path.join(outdir, "%(id)s.%(ext)s"),
        "postprocessors": [{"key": "FFmpegVideoConvertor", "preferedformat": "mp4"}],
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        path = ydl.prepare_filename(info)
        final = os.path.splitext(path)[0] + ".mp4"
        if not os.path.exists(final):
            final = path
        return final, info


def download_direct(url: str, outdir: str, max_mb: int = 300) -> str:
    """ينزّل رابط مباشر (mp4/webm/m3u8) عبر yt-dlp، بحد أقصى للحجم."""
    os.makedirs(outdir, exist_ok=True)
    opts = {
        "quiet": True,
        "no_warnings": True,
        "noplaylist": True,
        "max_filesize": max_mb * 1024 * 1024,
        "outtmpl": os.path.join(outdir, "input.%(ext)s"),
        "merge_output_format": "mp4",
    }
    with yt_dlp.YoutubeDL(opts) as ydl:
        info = ydl.extract_info(url, download=True)
        if not info:
            raise RuntimeError(f"الرابط مش فيديو أقدر أنزّله، أو حجمه أكبر من {max_mb} ميجا")
        path = ydl.prepare_filename(info)
        if not os.path.exists(path):
            base = os.path.splitext(path)[0]
            for ext in (".mp4", ".webm", ".mkv", ".mov"):
                if os.path.exists(base + ext):
                    return base + ext
        return path
