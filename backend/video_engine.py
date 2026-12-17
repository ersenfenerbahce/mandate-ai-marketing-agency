from __future__ import annotations

import asyncio
import math
import subprocess
import tempfile
import textwrap
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFont

from backend.config import MEDIA_DIR

WIDTH = 720
HEIGHT = 1280
FPS = 24

FONT_PATHS_BOLD = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Bold.ttf",
]
FONT_PATHS_SERIF = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSerif-Bold.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSerif-Bold.ttf",
]
FONT_PATHS_REGULAR = [
    "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
    "/usr/share/fonts/truetype/liberation/LiberationSans-Regular.ttf",
]

PLATFORM_THEMES = {
    "tiktok": {
        "bg_top": (15, 23, 26),
        "bg_bottom": (28, 44, 42),
        "accent": (46, 213, 152),
        "accent_soft": (22, 68, 56),
        "text_main": (248, 247, 243),
        "text_muted": (190, 204, 198),
        "badge_text": "TIKTOK • DEAL SPOTLIGHT",
        "voice": "en-US-AndrewNeural",
    },
    "youtube": {
        "bg_top": (20, 24, 38),
        "bg_bottom": (38, 48, 72),
        "accent": (245, 179, 66),
        "accent_soft": (58, 52, 42),
        "text_main": (250, 248, 244),
        "text_muted": (196, 206, 224),
        "badge_text": "YOUTUBE SHORTS • OFFICIAL BRIEF",
        "voice": "en-US-AriaNeural",
    },
}


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for path in candidates:
        if Path(path).exists():
            return ImageFont.truetype(path, size=size)
    return ImageFont.load_default()


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _create_gradient_bg(top: tuple[int, int, int], bottom: tuple[int, int, int]) -> Image.Image:
    img = Image.new("RGB", (WIDTH, HEIGHT))
    draw = ImageDraw.Draw(img)
    for y in range(HEIGHT):
        t = y / max(1, HEIGHT - 1)
        draw.line([(0, y), (WIDTH, y)], fill=_lerp_color(top, bottom, t))
    return img


