import random
from pathlib import Path
from utils_cosmos import (
    build_scene_clip,
    concat_mix_and_subtitle,
    create_cosmic_badge,
    fetch_broll_video,
    fetch_wiki_space_images,
    generate_script_json,
    synthesize_audio,
    upload_to_youtube,
)

TOPICS = [
    ("Inside Black Holes: What Physics Can't Explain Yet", "BLACK HOLE", "Black_hole"),
    ("How James Webb Is Rewriting the Early Universe", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Europa's Subsurface Ocean: Our Best Shot at Alien Life?", "EUROPA", "Europa_(moon)"),
    ("Voyager 1's 49-Year Journey Beyond the Solar System", "VOYAGER 1", "Voyager_1"),
]


def main() -> None:
    topic_title, label, wiki_title = random.choice(TOPICS)
    work = Path("work_long")
    work.mkdir(exist_ok=True)

    prompt = f"""
You are the lead documentary writer for 'Cosmos Vault'.
Write an 8-10 minute YouTube documentary script (~1,350 words) about: "{topic_title}"
Split into 12-14 scenes. Each scene must include:
- "narration": engaging spoken documentary English
- "badge": 2-4 word uppercase badge
- "video_query": 2-3 word stock video query (e.g. "deep space nebula", "radio telescope", "planet earth orbit")
Return JSON with keys: "title", "description", "tags", "scenes".
"""
    data = generate_script_json(prompt)
    scenes = data["scenes"]
    images = fetch_wiki_space_images(wiki_title, work / "images", len(scenes), (1920, 1080))

    clips = []
    for idx, sc in enumerate(scenes):
        mp3 = work / f"v_{idx}.mp3"
        ov = work / f"ov_{idx}.png"
        mp4 = work / f"sc_{idx}.mp4"
        dur = synthesize_audio(sc["narration"], mp3)
        create_cosmic_badge(sc.get("badge", label), (1920, 1080), ov, is_shorts=False)
        broll = fetch_broll_video(sc.get("video_query", ""), work / f"br_{idx}.mp4", is_shorts=False) if idx % 2 == 0 else None
        build_scene_clip(broll or images[idx], mp3, ov, dur, (1920, 1080), idx, mp4, is_broll=bool(broll))
        clips.append(mp4)

    out_mp4 = Path("final_long.mp4")
    concat_mix_and_subtitle(clips, work, out_mp4, is_shorts=False)
    title = data.get("title") or topic_title
    desc = data.get("description") or f"{topic_title} #space #astronomy #cosmos"
    tags = data.get("tags") or ["space", "astronomy", "cosmos", "documentary", "science"]
    vid_id = upload_to_youtube(out_mp4, title, desc, tags)
    print("Uploaded Cosmos Long ID:", vid_id)


if __name__ == "__main__":
    main()
