from utils_cosmos import generate_script_json


def _as_dict(data) -> dict:
    if isinstance(data, dict):
        return data
    if isinstance(data, list) and data and isinstance(data[0], dict):
        return {"scenes": data} if "narration" in data[0] else data[0]
    return {}


def _as_scenes(data, fallback: list[dict] | None = None) -> list[dict]:
    if isinstance(data, list):
        return data
    if isinstance(data, dict):
        scenes = data.get("scenes")
        if isinstance(scenes, list):
            return scenes
    return fallback or []


def hook_and_title_agent(topic_title: str, is_shorts: bool) -> dict:
    fmt = "35-48s YouTube Shorts" if is_shorts else "8-10 minute space documentary"
    prompt = f"""
You are Agent 1: Hook & CTR Strategist for the US YouTube channel 'Cosmos Vault' (space, astrophysics, NASA/JWST discoveries, cosmic mysteries).
Topic: "{topic_title}"
Format: {fmt}

Tasks:
1. Draft 5 distinct, scientifically grounded, high-curiosity titles (no fake clickbait). For Shorts keep under 58 chars and append #Shorts. For Long keep 50-65 chars.
2. Draft 3 opening 0-3 second hooks that create awe or a mind-bending scale contrast.
3. Pick the single strongest title and hook pair.

Return a single JSON object (NOT a list) with keys:
- "winning_title": string
- "winning_hook": string
- "reason": short 1-sentence reason why this pair wins CTR & retention
"""
    data = _as_dict(generate_script_json(prompt))
    return {
        "winning_title": data.get("winning_title") or (f"{topic_title} #Shorts" if is_shorts else topic_title),
        "winning_hook": data.get("winning_hook") or "",
        "reason": data.get("reason") or "",
    }


def writer_agent(topic_title: str, winning_hook: str, is_shorts: bool) -> dict:
    if is_shorts:
        length_rules = (
            "Write a gripping 35-to-48 second YouTube Shorts script (~100-115 words total).\n"
            "Split into 6 fast-paced scenes.\n"
            "End with a tight teaser inviting viewers to watch the full deep dive linked below."
        )
    else:
        length_rules = (
            "Write an original, deeply researched 8-to-10 minute space documentary script (~1,350 words).\n"
            "Cover: (1) The cosmic mystery or discovery, (2) The physics and mind-bending scale, "
            "(3) What NASA/JWST/telescopes actually observed, (4) What remains unknown and why it matters.\n"
            "Split into 12 to 14 distinct scenes."
        )

    prompt = f"""
You are Agent 2: Lead Documentary Writer for 'Cosmos Vault'.
Topic: "{topic_title}"
Opening Hook (MUST start Scene 1 with this): "{winning_hook}"

{length_rules}

Rules:
- Stay grounded in verified astronomy and physics facts (NASA, ESA, peer-reviewed findings).
- Avoid fluff intros ("Hey guys", "Welcome back", "In today's video").
- Short, evocative spoken sentences built for documentary voiceover.

Return a single JSON object (NOT a list) with key:
- "scenes": list of objects {{"narration": string}}
"""
    raw = generate_script_json(prompt)
    return {"scenes": _as_scenes(raw)}


def critic_agent(topic_title: str, draft_scenes: list[dict], is_shorts: bool) -> dict:
    min_max = "5 to 6" if is_shorts else "12 to 14"
    cta_rule = (
        "Add one natural, curiosity-driven subscribe CTA or full-video tease only in the final scene."
        if is_shorts
        else "Weave one brief, natural subscribe CTA mid-video right after a mind-blowing fact (never begging)."
    )
    prompt = f"""
You are Agent 3: Retention & Script Critic for 'Cosmos Vault'.
Topic: "{topic_title}"

Review this draft script JSON and aggressively sharpen it:
{draft_scenes}

Audit checklist:
1. Cut boring filler, repetitive adjectives, and robotic AI transitions.
2. Keep the first 3 seconds mesmerizing and clear.
3. Shorten long sentences so it sounds like a crisp US science documentary narrator.
4. {cta_rule}
5. Keep scene count at {min_max}.

Return a single JSON object (NOT a list) with keys:
- "scenes": list of improved objects {{"narration": string}}
- "edits_made": short 1-sentence summary of what you tightened
"""
    raw = generate_script_json(prompt)
    data = _as_dict(raw)
    scenes = _as_scenes(raw, fallback=draft_scenes)
    return {"scenes": scenes, "edits_made": data.get("edits_made") or ""}