def _render_scene_image(
    scene: dict[str, Any],
    scene_idx: int,
    total_scenes: int,
    partner_name: str,
    deal_title: str,
    platform: str,
) -> Image.Image:
    theme = PLATFORM_THEMES.get(platform, PLATFORM_THEMES["tiktok"])
    img = _create_gradient_bg(theme["bg_top"], theme["bg_bottom"])
    draw = ImageDraw.Draw(img)

    font_tag = _load_font(FONT_PATHS_BOLD, 22)
    font_kicker = _load_font(FONT_PATHS_BOLD, 26)
    font_headline = _load_font(FONT_PATHS_SERIF, 62)
    font_sub = _load_font(FONT_PATHS_REGULAR, 34)
    font_caption = _load_font(FONT_PATHS_BOLD, 32)
    font_footer = _load_font(FONT_PATHS_REGULAR, 22)

    accent = theme["accent"]
    accent_soft = theme["accent_soft"]
    text_main = theme["text_main"]
    text_muted = theme["text_muted"]

    # Subtle geometric editorial framing lines
    draw.rectangle([42, 54, WIDTH - 42, 60], fill=accent_soft)
    progress_w = int((WIDTH - 84) * ((scene_idx + 1) / max(1, total_scenes)))
    draw.rectangle([42, 54, 42 + progress_w, 60], fill=accent)

    # Top badge & scene counter
    draw.rounded_rectangle([42, 92, 470, 142], radius=24, fill=accent_soft, outline=accent, width=2)
    draw.text((64, 105), theme["badge_text"], font=font_tag, fill=accent)
    draw.text((WIDTH - 135, 105), f"0{scene_idx + 1} / 0{total_scenes}", font=font_tag, fill=text_muted)

    # Partner eyebrow
    partner_line = f"{partner_name.upper()}  ×  MANDATE AGENCY"
    draw.text((48, 198), partner_line[:44], font=font_kicker, fill=accent)
    draw.line([(48, 240), (220, 240)], fill=accent, width=4)

    # Central editorial visual card
    card_top = 285
    card_bottom = 865
    draw.rounded_rectangle(
        [42, card_top, WIDTH - 42, card_bottom],
        radius=28,
        fill=(255, 255, 255) if scene_idx == total_scenes - 1 else (18, 24, 28),
        outline=accent,
        width=3,
    )
    is_final = scene_idx == total_scenes - 1
    card_title_color = (18, 20, 22) if is_final else text_main
    card_body_color = (58, 62, 68) if is_final else text_muted

    # Scene label inside card
    label_text = str(scene.get("label", f"SCENE {scene_idx + 1}")).upper()
    draw.text((78, card_top + 42), label_text, font=font_tag, fill=accent if not is_final else (19, 111, 72))

    # Main kinetic headline
    headline = str(scene.get("on_screen_text") or deal_title)
    wrapped_headline = textwrap.wrap(headline, width=16)[:5]
    y_cursor = card_top + 104
    for line in wrapped_headline:
        draw.text((78, y_cursor), line, font=font_headline, fill=card_title_color)
        y_cursor += 76

    # Supporting line inside card
    visual_cue = str(scene.get("visual_subtext") or "")
    if visual_cue:
        wrapped_sub = textwrap.wrap(visual_cue, width=28)[:4]
        y_cursor = max(y_cursor + 24, card_bottom - 205)
        for line in wrapped_sub:
            draw.text((78, y_cursor), line, font=font_sub, fill=card_body_color)
            y_cursor += 46

    # Burned-in Shorts/TikTok caption box near bottom
    narration = str(scene.get("narration") or headline)
    caption_lines = textwrap.wrap(narration, width=30)[:3]
    cap_top = 925
    cap_height = max(130, 44 + len(caption_lines) * 44)
    draw.rounded_rectangle(
        [42, cap_top, WIDTH - 42, cap_top + cap_height],
        radius=22,
        fill=(12, 14, 16),
        outline=(70, 76, 82),
        width=2,
    )
    cy = cap_top + 24
    for line in caption_lines:
        bbox = draw.textbbox((0, 0), line, font=font_caption)
        tw = bbox[2] - bbox[0]
        draw.text(((WIDTH - tw) // 2, cy), line, font=font_caption, fill=(255, 255, 255))
        cy += 44

    # Footer bar
    footer_text = f"DEAL: {deal_title[:38]}  •  $0 PRODUCED"
    draw.text((48, HEIGHT - 82), footer_text, font=font_footer, fill=text_muted)

    return img


async def _synthesize_edge_tts(text: str, voice: str, out_mp3: Path) -> bool:
    """Attempt free neural voiceover via edge-tts. Returns False gracefully if offline."""
    try:
        import edge_tts

        communicate = edge_tts.Communicate(text=text, voice=voice, rate="+4%")
        await asyncio.wait_for(communicate.save(str(out_mp3)), timeout=12.0)
        return out_mp3.exists() and out_mp3.stat().st_size > 1000
    except Exception:
        return False


def _probe_duration(media_file: Path) -> float:
    try:
        out = subprocess.check_output(
            [
                "ffprobe",
                "-v",
                "error",
                "-show_entries",
                "format=duration",
                "-of",
                "default=noprint_wrappers=1:nokey=1",
                str(media_file),
            ],
            stderr=subprocess.DEVNULL,
            text=True,
        ).strip()
        return max(1.5, float(out))
    except Exception:
        return 3.5


def _create_fallback_audio(duration_sec: float, out_wav: Path) -> None:
    """Create a subtle, pleasant executive synth bed using FFmpeg when offline."""
    fade_out_start = max(0.2, duration_sec - 0.6)
    subprocess.run(
        [
            "ffmpeg",
            "-y",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=220:duration={duration_sec:.2f}",
            "-f",
            "lavfi",
            "-i",
            f"sine=frequency=330:duration={duration_sec:.2f}",
            "-filter_complex",
            (
                "[0:a]volume=0.05[a0];"
                "[1:a]volume=0.03[a1];"
                f"[a0][a1]amix=inputs=2:duration=shortest,afade=t=in:st=0:d=0.4,afade=t=out:st={fade_out_start:.2f}:d=0.5[aout]"
            ),
            "-map",
            "[aout]",
            "-ar",
            "44100",
            str(out_wav),
        ],
        check=True,
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
    )


async def render_promo_video(
    deliverable_id: str,
    version: int,
    platform: str,
    deal_title: str,
    partner_name: str,
    scenes: list[dict[str, Any]],
) -> dict[str, Any]:
    """Render a real vertical 9:16 MP4 promo video at $0 cost using Pillow + FFmpeg + edge-tts."""
    MEDIA_DIR.mkdir(parents=True, exist_ok=True)
    output_mp4 = MEDIA_DIR / f"{deliverable_id}_v{version}.mp4"
    theme = PLATFORM_THEMES.get(platform, PLATFORM_THEMES["tiktok"])

    safe_scenes = scenes[:5] if scenes else [
        {
            "label": "ANNOUNCEMENT",
            "on_screen_text": deal_title,
            "visual_subtext": f"Official partnership with {partner_name}",
            "narration": f"Big news: we just signed a new deal with {partner_name}.",
            "duration_sec": 4.0,
        }
    ]

    with tempfile.TemporaryDirectory(prefix="mandate_vid_") as tmp:
        tmp_dir = Path(tmp)
        full_narration = " ".join(str(s.get("narration", "")).strip() for s in safe_scenes).strip()
        audio_mp3 = tmp_dir / "voiceover.mp3"
        used_tts = await _synthesize_edge_tts(full_narration, theme["voice"], audio_mp3)

        if used_tts:
            total_audio_dur = _probe_duration(audio_mp3)
            audio_source = f"edge-tts ({theme['voice']})"
            audio_input = audio_mp3
            # Distribute scene durations proportionally to narration word length
            word_counts = [max(4, len(str(s.get("narration", "")).split())) for s in safe_scenes]
            total_words = sum(word_counts)
            scene_durations = [max(2.2, total_audio_dur * (wc / total_words)) for wc in word_counts]
            # Pad slight extra beat at the end
            scene_durations[-1] += 0.5
        else:
            scene_durations = [max(2.6, float(s.get("duration_sec", 3.5))) for s in safe_scenes]
            total_dur = sum(scene_durations)
            audio_wav = tmp_dir / "ambient.wav"
            _create_fallback_audio(total_dur, audio_wav)
            audio_source = "ambient-synth (offline $0 fallback)"
            audio_input = audio_wav

        clip_paths: list[Path] = []
        for idx, (scene, dur) in enumerate(zip(safe_scenes, scene_durations)):
            img = _render_scene_image(
                scene=scene,
                scene_idx=idx,
                total_scenes=len(safe_scenes),
                partner_name=partner_name,
                deal_title=deal_title,
                platform=platform,
            )
            img_path = tmp_dir / f"scene_{idx}.png"
            img.save(img_path, format="PNG")

            clip_path = tmp_dir / f"clip_{idx}.mp4"
            frames = max(24, int(math.ceil(dur * FPS)))
            # Smooth gentle zoom-in motion on every scene via FFmpeg zoompan
            vf = (
                f"zoompan=z='min(zoom+0.0008,1.06)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':"
                f"d={frames}:s={WIDTH}x{HEIGHT}:fps={FPS},format=yuv420p"
            )
            subprocess.run(
                [
                    "ffmpeg",
                    "-y",
                    "-loop",
                    "1",
                    "-i",
                    str(img_path),
                    "-vf",
                    vf,
                    "-t",
                    f"{dur:.2f}",
                    "-c:v",
                    "libx264",
                    "-preset",
                    "veryfast",
                    "-crf",
                    "26",
                    "-pix_fmt",
                    "yuv420p",
                    str(clip_path),
                ],
                check=True,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            clip_paths.append(clip_path)

        concat_file = tmp_dir / "concat.txt"
        concat_file.write_text(
            "\n".join(f"file '{p.as_posix()}'" for p in clip_paths),
            encoding="utf-8",
        )
        merged_video = tmp_dir / "merged.mp4"
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-f",
                "concat",
                "-safe",
                "0",
                "-i",
                str(concat_file),
                "-c",
                "copy",
                str(merged_video),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

        # Mux audio + video into web-playable faststart MP4
        subprocess.run(
            [
                "ffmpeg",
                "-y",
                "-i",
                str(merged_video),
                "-i",
                str(audio_input),
                "-c:v",
                "copy",
                "-c:a",
                "aac",
                "-b:a",
                "128k",
                "-shortest",
                "-movflags",
                "+faststart",
                str(output_mp4),
            ],
            check=True,
            stdout=subprocess.DEVNULL,
            stderr=subprocess.DEVNULL,
        )

    final_duration = round(_probe_duration(output_mp4), 1)
    size_kb = round(output_mp4.stat().st_size / 1024, 1)
    return {
        "media_path": str(output_mp4),
        "media_url": f"/media/videos/{output_mp4.name}",
        "duration_sec": final_duration,
        "resolution": f"{WIDTH}x{HEIGHT} (9:16)",
        "size_kb": size_kb,
        "audio_source": audio_source,
        "render_cost_usd": 0.0,
    }
