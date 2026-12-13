import os
import json
import random
import subprocess
import asyncio
import requests
import edge_tts
import whisper
from PIL import Image, ImageDraw, ImageFont
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

TOPICS = [
    ("Inside the Physics of Black Holes", "BLACK HOLES", "Black_hole"),
    ("How James Webb Telescope Is Rewriting Cosmic History", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Europa: The Frozen Moon That Could Harbor Alien Life", "EUROPA MOON", "Europa_(moon)"),
    ("Neutron Stars: The Deadliest Objects in the Universe", "NEUTRON STARS", "Neutron_star"),
    ("Voyager 1: Humanity's Farthest Journey Into Deep Space", "VOYAGER 1", "Voyager_1"),
    ("Saturn and Titan: Secrets of the Ringed Giant", "SATURN & TITAN", "Saturn"),
    ("The Cosmic Collision: Milky Way Meets Andromeda", "ANDROMEDA", "Andromeda_Galaxy"),
]

HEADERS = {
    "User-Agent": "CosmosVaultLongBot/1.0 (https://github.com/cosmos-vault)"
}

def generate_long_script(topic_title, subject_label):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
You are the lead documentary writer for the English YouTube channel 'Cosmos Vault'.
Topic: {topic_title} ({subject_label})

Write an engaging, deeply informative 3-4 minute YouTube documentary script with exactly 10 chapters (each chapter 3-4 natural spoken sentences):
- Chapter 1 (Hook): Dramatic opening question drawing the viewer into the mystery of {subject_label}.
- Chapter 2: Discovery and first observations.
- Chapter 3: The sheer physical scale, mass, or distance compared to Earth.
- Chapter 4: Extreme conditions and mind-bending physics.
- Chapter 5: What modern telescopes or spacecraft revealed.
- Chapter 6: A lesser-known scientific paradox or anomaly.
- Chapter 7: How it impacts our understanding of the universe.
- Chapter 8: What scientists expect to discover next.
- Chapter 9: Philosophical and cosmic perspective on humanity's place.
- Chapter 10 (Outro): End smoothly and memorably WITHOUT begging to subscribe or like. Example: "The universe still holds secrets we can barely imagine. Until our next journey into the unknown, stay curious."

Rules:
- Natural, calm, authoritative documentary English for voiceover.
- Never use "#", "*", "/", or abbreviations in the spoken text.
- Return ONLY valid JSON:

{{
  "title": "Compelling documentary title (max 70 chars, do NOT add #Shorts)",
  "description": "Engaging 2-3 sentence summary plus 4 clean hashtags: #space #astronomy #astrophysics #cosmosvault",
  "tags": ["cosmos vault", "space documentary", "astronomy", "astrophysics", "universe"],
  "scenes": [
    "Chapter 1 text",
    "Chapter 2 text",
    "Chapter 3 text",
    "Chapter 4 text",
    "Chapter 5 text",
    "Chapter 6 text",
    "Chapter 7 text",
    "Chapter 8 text",
    "Chapter 9 text",
    "Chapter 10 text"
  ]
}}
"""
    response = client.models.generate_content(
        model="gemini-3.5-flash-lite",
        contents=prompt,
    )
    raw = response.text.strip()
    if raw.startswith("```"):
        raw = raw.split("\n", 1)[1]
    if raw.endswith("```"):
        raw = raw.rsplit("```", 1)[0]
    raw = raw.strip()
    if raw.startswith("json"):
        raw = raw[4:].strip()
    return json.loads(raw)

async def make_voice(text, out_path):
    communicate = edge_tts.Communicate(text, "en-US-AndrewNeural", rate="+1%")
    await communicate.save(out_path)

def fetch_wiki_space_photos(wiki_title, limit=10):
    api_url = "".join(["https", "://", "en.wikipedia.org", "/w/api.php"])
    params = {
        "action": "query",
        "titles": wiki_title,
        "prop": "images",
        "imlimit": "45",
        "format": "json",
    }
    photos = []
    try:
        r = requests.get(api_url, params=params, headers=HEADERS, timeout=20).json()
        pages = r.get("query", {}).get("pages", {})
        file_titles = []
        for _, page in pages.items():
            for im in page.get("images", []):
                t = im.get("title", "")
                low = t.lower()
                if low.endswith((".jpg", ".jpeg", ".png")) and not any(
                    bad in low for bad in ["logo", "icon", "flag", "diagram", "chart", "signature", "commons", "wiki", "portrait"]
                ):
                    file_titles.append(t)

        for ft in file_titles[:22]:
            if len(photos) >= limit:
                break
            info_params = {
                "action": "query",
                "titles": ft,
                "prop": "imageinfo",
                "iiprop": "url|size",
                "iiurlwidth": "1920",
                "format": "json",
            }
            ir = requests.get(api_url, params=info_params, headers=HEADERS, timeout=20).json()
            for _, ipage in ir.get("query", {}).get("pages", {}).items():
                iinfo = ipage.get("imageinfo", [])
                if not iinfo:
                    continue
                w = iinfo[0].get("width", 0)
                h = iinfo[0].get("height", 0)
                url = iinfo[0].get("thumburl") or iinfo[0].get("url")
                if w >= 700 and h >= 400 and url:
                    img_resp = requests.get(url, headers=HEADERS, timeout=25)
                    if img_resp.status_code == 200 and len(img_resp.content) > 25000:
                        photos.append(img_resp.content)
                        print(f"Space HD photo downloaded ({wiki_title}): {ft}")
    except Exception as e:
        print(f"Wikipedia error ({wiki_title}):", e)
    return photos

def compose_horizontal_frame(raw_bytes, out_path, label_text):
    temp_path = out_path + ".raw"
    with open(temp_path, "wb") as f:
        f.write(raw_bytes)
    src = Image.open(temp_path).convert("RGB")

    ratio = max(2040 / src.width, 1148 / src.height)
    nw, nh = int(src.width * ratio), int(src.height * ratio)
    img = src.resize((nw, nh), Image.Resampling.LANCZOS)
    left = (nw - 2040) // 2
    top = (nh - 1148) // 2
    img = img.crop((left, top, left + 2040, top + 1148))

    draw = ImageDraw.Draw(img)
    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 36)
        bbox = draw.textbbox((0, 0), label_text, font=font)
        tw = bbox[2] - bbox[0]
        draw.rounded_rectangle([90, 80, 140 + tw, 150], radius=14, fill=(10, 25, 45), outline=(0, 210, 255), width=3)
        draw.text((115, 95), label_text, font=font, fill=(255, 220, 100))
    except Exception as e:
        print("Label warning:", e)

    img.save(out_path, quality=95)
    os.remove(temp_path)

def get_audio_duration(audio_path):
    cmd = [
        "ffprobe", "-v", "error", "-show_entries", "format=duration",
        "-of", "default=noprint_wrappers=1:nokey=1", audio_path
    ]
    return float(subprocess.check_output(cmd).decode().strip())

def format_ass_time(seconds):
    h = int(seconds // 3600)
    m = int((seconds % 3600) // 60)
    s = int(seconds % 60)
    cs = int((seconds - int(seconds)) * 100)
    return f"{h}:{m:02d}:{s:02d}.{cs:02d}"

def create_ass_subtitles(audio_path, ass_path):
    model = whisper.load_model("base")
    result = model.transcribe(audio_path, language="en", word_timestamps=True)
    header = """[Script Info]
ScriptType: v4.00+
PlayResX: 1920
PlayResY: 1080

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,54,&H00FFFFFF,&H0000D4FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,5,2,2,120,120,75,1

[Events]
Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text
"""
    lines = [header]
    for seg in result["segments"]:
        words = seg.get("words", [])
        if words:
            chunk = []
            for w in words:
                chunk.append(w)
                if len(chunk) == 5:
                    start = format_ass_time(chunk[0]["start"])
                    end = format_ass_time(chunk[-1]["end"])
                    txt = " ".join(x["word"].strip() for x in chunk)
                    lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}\n")
                    chunk = []
            if chunk:
                start = format_ass_time(chunk[0]["start"])
                end = format_ass_time(chunk[-1]["end"])
                txt = " ".join(x["word"].strip() for x in chunk)
                lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}\n")
        else:
            start = format_ass_time(seg["start"])
            end = format_ass_time(seg["end"])
            txt = seg["text"].strip().replace("\n", " ")
            if txt:
                lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}\n")

    with open(ass_path, "w", encoding="utf-8") as f:
        f.writelines(lines)

def build_synced_video(scene_images, scene_durations, full_audio, ass_path, out_path):
    clips = []
    for i, (img, dur) in enumerate(zip(scene_images, scene_durations)):
        clip = f"clip_{i}.mp4"
        direction = 1 if i % 2 == 0 else -1
        cmd = [
            "ffmpeg", "-y", "-loop", "1", "-framerate", "30", "-t", f"{dur:.3f}", "-i", img,
            "-vf", f"crop=1920:1080:'(iw-1920)/2 + {direction}*45*(t/{dur:.3f})':'(ih-1080)/2 - 30*(t/{dur:.3f})',setsar=1",
            "-c:v", "libx264", "-pix_fmt", "yuv420p", "-r", "30", clip
        ]
        subprocess.run(cmd, check=True)
        clips.append(clip)

    with open("concat.txt", "w") as f:
        for c in clips:
            f.write(f"file '{c}'\n")

    subprocess.run([
        "ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "concat.txt",
        "-i", full_audio,
        "-vf", f"ass={ass_path},drawtext=text='COSMOS VAULT':fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:fontsize=36:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=12:x=w-text_w-50:y=45",
        "-c:v", "libx264", "-c:a", "aac", "-shortest", "-pix_fmt", "yuv420p",
        out_path
    ], check=True)

def upload_to_youtube(video_path, title, description, tags):
    creds = Credentials(
        token=None,
        refresh_token=os.environ["YOUTUBE_REFRESH_TOKEN"],
        token_uri="".join(["https", "://", "oauth2", ".googleapis", ".com/token"]),
        client_id=os.environ["YOUTUBE_CLIENT_ID"],
        client_secret=os.environ["YOUTUBE_CLIENT_SECRET"],
    )
    youtube = build("youtube", "v3", credentials=creds)
    body = {
        "snippet": {
            "title": title[:95],
            "description": description,
            "tags": tags,
            "categoryId": "28",
        },
        "status": {
            "privacyStatus": "public",
            "selfDeclaredMadeForKids": False,
        },
    }
    media = MediaFileUpload(video_path, chunksize=-1, resumable=True, mimetype="video/mp4")
    request = youtube.videos().insert(part="snippet,status", body=body, media_body=media)
    response = None
    while response is None:
        status, response = request.next_chunk()
    print("Long video uploaded to YouTube! Video ID:", response["id"])

def main():
    topic_title, subject_label, wiki_title = random.choice(TOPICS)
    print("Selected Long Topic:", topic_title)

    data = generate_long_script(topic_title, subject_label)
    scenes = data["scenes"]
    print("Title:", data["title"])

    photos = fetch_wiki_space_photos(wiki_title, limit=10)
    if not photos:
        photos = fetch_wiki_space_photos("Hubble_Space_Telescope", limit=10)

    scene_images = []
    scene_durations = []
    audio_files = []

    for i, text in enumerate(scenes):
        audio_f = f"voice_{i}.mp3"
        asyncio.run(make_voice(text, audio_f))
        dur = get_audio_duration(audio_f)
        audio_files.append(audio_f)
        scene_durations.append(dur)

        raw_img = photos[i % len(photos)]
        img_f = f"long_scene_{i}.jpg"
        compose_horizontal_frame(raw_img, img_f, subject_label)
        scene_images.append(img_f)

    with open("audio_concat.txt", "w") as f:
        for af in audio_files:
            f.write(f"file '{af}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "audio_concat.txt", "-c", "copy", "full_voice.mp3"], check=True)

    create_ass_subtitles("full_voice.mp3", "subs.ass")
    build_synced_video(scene_images, scene_durations, "full_voice.mp3", "subs.ass", "final_long.mp4")
    upload_to_youtube("final_long.mp4", data["title"], data["description"], data["tags"])

if __name__ == "__main__":
    main()
