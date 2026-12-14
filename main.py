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
    ("What Happens If You Fall Into a Black Hole?", "BLACK HOLE", "Black_hole"),
    ("Why James Webb Telescope Scared Astronomers", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Could Alien Life Exist Beneath Europa's Ice?", "EUROPA MOON", "Europa_(moon)"),
    ("The Terrifying Sound and Power of Neutron Stars", "NEUTRON STAR", "Neutron_star"),
    ("Where Is Voyager 1 Right Now in Interstellar Space?", "VOYAGER 1", "Voyager_1"),
    ("Why Saturn Is Slowly Losing Its Iconic Rings", "SATURN", "Saturn"),
    ("What Happens When Andromeda Collides With Us?", "ANDROMEDA", "Andromeda_Galaxy"),
    ("Inside the Pillars of Creation", "PILLARS OF CREATION", "Pillars_of_Creation"),
]


def main() -> None:
    topic_title, label, wiki_title = random.choice(TOPICS)
    work = Path("work_shorts")
    work.mkdir(exist_ok=True)

    prompt = f"""
You are the lead documentary scriptwriter for 'Cosmos Vault'.
Write a gripping 35-48 second YouTube Shorts script (~105 words) about: "{topic_title}"
Split into 6 scenes. Each scene must include:
- "narration": crisp spoken documentary English
- "badge": 2-4 word uppercase badge (e.g. "EVENT HORIZON", "13.8B LIGHT YEARS")
- "video_query": 2-3 word stock video query (e.g. "galaxy stars space", "nebula cosmos", "astronaut space")
Return JSON with keys: "title" (max 55 chars + #Shorts), "description" (2 sentences + #space #astronomy #cosmos #shorts), "tags" (list), "scenes" (list).
"""
    data = generate_script_json(prompt)
    scenes = data["scenes"]
    images = fetch_wiki_space_images(wiki_title, work / "images", len(scenes), (1080, 1920))

    clips = []
    for idx, sc in enumerate(scenes):
        mp3 = work / f"v_{idx}.mp3"
        ov = work / f"ov_{idx}.png"
        mp4 = work / f"sc_{idx}.mp4"
        dur = synthesize_audio(sc["narration"], mp3)
        create_cosmic_badge(sc.get("badge", label), (1080, 1920), ov, is_shorts=True)
        broll = fetch_broll_video(sc.get("video_query", ""), work / f"br_{idx}.mp4", is_shorts=True) if idx % 2 == 0 else None
        build_scene_clip(broll or images[idx], mp3, ov, dur, (1080, 1920), idx, mp4, is_broll=bool(broll))
        clips.append(mp4)

    out_mp4 = Path("final_short.mp4")
    concat_mix_and_subtitle(clips, work, out_mp4, is_shorts=True)
    title = data.get("title") or f"{topic_title} #Shorts"
    desc = data.get("description") or f"{topic_title} #space #astronomy #cosmos #shorts"
    tags = data.get("tags") or ["space", "astronomy", "cosmos", "science", "shorts"]
    vid_id = upload_to_youtube(out_mp4, title, desc, tags)
    print("Uploaded Cosmos Shorts ID:", vid_id)


if __name__ == "__main__":
    main()
