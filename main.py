import random
from pathlib import Path
from agents_cosmos import run_cosmos_agents
from utils_cosmos import (
    build_scene_clip,
    concat_mix_and_subtitle,
    create_cosmic_badge,
    fetch_broll_video,
    fetch_wiki_space_images,
    synthesize_audio,
    upload_to_youtube,
)

# Ranked from highest click/search potential to lowest (50 Shorts topics)
TOPICS = [
    ("What Happens If You Fall Into a Black Hole?", "BLACK HOLE", "Black_hole"),
    ("Why James Webb Scared Astronomers", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Could Alien Life Hide Beneath Europa's Ice?", "EUROPA MOON", "Europa_(moon)"),
    ("The Terrifying Power of Neutron Stars", "NEUTRON STAR", "Neutron_star"),
    ("Where Is Voyager 1 Right Now?", "VOYAGER 1", "Voyager_1"),
    ("What Happens When Andromeda Hits Us?", "ANDROMEDA", "Andromeda_Galaxy"),
    ("Why Saturn Is Losing Its Iconic Rings", "SATURN", "Saturn"),
    ("The Biggest Star Ever Discovered", "UY SCUTI", "UY_Scuti"),
    ("Inside the Pillars of Creation", "PILLARS", "Pillars_of_Creation"),
    ("Why Nothing Can Escape a Black Hole", "EVENT HORIZON", "Event_horizon"),
    ("The Sound of a Black Hole Recorded by NASA", "NASA AUDIO", "Perseus_cluster"),
    ("Could a Rogue Planet Destroy Earth?", "ROGUE PLANET", "Rogue_planet"),
    ("What If the Sun Vanished Right Now?", "SUN VANISHES", "Sun"),
    ("The Scariest Planet Where It Rains Glass", "HD 189733B", "HD_189733_b"),
    ("How Close Is the Nearest Black Hole to Earth?", "GAIA BH1", "Gaia_BH1"),
    ("What Lies at the Edge of the Observable Universe?", "COSMIC EDGE", "Observable_universe"),
    ("Why Uranus Rolls Sideways Around the Sun", "URANUS TILT", "Uranus"),
    ("The Largest Black Hole Ever Found: TON 618", "TON 618", "TON_618"),
    ("Could We Ever Travel Faster Than Light?", "LIGHT SPEED", "Speed_of_light"),
    ("Why Mars Lost Its Magnetic Field and Oceans", "ANCIENT MARS", "Mars"),
    ("The Boötes Void: Space's Creepiest Empty Zone", "BOOTES VOID", "Boötes_void"),
    ("What Happens Inside a Magnetar Star?", "MAGNETAR", "Magnetar"),
    ("How Long Does It Take to Reach Pluto?", "PLUTO TRIP", "Pluto"),
    ("Why Venus Is Hotter Than Mercury", "VENUS HEAT", "Venus"),
    ("The Wow! Signal: Still Unexplained Since 1977", "WOW SIGNAL", "Wow!_signal"),
    ("How Fast Is Earth Moving Through Space?", "COSMIC SPEED", "Earth"),
    ("Could Humans Actually Live on Titan?", "SATURN TITAN", "Titan_(moon)"),
    ("What Is the Great Attractor Pulling Our Galaxy?", "GREAT ATTRACTOR", "Great_Attractor"),
    ("The Diamond Planet Twice the Size of Earth", "55 CANCRI E", "55_Cancri_e"),
    ("Why We Still Haven't Found Alien Civilizations", "FERMI PARADOX", "Fermi_paradox"),
    ("What Happens When a White Dwarf Explodes?", "SUPERNOVA", "Type_Ia_supernova"),
    ("How Big Is the Supermassive Black Hole Sagittarius A*?", "SAGITTARIUS A*", "Sagittarius_A*"),
    ("Why the Moon Is Slowly Drifting Away From Earth", "MOON DRIFT", "Moon"),
    ("The Coldest Known Place in the Universe", "BOOMERANG NEBULA", "Boomerang_Nebula"),
    ("What Is Dark Matter Actually Made Of?", "DARK MATTER", "Dark_matter"),
    ("How NASA Plans to Deflect a Killer Asteroid", "DART MISSION", "Double_Asteroid_Redirection_Test"),
    ("The Mysterious Oumuamua Interstellar Object", "OUMUAMUA", "ʻOumuamua"),
    ("Why Jupiter's Great Red Spot Is Shrinking", "JUPITER STORM", "Great_Red_Spot"),
    ("What Would Happen If Two Neutron Stars Collided?", "KILONOVA", "Kilonova"),
    ("How Old Is the Water You Drink?", "COSMIC WATER", "Water"),
    ("The First Photograph of a Black Hole Explained", "M87* PHOTO", "Messier_87"),
    ("Why Mercury Has Shrunk Over Billions of Years", "MERCURY", "Mercury_(planet)"),
    ("Could Enceladus Harbor Microscopic Life?", "ENCELADUS", "Enceladus"),
    ("How Telescopes Literally Look Back in Time", "TIME MACHINE", "Hubble_Space_Telescope"),
    ("The Largest Structure in the Known Universe", "COSMIC WEB", "Hercules–Corona_Borealis_Great_Wall"),
    ("Why Stars Twinkle (And Planets Don't)", "STARLIGHT", "Star"),
    ("What Happens to Astronauts in Zero Gravity?", "MICROGRAVITY", "International_Space_Station"),
    ("The Zombie Stars That Refuse to Stay Dead", "PULSAR", "Pulsar"),
    ("How Long Until the Sun Becomes a Red Giant?", "RED GIANT", "Red_giant"),
    ("Why Space Smells Like Seared Steak", "SPACE SMELL", "Outer_space"),
]


def main() -> None:
    topic_title, label, wiki_title = random.choice(TOPICS)
    work = Path("work_shorts")
    work.mkdir(exist_ok=True)

    data = run_cosmos_agents(topic_title, is_shorts=True)
    scenes = data["scenes"]
    images = fetch_wiki_space_images(wiki_title, work / "images", len(scenes), (1080, 1920))

    clips = []
    for idx, sc in enumerate(scenes):
        mp3 = work / f"v_{idx}.mp3"
        ov = work / f"ov_{idx}.png"
        mp4 = work / f"sc_{idx}.mp4"
        dur = synthesize_audio(sc["narration"], mp3)
        create_cosmic_badge(sc.get("badge", label), (1080, 1920), ov, is_shorts=True)
        wants_broll = sc.get("media_type", "broll" if idx % 2 == 0 else "archival") == "broll"
        broll = fetch_broll_video(sc.get("video_query", ""), work / f"br_{idx}.mp4", is_shorts=True) if wants_broll else None
        build_scene_clip(broll or images[idx], mp3, ov, dur, (1080, 1920), idx, mp4, is_broll=bool(broll))
        clips.append(mp4)

    out_mp4 = Path("final_short.mp4")
    concat_mix_and_subtitle(clips, work, out_mp4, is_shorts=True)
    title = data.get("title") or f"{topic_title} #Shorts"
    desc = data.get("description") or f"{topic_title} #space #astronomy #cosmos #shorts"
    tags = data.get("tags") or ["space", "astronomy", "cosmos", "science", "shorts"]
    vid_id = upload_to_youtube(out_mp4, title, desc, tags)
    print("Uploaded Cosmos Shorts ID:", vid_id)
    if data.get("pinned_comment"):
        print("Suggested Pinned Comment:", data["pinned_comment"])


if __name__ == "__main__":
    main()
