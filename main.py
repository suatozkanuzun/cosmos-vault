import os
import json
import random
import subprocess
import asyncio
import requests
import edge_tts
import whisper
from PIL import Image, ImageDraw, ImageFilter, ImageEnhance, ImageFont
from google import genai
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.http import MediaFileUpload

TOPICS = [
    ("What Happens If You Fall Into a Black Hole?", "BLACK HOLE", "Black_hole"),
    ("Why James Webb Telescope Scared Astronomers", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Could Alien Life Exist Beneath Europa's Ice?", "EUROPA MOON", "Europa_(moon)"),
    ("The Terrifying Sound and Power of Neutron Stars", "NEUTRON STAR", "Neutron_star"),
    ("Where Is Voyager 1 Right Now in Interstellar Space?", "VOYAGER 1", "Voyager_1"),
    ("Why Saturn Is Slowly Losing Its Iconic Rings", "SATURN", "Saturn"),
    ("What Happens When Andromeda Collides With Us?", "ANDROMEDA", "Andromeda_Galaxy"),
    ("Inside the Pillars of Creation", "PILLARS OF CREATION", "Pillars_of_Creation"),
]

HEADERS = {
    "User-Agent": "CosmosVaultBot/1.0 (https://github.com/cosmos-vault)"
}

def generate_script(topic_title, subject_label):
    client = genai.Client(api_key=os.environ["GEMINI_API_KEY"])
    prompt = f"""
You are the lead documentary scriptwriter for the English YouTube channel 'Cosmos Vault'.
Topic: {topic_title} ({subject_label})

Write a gripping, cinematic 35-45 second YouTube Shorts script with exactly 6 short scenes:
- Scene 1 (Hook): A mind-bending opening question or fact in the first 3 seconds.
- Scene 2: The scale or extreme physics behind {subject_label}.
- Scene 3: A surprising real scientific detail most people never hear about.
- Scene 4: What makes this phenomenon so mysterious or dangerous.
- Scene 5: The bigger cosmic perspective.
- Scene 6 (Outro): End smoothly and thoughtfully WITHOUT begging to subscribe or like. Example: "The deeper we look, the stranger the universe becomes. Stay curious with Cosmos Vault."

Rules:
- Natural, conversational documentary English suitable for voiceover.
- Never use "#", "*", "/", or abbreviations in the spoken scenes.
- Return ONLY valid JSON:

{{
  "title": "Intriguing short title (max 55 chars, include #Shorts)",
  "description": "Concise 2-sentence description plus 4 clean hashtags: #space #astronomy #cosmos #shorts",
  "tags": ["cosmos vault", "space", "astronomy", "universe", "shorts"],
  "scenes": [
    "Scene 1 text",
    "Scene 2 text",
    "Scene 3 text",
    "Scene 4 text",
    "Scene 5 text",
    "Scene 6 text"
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
    voices = ["en-US-AndrewNeural", "en-US-GuyNeural", "en-US-ChristopherNeural", "en-US-JennyNeural"]
    last_err = None
    for attempt in range(4):
        voice = voices[attempt % len(voices)]
        try:
            communicate = edge_tts.Communicate(text, voice)
            await communicate.save(out_path)
            return
        except Exception as e:
            last_err = e
            await asyncio.sleep(2 * (attempt + 1))
    raise last_err

def fetch_wiki_space_photos(wiki_title, limit=6):
    api_url = "".join(["https", "://", "en.wikipedia.org", "/w/api.php"])
    params = {
        "action": "query",
        "titles": wiki_title,
        "prop": "images",
        "imlimit": "40",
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

        for ft in file_titles[:18]:
            if len(photos) >= limit:
                break
            info_params = {
                "action": "query",
                "titles": ft,
                "prop": "imageinfo",
                "iiprop": "url|size",
                "iiurlwidth": "1200",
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
                if w >= 600 and h >= 400 and url:
                    img_resp = requests.get(url, headers=HEADERS, timeout=25)
                    if img_resp.status_code == 200 and len(img_resp.content) > 20000:
                        photos.append(img_resp.content)
                        print(f"Space photo downloaded ({wiki_title}): {ft}")
    except Exception as e:
        print(f"Wikipedia error ({wiki_title}):", e)
    return photos

def compose_vertical_frame(raw_bytes, out_path, label_text):
    temp_path = out_path + ".raw"
    with open(temp_path, "wb") as f:
        f.write(raw_bytes)
    src = Image.open(temp_path).convert("RGB")

    bg_ratio = max(1200 / src.width, 2133 / src.height)
    bg_w, bg_h = int(src.width * bg_ratio), int(src.height * bg_ratio)
    bg = src.resize((bg_w, bg_h), Image.Resampling.LANCZOS)
    left = (bg_w - 1200) // 2
    top = (bg_h - 2133) // 2
    bg = bg.crop((left, top, left + 1200, top + 2133))
    bg = bg.filter(ImageFilter.GaussianBlur(24))
    bg = ImageEnhance.Brightness(bg).enhance(0.45)

    fg_w = 1080
    fg_h = int(src.height * (fg_w / src.width))
    if fg_h > 920:
        fg_h = 920
        fg_w = int(src.width * (fg_h / src.height))
    fg = src.resize((fg_w, fg_h), Image.Resampling.LANCZOS)

    draw = ImageDraw.Draw(bg)
    x = (1200 - fg_w) // 2
    y = 420
    draw.rectangle([x - 4, y - 4, x + fg_w + 4, y + fg_h + 4], outline=(0, 210, 255), width=4)
    bg.paste(fg, (x, y))

    try:
        font = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 40)
        bbox = draw.textbbox((0, 0), label_text, font=font)
        tw = bbox[2] - bbox[0]
        tx = (1200 - tw) // 2
        draw.rounded_rectangle([tx - 28, 320, tx + tw + 28, 395], radius=16, fill=(10, 25, 45), outline=(0, 210, 255), width=3)
        draw.text((tx, 335), label_text, font=font, fill=(255, 220, 100))
    except Exception as e:
        print("Label warning:", e)

    bg.save(out_path, quality=95)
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
PlayResX: 1080
PlayResY: 1920

[V4+ Styles]
Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, MarginR, MarginV, Encoding
Style: Default,DejaVu Sans,80,&H00FFFFFF,&H0000D4FF,&H00000000,&H90000000,-1,0,0,0,100,100,0,0,1,6,3,2,70,70,380,1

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
                if len(chunk) == 2:
                    start = format_ass_time(chunk[0]["start"])
                    end = format_ass_time(chunk[-1]["end"])
                    txt = " ".join(x["word"].strip() for x in chunk).upper()
                    lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}\n")
                    chunk = []
            if chunk:
                start = format_ass_time(chunk[0]["start"])
                end = format_ass_time(chunk[-1]["end"])
                txt = " ".join(x["word"].strip() for x in chunk).upper()
                lines.append(f"Dialogue: 0,{start},{end},Default,,0,0,0,,{txt}\n")
        else:
            start = format_ass_time(seg["start"])
            end = format_ass_time(seg["end"])
            txt = seg["text"].strip().replace("\n", " ").upper()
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
            "-vf", f"crop=1080:1920:'(iw-1080)/2 + {direction}*35*(t/{dur:.3f})':'(ih-1920)/2 - 25*(t/{dur:.3f})',setsar=1",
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
        "-vf", f"ass={ass_path},drawtext=text='COSMOS VAULT':fontfile=/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf:fontsize=42:fontcolor=white:box=1:boxcolor=black@0.6:boxborderw=14:x=(w-text_w)/2:y=110",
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
    print("Uploaded to YouTube! Video ID:", response["id"])

def main():
    topic_title, subject_label, wiki_title = random.choice(TOPICS)
    print("Selected topic:", topic_title)

    data = generate_script(topic_title, subject_label)
    scenes = data["scenes"]
    print("Title:", data["title"])

    photos = fetch_wiki_space_photos(wiki_title, limit=6)
    if not photos:
        photos = fetch_wiki_space_photos("Hubble_Space_Telescope", limit=6)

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
        img_f = f"scene_{i}.jpg"
        compose_vertical_frame(raw_img, img_f, subject_label)
        scene_images.append(img_f)

    with open("audio_concat.txt", "w") as f:
        for af in audio_files:
            f.write(f"file '{af}'\n")
    subprocess.run(["ffmpeg", "-y", "-f", "concat", "-safe", "0", "-i", "audio_concat.txt", "-c", "copy", "full_voice.mp3"], check=True)

    create_ass_subtitles("full_voice.mp3", "subs.ass")
    build_synced_video(scene_images, scene_durations, "full_voice.mp3", "subs.ass", "final_short.mp4")
    upload_to_youtube("final_short.mp4", data["title"], data["description"], data["tags"])

if __name__ == "__main__":
    main()
