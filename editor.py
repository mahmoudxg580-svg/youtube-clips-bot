"""تعديل الفيديو: قصّ المقطع، تحويل لـ 9:16، وشريط تعليقات اختياري."""
import os
import subprocess


def _run(cmd: list[str]) -> None:
    p = subprocess.run(cmd, capture_output=True, text=True)
    if p.returncode != 0:
        raise RuntimeError(p.stderr[-1500:])


def make_clip(src: str, seg_start: float, seg_end: float, out: str,
              width: int = 1080, height: int = 1920, srt: str | None = None) -> str:
    """يقص المقطع ويرفعه عموديًا 9:16 (بملء الإطار + خلفية غامقة)."""
    dur = seg_end - seg_start
    vf = (
        f"scale={width}:{height}:force_original_aspect_ratio=increase,"
        f"crop={width}:{height},"
        "boxblur=20:2,eq=brightness=-0.15:saturation=0.9"
    )
    if srt and os.path.exists(srt):
        vf += f",subtitles='{srt}':force_style='FontSize=22,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000'"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-ss", f"{seg_start:.2f}", "-i", src,
        "-ss", f"{seg_end:.2f}", "-i", src,
        "-t", f"{dur:.2f}",
        "-filter_complex", f"[0:v]{vf}[v];[1:a]aresample=48000[a]",
        "-map", "[v]", "-map", "[a]",
        "-c:v", "libx264", "-preset", "veryfast", "-crf", "21",
        "-profile:v", "high", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "128k", "-ar", "48000",
        "-movflags", "+faststart",
        out,
    ]
    _run(cmd)
    return out
