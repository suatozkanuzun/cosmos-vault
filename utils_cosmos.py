import asyncio
import json
import math
import os
import struct
import subprocess
import time
import wave
from pathlib import Path

import edge_tts
import requests
import whisper
from google import genai
from google.genai import types
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload
from PIL import Image, ImageDraw, ImageFont, ImageOps

USER_AGENT = "CosmosVaultBot/2.0 (https://github.com/suatozkanuzun; space-documentary)"
GEMINI_MODEL = "gemini-3.5-flash-lite"


def generate_script_json(prompt: str) -> dict:
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"].strip())
    last_err = None
    for attempt in range(4):
        try:
            resp = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=prompt,
                config=types.GenerateContentConfig(response_mime_type="application/json", temperature=0.6),
            )
            return json.loads(resp.text)
        except Exception as exc:
            last_err = exc
            if any(c in str(exc) for c in ("503", "UNAVAILABLE", "429", "RESOURCE_EXHAUSTED")) and attempt < 3:
                time.sleep(5 * (attempt + 1))
                continue
            raise
    raise last_err


def fetch_broll_video(query: str, out_mp4: Path, is_shorts: bool) -> Path | None:
    api_key = os.environ.get("PIXABAY_API_KEY", "").strip()
    if not api_key or not query:
        return None
    try:
        r = requests.get(
            "https://pixabay.com/api/videos/",
            headers={"User-Agent": USER_AGENT},
            params={"key": api_key, "q": query, "safesearch": "true", "per_page": 5},
            timeout=15,
        )
        if r.status_code != 200:
            return None
        for hit in r.json().get("hits", []):
            vids = hit.get("videos", {})
            for tier in ("large", "medium", "small"):
                url = vids.get(tier, {}).get("url")
                if url:
                    dl = requests.get(url, headers={"User-Agent": USER_AGENT}, timeout=30)
                    if dl.status_code == 200 and len(dl.content) > 50000:
                        out_mp4.write_bytes(dl.content)
                        return out_mp4
    except Exception:
        return None
    return None


