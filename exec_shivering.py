"""Direct execution: rebuild 'shivering' section with Tonnetz walk + tremolo + pp."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))

from src.tonnetz.engine import CompositionEngine
from src.tonnetz.core.score import Score, Key
from src.tonnetz.core.pitch import PitchClass

# Fresh engine — build shivering from scratch
score_path = os.path.join(os.path.dirname(__file__), "winter-score.json")
engine = CompositionEngine(title="Winter (after Vivaldi)", key_root="F", key_mode="minor", tempo=132)
conductor = engine.conductor

# 2. Create section 'shivering' — 8 bars, F minor, 132 BPM
result = conductor._create_section(
    name="shivering",
    bars=8,
    key_root="F",
    key_mode="minor",
    tempo=132,
    character="cold, exposed, trembling"
)
print(f"[create_section] {result}")

# 3. Tonnetz walk: Fm → P R L P R L P R
result = conductor._tonnetz_walk(
    section="shivering",
    start_chord="Fm",
    operations=["P", "R", "L", "P", "R", "L", "P", "R"]
)
print(f"[tonnetz_walk] {result}")

# 4. Tremolo figuration — all 5 voices, 8 subdivisions
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    result = conductor._set_figuration(
        section="shivering",
        voice=voice,
        pattern="tremolo",
        subdivisions=8
    )
    print(f"[set_figuration] {result}")

# 5. pp dynamics at beat 0 for all voices
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    result = conductor._set_dynamics(
        section="shivering",
        voice=voice,
        marks=[{"beat": 0, "marking": "pp"}]
    )
    print(f"[set_dynamics] {result}")

# 6. Save score
engine.save_session(score_path)
print(f"\nSaved score to {score_path}")

# 8. Print summary
print(f"\n{engine.get_summary()}")

# 9. Show the section detail
sect = engine.score.get_section("shivering")
if sect:
    print(f"\n--- Section 'shivering' detail ---")
    print(f"Bars: {sect.total_bars}, Key: {sect.key}, Tempo: {sect.tempo}")
    print(f"Character: {sect.character}")
    for i, bar in enumerate(sect.bars):
        voices_info = []
        for vname, voice in bar.voices.items():
            n_notes = len(voice.notes)
            dyns = [f"{d.marking}@{d.beat_offset}" for d in voice.dynamics]
            voices_info.append(f"{vname}: {n_notes} notes" + (f", dyn={dyns}" if dyns else ""))
        print(f"  Bar {i+1}: {'; '.join(voices_info) if voices_info else 'empty'}")
