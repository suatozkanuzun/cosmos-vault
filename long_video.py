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

# Ranked from highest click/search potential to lowest (50 Long Documentary topics)
TOPICS = [
    ("Inside Black Holes: What Physics Still Can't Explain", "BLACK HOLES", "Black_hole"),
    ("How James Webb Is Rewriting the Early Universe", "JAMES WEBB", "James_Webb_Space_Telescope"),
    ("Europa's Hidden Ocean: Our Best Shot at Alien Life?", "EUROPA OCEAN", "Europa_(moon)"),
    ("Voyager 1's 49-Year Journey Beyond the Solar System", "VOYAGER 1", "Voyager_1"),
    ("The Death of the Sun: Earth's Final 5 Billion Years", "SUN DEATH", "Sun"),
    ("When Andromeda Collides With the Milky Way", "GALAXY COLLISION", "Andromeda_Galaxy"),
    ("Dark Matter and Dark Energy: The 95% We Can't See", "DARK UNIVERSE", "Dark_matter"),
    ("The Terrifying Physics of Neutron Stars and Magnetars", "NEUTRON STARS", "Neutron_star"),
    ("The Fermi Paradox: Where Is Everybody?", "FERMI PARADOX", "Fermi_paradox"),
    ("Beyond the Observable Universe: What Lies Past the Edge?", "COSMIC EDGE", "Observable_universe"),
    ("TON 618 and the Monsters of the Deep Cosmos", "SUPERMASSIVE", "TON_618"),
    ("Could Humans Actually Colonize Mars?", "MARS COLONY", "Mars"),
    ("The Boötes Void and the Emptiest Places in Space", "COSMIC VOIDS", "Boötes_void"),
    ("How the First Stars Lit Up the Dark Ages", "FIRST STARS", "Stellar_evolution"),
    ("Titan: The Alien World With Lakes of Liquid Methane", "SATURN TITAN", "Titan_(moon)"),
    ("The Great Attractor: What Is Pulling Our Galaxy?", "GREAT ATTRACTOR", "Great_Attractor"),
    ("Rogue Planets: Orphan Worlds Drifting in Darkness", "ROGUE PLANETS", "Rogue_planet"),
    ("Exoplanets Where It Rains Glass, Iron, and Diamonds", "EXOPLANETS", "Exoplanet"),
    ("The Wow! Signal and History's Strangest Space Mysteries", "WOW SIGNAL", "Wow!_signal"),
    ("Saturn's Disappearing Rings: A Temporary Illusion", "SATURN RINGS", "Rings_of_Saturn"),
    ("Enceladus: Saturn's Icy Moon Shooting Water Into Space", "ENCELADUS", "Enceladus"),
    ("Wormholes and Warp Drives: Real Physics vs Sci-Fi", "WARP PHYSICS", "Wormhole"),
    ("How Jupiter Protects (and Threatens) Planet Earth", "JUPITER SHIELD", "Jupiter"),
    ("The First 3 Minutes After the Big Bang", "BIG BANG", "Big_Bang"),
    ("Kilonovas: Where Gold and Heavy Elements Are Born", "KILONOVA", "Kilonova"),
    ("How Sagittarius A* Shapes the Heart of Our Galaxy", "MILKY WAY CORE", "Sagittarius_A*"),
    ("Time Dilation: How Gravity Literally Slows Down Clocks", "TIME DILATION", "Time_dilation"),
    ("Venus: How Earth's Twin Became a Runaway Hellscape", "VENUS RUNAWAY", "Venus"),
    ("The Oort Cloud: The Frozen Shell Around Our Solar System", "OORT CLOUD", "Oort_cloud"),
    ("Could a Gamma-Ray Burst Ever Hit Earth?", "GAMMA BURST", "Gamma-ray_burst"),
    ("Oumuamua: The First Confirmed Interstellar Visitor", "OUMUAMUA", "ʻOumuamua"),
    ("How We Actually Measure Distances Across Billions of Light-Years", "COSMIC LADDER", "Cosmic_distance_ladder"),
    ("The Cosmic Microwave Background: Echo of Creation", "CMB ECHO", "Cosmic_microwave_background"),
    ("Pluto and the Kuiper Belt: Worlds at the Frozen Frontier", "PLUTO & KUIPER", "Pluto"),
    ("Why the Universe Is Expanding Faster Than Expected", "HUBBLE TENSION", "Expansion_of_the_universe"),
    ("Alpha Centauri: Exploring Our Closest Star System", "ALPHA CENTAURI", "Alpha_Centauri"),
    ("TRAPPIST-1: Seven Earth-Sized Planets Around One Star", "TRAPPIST-1", "TRAPPIST-1"),
    ("Inside the International Space Station: Living in Orbit", "ISS LIFE", "International_Space_Station"),
    ("How Gravitational Waves Revealed Colliding Black Holes", "LIGO WAVES", "Gravitational_wave"),
    ("The Ice Giants: Why Uranus and Neptune Remain Unexplored", "ICE GIANTS", "Neptune"),
    ("White Dwarfs and Red Dwarfs: The Longest-Lived Stars", "STELLAR END", "White_dwarf"),
    ("The Ultimate Fate of the Universe: Heat Death vs Big Rip", "END OF TIME", "Ultimate_fate_of_the_universe"),
    ("How NASA's DART Mission Proved We Can Move Asteroids", "DART DEFENSE", "Double_Asteroid_Redirection_Test"),
    ("Quasars: The Brightest Beacons in the Ancient Universe", "QUASARS", "Quasar"),
    ("How the Moon Formed From a Cataclysmic Collision", "MOON ORIGIN", "Giant-impact_hypothesis"),
    ("Solar Storms and Carrington Events: Can the Sun Break Earth?", "SOLAR STORMS", "Solar_flare"),
    ("The Pillars of Creation: Inside a Stellar Nursery", "PILLARS", "Pillars_of_Creation"),
    ("From Sputnik to Artemis: Humanity's Journey Back to the Moon", "ARTEMIS ERA", "Artemis_program"),
    ("The Most Extreme Moons in Our Solar System", "EXTREME MOONS", "Natural_satellite"),
    ("How Future Space Telescopes Will Search for Alien Biosignatures", "BIOSIGNATURES", "Biosignature"),
]