def fetch_wiki_space_images(wiki_title: str, out_dir: Path, count: int, size: tuple[int, int]) -> list[Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    headers = {"User-Agent": USER_AGENT}
    api_url = "https://en.wikipedia.org/w/api.php"
    r = requests.get(api_url, params={"action": "query", "titles": wiki_title, "prop": "images", "imlimit": 45, "format": "json"}, headers=headers, timeout=20).json()
    file_titles = []
    for page in r.get("query", {}).get("pages", {}).values():
        for im in page.get("images", []):
            t = im.get("title", "")
            low = t.lower()
            if low.endswith((".jpg", ".jpeg", ".png")) and not any(
                b in low for b in ("logo", "icon", "flag", "signature", "commons", "wiki", "edit")
            ):
                file_titles.append(t)

    downloaded: list[Path] = []
    for idx, ft in enumerate(file_titles[:20]):
        if len(downloaded) >= count:
            break
        ir = requests.get(api_url, params={"action": "query", "titles": ft, "prop": "imageinfo", "iiprop": "url|size", "format": "json"}, headers=headers, timeout=20)
        if ir.status_code != 200:
            continue
        for ip in ir.json().get("query", {}).get("pages", {}).values():
            ii = (ip.get("imageinfo") or [{}])[0]
            if ii.get("width", 0) < 700 or not ii.get("url"):
                continue
            try:
                resp = requests.get(ii["url"], headers=headers, timeout=25)
                resp.raise_for_status()
                raw = out_dir / f"raw_{idx}.img"
                raw.write_bytes(resp.content)
                out_jpg = out_dir / f"space_{len(downloaded):02d}.jpg"
                with Image.open(raw) as im:
                    im = ImageOps.fit(im.convert("RGB"), size, method=Image.Resampling.LANCZOS)
                    im.save(out_jpg, "JPEG", quality=92)
                raw.unlink(missing_ok=True)
                downloaded.append(out_jpg)
            except Exception:
                continue

    if not downloaded and wiki_title != "Hubble_Space_Telescope":
        return fetch_wiki_space_images("Hubble_Space_Telescope", out_dir, count, size)
    while len(downloaded) < count:
        downloaded.append(downloaded[len(downloaded) % len(downloaded)])
    return downloaded


async def _tts_async(text: str, out_mp3: Path) -> None:
    voices = ["en-US-AndrewNeural", "en-US-GuyNeural", "en-US-ChristopherNeural", "en-US-JennyNeural"]
    last_err = None
    for attempt in range(4):
        try:
            comm = edge_tts.Communicate(text, voices[attempt % len(voices)], rate="+3%")
            await comm.save(str(out_mp3))
            return
        except Exception as e:
            last_err = e
            await asyncio.sleep(2 * (attempt + 1))
    raise last_err


def get_duration(path: Path) -> float:
    out = subprocess.check_output(
        ["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "default=noprint_wrappers=1:nokey=1", str(path)]
    )
    return float(out.decode().strip())


def synthesize_audio(text: str, out_mp3: Path) -> float:
    asyncio.run(_tts_async(text, out_mp3))
    return get_duration(out_mp3)


def generate_cosmic_bgm(duration_sec: float, out_wav: Path) -> None:
    sr = 22050
    total = int((duration_sec + 1.0) * sr)
    chords = [
        (65.41, 130.81, 196.00, 246.94),
        (55.00, 110.00, 164.81, 220.00),
        (43.65, 87.31, 130.81, 174.61),
        (49.00, 98.00, 146.83, 196.00),
    ]
    raw_wav = out_wav.with_suffix(".raw.wav")
    with wave.open(str(raw_wav), "w") as wf:
        wf.setnchannels(1)
        wf.setsampwidth(2)
        wf.setframerate(sr)
        buf = bytearray()
        for n in range(total):
            t = n / sr
            f = chords[int(t // 8.0) % len(chords)]
            shimmer = 0.7 + 0.3 * math.sin(2.0 * math.pi * 0.5 * t)
            val = (
                0.48 * math.sin(2.0 * math.pi * f[0] * t)
                + 0.25 * math.sin(2.0 * math.pi * f[1] * t)
                + 0.17 * math.sin(2.0 * math.pi * f[2] * t) * shimmer
                + 0.10 * math.sin(2.0 * math.pi * f[3] * t)
            )
            env = min(1.0, t / 1.5, max(0.0, (duration_sec - t) / 1.5))
            buf.extend(struct.pack("<h", max(-32767, min(32767, int(val * env * 12000)))))
        wf.writeframes(bytes(buf))

    subprocess.run(
        ["ffmpeg", "-y", "-i", str(raw_wav), "-af", "lowpass=f=360,aecho=0.8:0.9:75:0.4,aresample=44100", "-ac", "2", str(out_wav)],
        check=True,
    )
    raw_wav.unlink(missing_ok=True)


def create_cosmic_badge(label: str, size: tuple[int, int], out_png: Path, is_shorts: bool) -> None:
    w, h = size
    ov = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(ov)
    txt = (label or "COSMOS VAULT").strip().upper()[:40]
    font_size = 34 if is_shorts else 28
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", font_size)
    except Exception:
        font = ImageFont.load_default()
    bb = draw.textbbox((0, 0), txt, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    px, py = 24, 14
    x0 = (w - (tw + px * 2)) // 2 if is_shorts else 54
    y0 = 160 if is_shorts else h - 170
    draw.rounded_rectangle([x0, y0, x0 + tw + px * 2, y0 + th + py * 2], radius=10, fill=(8, 16, 36, 215), outline=(0, 210, 255, 240), width=3)
    draw.rectangle([x0, y0 + 6, x0 + 8, y0 + th + py * 2 - 6], fill=(255, 210, 75, 255))
    draw.text((x0 + px + 4, y0 + py - 2), txt, font=font, fill=(255, 255, 255, 255))
    ov.save(out_png, "PNG")


def build_scene_clip(visual: Path, audio: Path, overlay: Path, dur: float, size: tuple[int, int], idx: int, out_mp4: Path, is_broll: bool) -> None:
    w, h = size
    fps = 30
    frames = max(1, int(round(dur * fps)))
    if is_broll:
        fc = (
            f"[0:v]scale={w}:{h}:force_original_aspect_ratio=increase,crop={w}:{h},fps={fps},vignette=PI/4,format=rgba[bg];"
            f"[2:v]format=rgba[ov];[bg][ov]overlay=0:0:enable='between(t,0.2,3.8)',format=yuv420p[v]"
        )
        inp = ["-stream_loop", "-1", "-i", str(visual), "-i", str(audio), "-loop", "1", "-i", str(overlay)]
    else:
        m = idx % 4
        if m == 0:
            zp = f"zoompan=z='min(zoom+0.0007,1.14)':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif m == 1:
            zp = f"zoompan=z='if(lte(zoom,1.0),1.14,max(1.001,zoom-0.0007))':x='iw/2-(iw/zoom/2)':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        elif m == 2:
            zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        else:
            zp = f"zoompan=z='1.12':x='(iw-iw/zoom)*(1-on/{frames})':y='ih/2-(ih/zoom/2)':d={frames}:s={w}x{h}:fps={fps}"
        fc = (
            f"[0:v]scale={w*2}:{h*2},{zp},vignette=PI/4,format=rgba[bg];"
            f"[2:v]format=rgba[ov];[bg][ov]overlay=0:0:enable='between(t,0.2,3.8)',format=yuv420p[v]"
        )
        inp = ["-loop", "1", "-i", str(visual), "-i", str(audio), "-loop", "1", "-i", str(overlay)]

    subprocess.run(
        ["ffmpeg", "-y", *inp, "-filter_complex", fc, "-map", "[v]", "-map", "1:a", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", "-t", f"{dur:.3f}", str(out_mp4)],
        check=True,
    )


def _ass_time(sec: float) -> str:
    hrs = int(sec // 3600)
    mins = int((sec % 3600) // 60)
    secs = int(sec % 60)
    cs = int((sec - int(sec)) * 100)
    return f"{hrs}:{mins:02d}:{secs:02d}.{cs:02d}"


def concat_mix_and_subtitle(clips: list[Path], work_dir: Path, out_mp4: Path, is_shorts: bool) -> None:
    ct = work_dir / "concat.txt"
    ct.write_text("\n".join(f"file '{c.resolve()}'" for c in clips), encoding="utf-8")
    merged = work_dir / "merged.mp4"
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", str(ct), "-c", "copy", str(merged)], check=True)

    bgm = work_dir / "bgm.wav"
    generate_cosmic_bgm(get_duration(merged), bgm)

    wav = work_dir / "voice.wav"
    subprocess.run(["ffmpeg", "-y", "-i", str(merged), "-vn", "-acodec", "pcm_s16le", "-ar", "16000", "-ac", "1", str(wav)], check=True)

    res = whisper.load_model("base.en").transcribe(str(wav), word_timestamps=True)
    pw, ph = (1080, 1920) if is_shorts else (1920, 1080)
    fs, mv = (76, 320) if is_shorts else (52, 65)
    ass = work_dir / "subs.ass"
    lines = [
        f"[Script Info]\nScriptType: v4.00+\nPlayResX: {pw}\nPlayResY: {ph}\n\n"
        "[V4+ Styles]\nFormat: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding\n"
        f"Style: Default,DejaVu Sans,{fs},&H00FFFFFF,&H0000D4FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,4,2,2,60,60,{mv},1\n\n"
        "[Events]\nFormat: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text\n"
    ]
    for seg in res.get("segments", []):
        words = seg.get("words", [])
        if is_shorts and words:
            chunk = []
            for w in words:
                chunk.append(w)
                if len(chunk) == 3:
                    lines.append(f"Dialogue: 0,{_ass_time(chunk[0]['start'])},{_ass_time(chunk[-1]['end'])},Default,,0,0,0,,{' '.join(x['word'].strip() for x in chunk).upper()}\n")
                    chunk = []
            if chunk:
                lines.append(f"Dialogue: 0,{_ass_time(chunk[0]['start'])},{_ass_time(chunk[-1]['end'])},Default,,0,0,0,,{' '.join(x['word'].strip() for x in chunk).upper()}\n")
        else:
            t = seg["text"].strip().replace("\n", " ")
            if t:
                lines.append(f"Dialogue: 0,{_ass_time(seg['start'])},{_ass_time(seg['end'])},Default,,0,0,0,,{t}\n")
    ass.write_text("".join(lines), encoding="utf-8")

    subprocess.run(
        [
            "ffmpeg", "-y", "-i", str(merged), "-i", str(bgm),
            "-filter_complex", f"[0:v]ass='{ass.as_posix()}'[v];[1:a]volume=0.14[b];[0:a][b]amix=inputs=2:duration=first:dropout_transition=2[a]",
            "-map", "[v]", "-map", "[a]", "-c:v", "libx264", "-preset", "medium", "-crf", "20", "-c:a", "aac", "-b:a", "192k", str(out_mp4),
        ],
        check=True,
    )


def upload_to_youtube(video_path: Path, title: str, description: str, tags: list[str]) -> str:
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"].strip(),
        token_uri="https://oauth2.googleapis.com/token",
        client_id=os.environ["YOUTUBE_CLIENT_ID"].strip(),
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"].strip(),
    )
    yt = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {"title": title[:95], "description": description[:5000], "tags": tags[:15], "categoryId": "28", "defaultLanguage": "en", "defaultAudioLanguage": "en"},
        "status": {"privacyStatus": "public", "selfDeclaredMadeForKids": False, "containsSyntheticMedia": False},
    }
    req = yt.videos().insert(part="snippet,status", body=body, media_body=MediaFileUpload(str(video_path), chunksize=-1, resumable=True, mimetype="video/mp4"))
    resp = None
    while resp is None:
        _, resp = req.next_chunk()
    return resp["id"]