def director_and_growth_agent(topic_title: str, winning_title: str, scenes: list[dict], is_shorts: bool) -> dict:
    tags_hint = "6-8 English tags" if is_shorts else "10-12 English tags"
    desc_hint = (
        "2 crisp sentences + #space #astronomy #cosmos #shorts"
        if is_shorts
        else "2 engaging paragraphs summarizing the cosmic discovery & physics + clean hashtags"
    )
    thumb_hint = "max 3 uppercase words contrasting with the title (e.g. 'BEYOND TIME')" if not is_shorts else ""
    prompt = f"""
You are Agent 4: Visual Director & YouTube Growth Specialist for 'Cosmos Vault'.
Topic: "{topic_title}"
Title: "{winning_title}"
Final Scenes:
{scenes}

For EVERY scene (same exact order and count), assign:
- "narration": keep the exact narration text unchanged
- "media_type": "broll" (dynamic motion shots like galaxy stars, nebula drift, planet orbit, astronaut, rocket launch) or "archival" (real NASA/Wikipedia telescope images). Aim for roughly a 50/50 mix.
- "video_query": 2-3 word concrete English Pixabay stock video query (e.g. "galaxy stars space", "nebula cosmos", "planet earth orbit")
- "badge": 2-4 word uppercase cosmic badge (e.g. "EVENT HORIZON", "13.8B LIGHT YEARS")

Also produce packaging & growth metadata:
- "description": {desc_hint}
- "tags": list of {tags_hint}
- "thumbnail_text": {thumb_hint}
- "pinned_comment": 1 thought-provoking question about space or the universe to spark comments

Return a single JSON object (NOT a list) with keys:
"scenes", "description", "tags", "thumbnail_text", "pinned_comment".
"""
    raw = generate_script_json(prompt)
    data = _as_dict(raw)
    return {
        "scenes": _as_scenes(raw, fallback=scenes),
        "description": data.get("description") or f"{topic_title} #space #astronomy #cosmos",
        "tags": data.get("tags") or ["space", "astronomy", "cosmos", "nasa", "science"],
        "thumbnail_text": data.get("thumbnail_text") or "",
        "pinned_comment": data.get("pinned_comment") or "",
    }


def run_cosmos_agents(topic_title: str, is_shorts: bool) -> dict:
    print(f"[Agent 1] Hook & CTR strategist working on: {topic_title}")
    hook_pack = hook_and_title_agent(topic_title, is_shorts=is_shorts)
    print(f"[Agent 1] Selected title: {hook_pack['winning_title']}")

    print("[Agent 2] Space documentary writer drafting script...")
    draft = writer_agent(topic_title, hook_pack["winning_hook"], is_shorts=is_shorts)
    draft_scenes = draft.get("scenes") or []
    if not draft_scenes:
        raise RuntimeError("Writer agent returned empty scenes.")

    print("[Agent 3] Critic auditing retention & pacing...")
    edited = critic_agent(topic_title, draft_scenes, is_shorts=is_shorts)
    print(f"[Agent 3] Notes: {edited['edits_made']}")

    print("[Agent 4] Visual director & growth packaging...")
    final_pack = director_and_growth_agent(
        topic_title,
        hook_pack["winning_title"],
        edited["scenes"],
        is_shorts=is_shorts,
    )

    return {
        "title": hook_pack["winning_title"],
        "description": final_pack["description"],
        "tags": final_pack["tags"],
        "thumbnail_text": final_pack["thumbnail_text"],
        "pinned_comment": final_pack["pinned_comment"],
        "scenes": final_pack["scenes"],
    }