def main() -> None:
    topic_title, label, wiki_title = random.choice(TOPICS)
    work = Path("work_long")
    work.mkdir(exist_ok=True)

    data = run_cosmos_agents(topic_title, is_shorts=False)
    scenes = data["scenes"]
    images = fetch_wiki_space_images(wiki_title, work / "images", len(scenes), (1920, 1080))

    clips = []
    for idx, sc in enumerate(scenes):
        mp3 = work / f"v_{idx}.mp3"
        ov = work / f"ov_{idx}.png"
        mp4 = work / f"sc_{idx}.mp4"
        dur = synthesize_audio(sc["narration"], mp3)
        create_cosmic_badge(sc.get("badge", label), (1920, 1080), ov, is_shorts=False)
        wants_broll = sc.get("media_type", "broll" if idx % 2 == 0 else "archival") == "broll"
        broll = fetch_broll_video(sc.get("video_query", ""), work / f"br_{idx}.mp4", is_shorts=False) if wants_broll else None
        build_scene_clip(broll or images[idx], mp3, ov, dur, (1920, 1080), idx, mp4, is_broll=bool(broll))
        clips.append(mp4)

    out_mp4 = Path("final_long.mp4")
    concat_mix_and_subtitle(clips, work, out_mp4, is_shorts=False)
    title = data.get("title") or topic_title
    desc = data.get("description") or f"{topic_title} #space #astronomy #cosmos"
    tags = data.get("tags") or ["space", "astronomy", "cosmos", "documentary", "science"]
    vid_id = upload_to_youtube(out_mp4, title, desc, tags)
    print("Uploaded Cosmos Long ID:", vid_id)
    if data.get("thumbnail_text"):
        print("Suggested Thumbnail Text:", data["thumbnail_text"])
    if data.get("pinned_comment"):
        print("Suggested Pinned Comment:", data["pinned_comment"])


if __name__ == "__main__":
    main()
