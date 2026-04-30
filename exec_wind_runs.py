"""Build 'wind_runs' section (preserving shivering + solo_entry) — 8 bars, F minor, 132 BPM."""
import sys, os, json
sys.path.insert(0, os.path.dirname(__file__))

from src.tonnetz.engine import CompositionEngine

score_path = os.path.join(os.path.dirname(__file__), "winter-score.json")
engine = CompositionEngine(title="Winter (after Vivaldi)", key_root="F", key_mode="minor", tempo=132)
conductor = engine.conductor

# ── 1. Rebuild 'shivering' ──────────────────────────────────────────────
print("=== Rebuilding 'shivering' ===")
r = conductor._create_section(name="shivering", bars=8, key_root="F", key_mode="minor", tempo=132, character="cold, exposed, trembling")
print(f"  [create_section] {r}")
r = conductor._tonnetz_walk(section="shivering", start_chord="Fm", operations=["P", "R", "L", "P", "R", "L", "P", "R"])
print(f"  [tonnetz_walk] {r}")
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_figuration(section="shivering", voice=voice, pattern="tremolo", subdivisions=8)
    print(f"  [set_figuration] {r}")
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(section="shivering", voice=voice, marks=[{"beat": 0, "marking": "pp"}])
    print(f"  [set_dynamics] {r}")

# ── 2. Rebuild 'solo_entry' ─────────────────────────────────────────────
print("\n=== Rebuilding 'solo_entry' ===")
r = conductor._create_section(name="solo_entry", bars=8, key_root="F", key_mode="minor", tempo=132, character="hesitant, descending, cold")
print(f"  [create_section] {r}")
r = conductor._set_progression(section="solo_entry", chords=["i", "VI", "iv", "V", "i", "III", "V", "i"])
print(f"  [set_progression] {r}")
r = conductor._generate_melody(section="solo_entry", voice="Solo Violin", contour="descending", range_low="C5", range_high="C7", character="tentative", density=1.0)
print(f"  [generate_melody] {r}")
for voice in ["Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_figuration(section="solo_entry", voice=voice, pattern="tremolo", subdivisions=8)
    print(f"  [set_figuration] {r}")
for voice in ["Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(section="solo_entry", voice=voice, marks=[{"beat": 0, "marking": "ppp"}])
    print(f"  [set_dynamics] {r}")
r = conductor._set_dynamics(section="solo_entry", voice="Solo Violin", marks=[{"beat": 0, "marking": "p"}])
print(f"  [set_dynamics] {r}")

# ── 3. Build 'wind_runs' ────────────────────────────────────────────────
print("\n=== Building 'wind_runs' ===")

# 3a. Create section
r = conductor._create_section(
    name="wind_runs", bars=8, key_root="F", key_mode="minor",
    tempo=132, character="virtuosic, icy wind"
)
print(f"  [create_section] {r}")

# 3b. Circle of fifths from F going down 8 steps
r = conductor._circle_of_fifths(
    section="wind_runs", start="F", steps=8, direction="down"
)
print(f"  [circle_of_fifths] {r}")

# 3c. Solo Violin: arpeggiation, 8 subdivisions, ascending
r = conductor._set_figuration(
    section="wind_runs", voice="Solo Violin",
    pattern="arpeggiation", subdivisions=8, direction="ascending"
)
print(f"  [set_figuration Solo Violin] {r}")

# 3d. Violin I + II: tremolo, 8 subdivisions
for voice in ["Violin I", "Violin II"]:
    r = conductor._set_figuration(
        section="wind_runs", voice=voice,
        pattern="tremolo", subdivisions=8
    )
    print(f"  [set_figuration {voice}] {r}")

# 3e. Viola + Cello: arpeggiation, 4 subdivisions
for voice in ["Viola", "Cello"]:
    r = conductor._set_figuration(
        section="wind_runs", voice=voice,
        pattern="arpeggiation", subdivisions=4
    )
    print(f"  [set_figuration {voice}] {r}")

# 3f. Crescendo dynamics: p@0, f@24, ff@28 (all voices)
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(
        section="wind_runs", voice=voice,
        marks=[
            {"beat": 0, "marking": "p"},
            {"beat": 24, "marking": "f"},
            {"beat": 28, "marking": "ff"},
        ]
    )
    print(f"  [set_dynamics {voice}] {r}")

# ── 4. Save & summarize ─────────────────────────────────────────────────
engine.save_session(score_path)
print(f"\nSaved score to {score_path}")
print(f"\n{engine.get_summary()}")

# Detail for wind_runs
sect = engine.score.get_section("wind_runs")
if sect:
    print(f"\n--- Section 'wind_runs' detail ---")
    print(f"Bars: {sect.total_bars}, Key: {sect.key}, Tempo: {sect.tempo}")
    print(f"Character: {sect.character}")
    for i, bar in enumerate(sect.bars):
        voices_info = []
        for vname, voice in bar.voices.items():
            n_notes = len(voice.notes)
            dyns = [f"{d.marking}@{d.beat_offset}" for d in voice.dynamics]
            voices_info.append(f"{vname}: {n_notes} notes" + (f", dyn={dyns}" if dyns else ""))
        print(f"  Bar {i+1}: {'; '.join(voices_info) if voices_info else 'empty'}")
