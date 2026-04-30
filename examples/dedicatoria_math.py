"""Dedicatoria — a love piece generated entirely by math.

Seed motif + Tonnetz walk + DP voice leading + Euclidean rhythms + motif transformations.
The AI's role: choosing which transforms to apply and where. Every note comes from math.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.tonnetz.core.motif import Motif, MotifNote
from src.tonnetz.core.pitch import PitchClass, Chord, Pitch, Voicing
from src.tonnetz.core.tonnetz import Tonnetz
from src.tonnetz.core.voice_leading import VoiceLeadingOptimizer
from src.tonnetz.core.score import Score, Section, Key, Bar, Voice, Note, DynamicMark, Instrument
from src.tonnetz.generators.rhythm import euclidean, to_durations, rotate
from src.tonnetz.generators.figuration import FigurationEngine

# ══════════════════════════════════════════════════════════════
#  SEED MOTIF: the ascending love phrase
#  0 → +2 → +4 → +5 (whole step, whole step, half step)
#  Rhythm: quarter, quarter, dotted quarter, eighth
#  This IS the piece. Everything derives from it.
# ══════════════════════════════════════════════════════════════
seed = Motif.from_tuples([
    (0, 1.0, "normal"),     # root — the beginning
    (2, 1.0, "normal"),     # whole step up — reaching
    (4, 1.5, "normal"),     # another whole step — opening
    (5, 0.5, "normal"),     # half step — the catch in your throat
])

# Transformations — all group theory
inverted = seed.invert()         # mirror: the answer to the question
retrograde = seed.retrograde()   # backwards: looking back
retro_inv = seed.retrograde_inversion()  # both: the reflection
augmented = seed.augment(2.0)    # slower: tenderness
diminished = seed.diminish(0.5)  # faster: excitement

print(f"Seed:      {seed.intervals()} {seed.durations()}")
print(f"Inverted:  {inverted.intervals()} {inverted.durations()}")
print(f"Retrograde:{retrograde.intervals()} {retrograde.durations()}")
print(f"Augmented: {augmented.intervals()} {augmented.durations()}")

# ══════════════════════════════════════════════════════════════
#  HARMONY: Tonnetz walk from Db major
#  P,R,L operations guarantee smooth voice leading (shared tones)
# ══════════════════════════════════════════════════════════════
tonnetz = Tonnetz()
tonic = Chord.major(PitchClass(1))  # Db major

# The harmonic journey:
# Section A (statement):  Db → Dbm → E → Ab  (P, R, L — intimate, chromatic)
# Section B (doubt):      Ab → Abm → B → Eb  (same ops from new start — darker)
# Section A' (return):    Eb → Ebm → Gb → Db  (walking home)
# Coda:                   Db (held)

walk_a = tonnetz.walk(tonic, ['P', 'L', 'R'])
walk_b_start = walk_a[-1]  # Ab
walk_b = tonnetz.walk(walk_b_start, ['P', 'L', 'R'])
walk_c_start = walk_b[-1]  # should be Eb area
walk_c = tonnetz.walk(walk_c_start, ['P', 'L', 'R'])

all_progressions = {
    'A': [tonic] + walk_a,
    'B': [walk_b_start] + walk_b,
    'A_prime': [walk_c_start] + walk_c,
    'coda': [tonic],
}

for name, chords in all_progressions.items():
    chord_names = []
    for c in chords:
        r = c.root().name(prefer_flat=True)
        q = c.quality()
        chord_names.append(f"{r}{'m' if q == 'minor' else ''}")
    print(f"Section {name}: {' → '.join(chord_names)}")

# ══════════════════════════════════════════════════════════════
#  VOICE LEADING: DP-optimized, register-constrained
# ══════════════════════════════════════════════════════════════
opt = VoiceLeadingOptimizer(n_voices=4)

voiced = {}
for name, chords in all_progressions.items():
    voiced[name] = opt.realize_progression(chords)
    for i, v in enumerate(voiced[name]):
        pitches = [p.name(prefer_flat=True) for p in v.pitches]

# ══════════════════════════════════════════════════════════════
#  EUCLIDEAN RHYTHMS for accompaniment
# ══════════════════════════════════════════════════════════════
tresillo = euclidean(3, 8)  # [T,F,F,T,F,F,T,F] — gentle, asymmetric
cinquillo = euclidean(5, 8)  # [T,F,T,T,F,T,T,F] — warmer, more active
accomp_rhythm_a = to_durations(tresillo, 0.5)  # 3+3+2 in eighths
accomp_rhythm_b = to_durations(cinquillo, 0.5)  # more active for B section

print(f"\nAccomp A rhythm: {accomp_rhythm_a}")
print(f"Accomp B rhythm: {accomp_rhythm_b}")

# ══════════════════════════════════════════════════════════════
#  BUILD THE SCORE
# ══════════════════════════════════════════════════════════════
score = Score(
    title="Dedicatoria",
    key=Key(PitchClass(1), "major"),  # Db major
    tempo=66,
    time_signature=(3, 4),
)

instruments = [
    Instrument(name="Solo Violin", family="strings", clef="treble"),
    Instrument(name="Violin I", family="strings", clef="treble"),
    Instrument(name="Violin II", family="strings", clef="treble"),
    Instrument(name="Viola", family="strings", clef="alto"),
    Instrument(name="Cello", family="strings", clef="bass"),
]
score.instruments = instruments

fig = FigurationEngine()

def fill_bar_with_motif(bar, motif, root_pitch, instrument_name, beats_per_bar=3.0):
    """Realize a motif at a given root and fill a bar."""
    voice = bar.add_voice(instrument_name)
    realized = motif.realize_at(root_pitch)
    total = 0.0
    for i, pitch in enumerate(realized):
        dur = motif.notes[i].duration
        if total + dur > beats_per_bar:
            dur = beats_per_bar - total
        if dur > 0:
            voice.add_note(pitch, dur)
            total += dur
    # Fill remaining with rest
    if total < beats_per_bar:
        voice.add_rest(beats_per_bar - total)

def fill_bar_accomp(bar, voicing, rhythm, instrument_name, voice_idx):
    """Fill bar with Euclidean rhythm on a single voice from the voicing."""
    voice = bar.add_voice(instrument_name)
    pitch = voicing.pitches[voice_idx] if voice_idx < len(voicing.pitches) else voicing.pitches[0]
    total = 0.0
    for dur in rhythm:
        if total + dur <= 3.0:
            voice.add_note(pitch, dur)
            total += dur
    if total < 3.0:
        voice.add_rest(3.0 - total)

def fill_bar_sustained(bar, voicing, instrument_name, voice_idx, beats=3.0):
    """Sustained whole-bar note from voicing."""
    voice = bar.add_voice(instrument_name)
    pitch = voicing.pitches[voice_idx] if voice_idx < len(voicing.pitches) else voicing.pitches[0]
    voice.add_note(pitch, beats)

# ─── SECTION A: THE STATEMENT (8 bars) ───
section_a = score.add_section("A_statement", 8, Key(PitchClass(1), "major"), 66, "tender, intimate")

# Bar 1-2: Cello alone with augmented (slow) seed
for i in range(2):
    bar = section_a.bars[i]
    if i == 0:
        fill_bar_with_motif(bar, augmented, Pitch(PitchClass(1), 3), "Cello")
    else:
        fill_bar_with_motif(bar, augmented, Pitch(PitchClass(1), 3), "Cello")

# Bar 3: Viola enters with sustained note
bar3 = section_a.bars[2]
fill_bar_sustained(bar3, voiced['A'][0], "Viola", 1)
fill_bar_sustained(bar3, voiced['A'][0], "Cello", 0)

# Bar 4: Violin II joins
bar4 = section_a.bars[3]
fill_bar_sustained(bar4, voiced['A'][0], "Violin II", 2)
fill_bar_sustained(bar4, voiced['A'][0], "Viola", 1)
fill_bar_sustained(bar4, voiced['A'][0], "Cello", 0)

# Bar 5-8: Solo violin enters with the seed motif, sequenced through the chords
for i in range(4, 8):
    bar = section_a.bars[i]
    chord_idx = min(i - 4, len(voiced['A']) - 1)
    voicing = voiced['A'][chord_idx]
    root = Pitch(all_progressions['A'][chord_idx].root(), 5)
    
    # Solo: seed motif transposed to chord root
    fill_bar_with_motif(bar, seed, root, "Solo Violin")
    
    # Violin I enters bar 6 with inverted motif (the response)
    if i >= 5:
        fill_bar_with_motif(bar, inverted, Pitch(voicing.pitches[3].pitch_class, 4), "Violin I")
    
    # Accompaniment: Euclidean rhythm
    fill_bar_accomp(bar, voicing, accomp_rhythm_a, "Violin II", 2)
    fill_bar_sustained(bar, voicing, "Viola", 1)
    fill_bar_sustained(bar, voicing, "Cello", 0)

# ─── SECTION B: THE DOUBT (8 bars) ───
section_b = score.add_section("B_doubt", 8, Key(PitchClass(8), "minor"), 66, "uncertain, searching")

for i in range(8):
    bar = section_b.bars[i]
    chord_idx = min(i // 2, len(voiced['B']) - 1)
    voicing = voiced['B'][chord_idx]
    root = Pitch(all_progressions['B'][chord_idx].root(), 5)
    
    # Solo: fragments — retrograde motif with rests
    if i % 2 == 0:
        fill_bar_with_motif(bar, retrograde, root, "Solo Violin")
    else:
        voice = bar.add_voice("Solo Violin")
        voice.add_rest(3.0)
    
    # Cello: ascending counter-theme (inverted motif)
    fill_bar_with_motif(bar, inverted, Pitch(voicing.pitches[0].pitch_class, 3), "Cello")
    
    # Inner voices: more active rhythm (cinquillo)
    fill_bar_accomp(bar, voicing, accomp_rhythm_b, "Violin I", 3)
    fill_bar_accomp(bar, voicing, accomp_rhythm_b, "Violin II", 2)
    fill_bar_sustained(bar, voicing, "Viola", 1)

# ─── SECTION A': THE RETURN (8 bars) ───
section_ap = score.add_section("A_prime_return", 8, Key(PitchClass(1), "major"), 66, "fuller, committed")

for i in range(8):
    bar = section_ap.bars[i]
    chord_idx = min(i // 2, len(voiced['A_prime']) - 1)
    voicing = voiced['A_prime'][chord_idx]
    root = Pitch(all_progressions['A_prime'][chord_idx].root(), 5)
    
    # Solo: original motif, now confident
    fill_bar_with_motif(bar, seed, root, "Solo Violin")
    
    # Violin I: inverted motif in counterpoint
    fill_bar_with_motif(bar, inverted, Pitch(voicing.pitches[3].pitch_class, 4), "Violin I")
    
    # Violin II: retrograde (looking back while moving forward)
    fill_bar_accomp(bar, voicing, accomp_rhythm_a, "Violin II", 2)
    
    # Viola + Cello: foundation
    fill_bar_sustained(bar, voicing, "Viola", 1)
    fill_bar_sustained(bar, voicing, "Cello", 0)

# ─── CODA: WHAT REMAINS (4 bars) ───
coda = score.add_section("coda", 4, Key(PitchClass(1), "major"), 56, "dissolving")
tonic_voicing = voiced['A'][0]

# Diminished (fast) motif fragments, getting softer
for i in range(4):
    bar = coda.bars[i]
    if i < 2:
        fill_bar_with_motif(bar, diminished, Pitch(PitchClass(1), 5), "Solo Violin")
        fill_bar_sustained(bar, tonic_voicing, "Cello", 0)
    elif i == 2:
        # Just solo violin
        fill_bar_with_motif(bar, seed, Pitch(PitchClass(1), 5), "Solo Violin")
    else:
        # Final bar: one held note
        voice = bar.add_voice("Solo Violin")
        voice.add_note(Pitch(PitchClass(1), 5), 3.0)

# ══════════════════════════════════════════════════════════════
#  EXPORT & RENDER
# ══════════════════════════════════════════════════════════════
print(f"\n{score.summary()}")

# Use the engine's export
from src.tonnetz.engine import CompositionEngine
engine = CompositionEngine.__new__(CompositionEngine)
engine.score = score
engine.conductor = None

# Add midiInstrument mapping
ly = engine.score_to_lilypond()

# Manually inject midiInstrument since engine might not have it
ly = ly.replace(
    'instrumentName = "Solo Violin"',
    'instrumentName = "Solo Violin" midiInstrument = #"violin"'
)
ly = ly.replace(
    'instrumentName = "Violin I"',
    'instrumentName = "Violin I" midiInstrument = #"violin"'
)
ly = ly.replace(
    'instrumentName = "Violin II"',
    'instrumentName = "Violin II" midiInstrument = #"violin"'
)
ly = ly.replace(
    'instrumentName = "Viola"',
    'instrumentName = "Viola" midiInstrument = #"viola"'
)
ly = ly.replace(
    'instrumentName = "Cello"',
    'instrumentName = "Cello" midiInstrument = #"cello"'
)

with open("dedicatoria-math.ly", "w") as f:
    f.write(ly)

print(f"LilyPond: dedicatoria-math.ly ({len(ly)} chars)")

# Render
import subprocess

r = subprocess.run(["lilypond", "-o", "dedicatoria-math", "dedicatoria-math.ly"],
                  capture_output=True, text=True, timeout=60)
if r.returncode != 0:
    print(f"LilyPond error: {r.stderr[-300:]}")
else:
    print("LilyPond: OK")

r = subprocess.run(["timidity", "dedicatoria-math.midi", "-Ow", "-o", "dedicatoria-math.wav"],
                  capture_output=True, text=True, timeout=60)
print(f"MIDI render: {r.stderr.strip()[-100:]}")

subprocess.run(["afconvert", "dedicatoria-math.wav", "dedicatoria-math.m4a",
               "-d", "aac", "-f", "m4af", "-b", "192000"],
              capture_output=True, timeout=60)

for f in ["dedicatoria-math.ly", "dedicatoria-math.pdf", "dedicatoria-math.m4a"]:
    sz = os.path.getsize(f) if os.path.exists(f) else 0
    print(f"  {f}: {sz:,} bytes")

print("\n✅ DONE — every note generated by math")
