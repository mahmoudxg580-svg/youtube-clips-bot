"""تحديد أفضل المقاطع: كشف الصمت في الصوت ثم اختيار نوافذ فيها كلام."""
import subprocess
import re
from dataclasses import dataclass

SILENCE_START = "silence_start:"
SILENCE_END = "silence_end:"


@dataclass
class Segment:
    start: float
    end: float

    @property
    def duration(self) -> float:
        return self.end - self.start


def _run(cmd: list[str]) -> str:
    p = subprocess.run(cmd, capture_output=True, text=True)
    return p.stderr or ""


def detect_silence(path: str, noise_db: int = -30, min_len: float = 0.6) -> list[tuple[float, float]]:
    """يرجّع فترات الصمت بالثواني."""
    err = _run([
        "ffmpeg", "-hide_banner", "-i", path,
        "-af", f"silencedetect=noise={noise_db}dB:d={min_len}",
        "-f", "null", "-",
    ])
    silences = []
    start = None
    for line in err.splitlines():
        # ffmpeg يكتب: silence_end: 9.500000 | silence_duration: 1.500000
        # لازم نقرأ الرقم اللي بعد silence_end نفسه، مش آخر رقم في السطر (ده المدة)
        if SILENCE_START in line:
            m = re.search(r"silence_start:\s*(-?[0-9.]+)", line)
            if m:
                start = float(m.group(1))
        elif SILENCE_END in line and start is not None:
            m = re.search(r"silence_end:\s*(-?[0-9.]+)", line)
            if m:
                silences.append((start, float(m.group(1))))
                start = None
    return silences


def pick_segments(path: str, total: float, min_d: float, max_d: float, count: int) -> list[Segment]:
    """يختار count مقاطع: يبدأ من نهاية كل فترة صمت (نقطة بداية كلام) ويقفز فوق الصمت."""
    silences = detect_silence(path)
    starts = []
    for s, e in silences:
        if 0 < e < total:
            starts.append(e)
    if not starts:
        starts = [0.0]

    # إضافة نقاط بديلة منتظمة لضمان تنوّع
    step = max(total / max(count, 1), 1.0)
    starts += [i * step for i in range(count + 1)]

    segments = []
    used = []
    for st in sorted(starts):
        if any(abs(st - u) < max_d * 0.5 for u in used):
            continue
        # لو البداية جوّه فترة صمت، ابدأ من نهايتها بدل ما تبدأ في سكوت
        for s, e in silences:
            if s <= st < e:
                st = e
                break
        end = min(st + max_d, total)
        if end - st < min_d:
            continue
        used.append(st)
        segments.append(Segment(st, end))
        if len(segments) >= count:
            break
    return segments
