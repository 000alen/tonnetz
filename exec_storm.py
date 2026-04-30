"""Build 'storm' section (preserving all prior sections) — 6 bars, F minor, 144 BPM."""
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

# ── 3. Rebuild 'wind_runs' ──────────────────────────────────────────────
print("\n=== Rebuilding 'wind_runs' ===")
r = conductor._create_section(name="wind_runs", bars=8, key_root="F", key_mode="minor", tempo=132, character="virtuosic, icy wind")
print(f"  [create_section] {r}")
r = conductor._circle_of_fifths(section="wind_runs", start="F", steps=8, direction="down")
print(f"  [circle_of_fifths] {r}")
r = conductor._set_figuration(section="wind_runs", voice="Solo Violin", pattern="arpeggiation", subdivisions=8, direction="ascending")
print(f"  [set_figuration Solo Violin] {r}")
for voice in ["Violin I", "Violin II"]:
    r = conductor._set_figuration(section="wind_runs", voice=voice, pattern="tremolo", subdivisions=8)
    print(f"  [set_figuration {voice}] {r}")
for voice in ["Viola", "Cello"]:
    r = conductor._set_figuration(section="wind_runs", voice=voice, pattern="arpeggiation", subdivisions=4)
    print(f"  [set_figuration {voice}] {r}")
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(section="wind_runs", voice=voice, marks=[
        {"beat": 0, "marking": "p"},
        {"beat": 24, "marking": "f"},
        {"beat": 28, "marking": "ff"},
    ])
    print(f"  [set_dynamics {voice}] {r}")

# ── 4. Rebuild 'chromatic_drift' ────────────────────────────────────────
print("\n=== Rebuilding 'chromatic_drift' ===")
r = conductor._create_section(name="chromatic_drift", bars=6, key_root="F", key_mode="minor", tempo=120, character="mysterious, floating")
print(f"  [create_section] {r}")
r = conductor._tonnetz_walk(section="chromatic_drift", start_chord="Fm", operations=["P", "L", "R", "P"])
print(f"  [tonnetz_walk] {r}")
for voice in ["Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_figuration(section="chromatic_drift", voice=voice, pattern="broken_chord")
    print(f"  [set_figuration {voice}] {r}")
r = conductor._set_figuration(section="chromatic_drift", voice="Solo Violin", pattern="arpeggiation", subdivisions=4, direction="alternating")
print(f"  [set_figuration Solo Violin] {r}")
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_articulation(section="chromatic_drift", voice=voice, style="legato")
    print(f"  [set_articulation {voice}] {r}")
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(section="chromatic_drift", voice=voice, marks=[{"beat": 0, "marking": "pp"}])
    print(f"  [set_dynamics {voice}] {r}")

# ── 5. Build 'storm' ────────────────────────────────────────────────────
print("\n=== Building 'storm' ===")

# 5a. Create section — 6 bars, F minor, 144 BPM (tempo surge = aggression)
r = conductor._create_section(
    name="storm", bars=6, key_root="F", key_mode="minor",
    tempo=144, character="aggressive, dramatic"
)
print(f"  [create_section] {r}")

# 5b. Harmonic progression: i, VI, iv, II, V, i (Neapolitan approach via bII)
r = conductor._set_progression(
    section="storm",
    chords=["i", "VI", "iv", "II", "V", "i"]
)
print(f"  [set_progression] {r}")

# 5c. Aggressive melody for Solo Violin — wide leaps, dramatic character
r = conductor._generate_melody(
    section="storm", voice="Solo Violin",
    contour="dramatic", range_low="C5", range_high="C7",
    character="aggressive", density=2.0
)
print(f"  [generate_melody] {r}")

# 5d. Violin I + II: tremolo, 8 subdivisions (furious bowing)
for voice in ["Violin I", "Violin II"]:
    r = conductor._set_figuration(
        section="storm", voice=voice,
        pattern="tremolo", subdivisions=8
    )
    print(f"  [set_figuration {voice}] {r}")

# 5e. Viola: arpeggiation, 8 subdivisions, ascending
r = conductor._set_figuration(
    section="storm", voice="Viola",
    pattern="arpeggiation", subdivisions=8, direction="ascending"
)
print(f"  [set_figuration Viola] {r}")

# 5f. Cello: arpeggiation, 8 subdivisions, ascending
r = conductor._set_figuration(
    section="storm", voice="Cello",
    pattern="arpeggiation", subdivisions=8, direction="ascending"
)
print(f"  [set_figuration Cello] {r}")

# 5g. ff dynamics at beat 0 for all voices
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_dynamics(
        section="storm", voice=voice,
        marks=[{"beat": 0, "marking": "ff"}]
    )
    print(f"  [set_dynamics {voice}] {r}")

# 5h. Marcato articulation on all voices
for voice in ["Solo Violin", "Violin I", "Violin II", "Viola", "Cello"]:
    r = conductor._set_articulation(
        section="storm", voice=voice, style="marcato"
    )
    print(f"  [set_articulation {voice}] {r}")

# ── 6. Save & summarize ─────────────────────────────────────────────────
engine.save_session(score_path)
print(f"\nSaved score to {score_path}")
print(f"\n{engine.get_summary()}")

# Detail for storm
sect = engine.score.get_section("storm")
if sect:
    print(f"\n--- Section 'storm' detail ---")
    print(f"Bars: {sect.total_bars}, Key: {sect.key}, Tempo: {sect.tempo}")
    print(f"Character: {sect.character}")
    for i, bar in enumerate(sect.bars):
        voices_info = []
        for vname, voice in bar.voices.items():
            n_notes = len(voice.notes)
            dyns = [f"{d.marking}@{d.beat_offset}" for d in voice.dynamics]
            arts = voice.articulations if voice.articulations else []
            info = f"{vname}: {n_notes} notes"
            if dyns: info += f", dyn={dyns}"
            if arts: info += f", art={arts}"
            voices_info.append(info)
        print(f"  Bar {i+1}: {'; '.join(voices_info) if voices_info else 'empty'}")
