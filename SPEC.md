# Tonnetz v0.2 — Collaborative Composition Engine

## Goal

Compose a piece comparable to Vivaldi's Winter (RV 297, Movement 1) through natural language guidance + mathematical engine. Solo violin concerto with string ensemble, F minor, ~3 minutes.

## Architecture

```
Human (natural language guidance)
    ↓
LLM Conductor (Claude — interprets intent → tool calls)
    ↓
Composition State (mutable score graph)
    ↓
Math Engine (Tonnetz harmony, voice leading DP, figuration patterns)
    ↓
LilyPond Export → Render (FluidSynth or timidity)
    ↓
Audio playback → Human listens → more guidance
```

The LLM never writes notes. It commands the math engine via typed tools. The math guarantees correctness. The LLM handles the creative mapping from words to musical operations.

## Composition State

```python
class Score:
    """Mutable score — the central document."""
    title: str
    key: Key                           # current global key
    tempo: int                         # current BPM
    time_signature: tuple[int, int]
    instruments: list[Instrument]
    sections: list[Section]

class Section:
    name: str                          # "A", "B", "development", etc.
    key: Key                           # can differ from global
    tempo: int
    bars: list[Bar]
    character: str                     # "shivering", "lyrical", "storm"

class Bar:
    number: int
    voices: dict[str, Voice]           # instrument_name → Voice

class Voice:
    notes: list[Note]                  # sequence of notes/rests
    dynamics: list[DynamicMark]
    articulations: list[Articulation]

class Note:
    pitch: Pitch | None                # None = rest
    duration: float                    # in beats (1.0 = quarter, 0.25 = 16th)
    tie: bool
    ornament: str | None               # "trill", "mordent", "turn", etc.

class DynamicMark:
    beat_offset: float
    marking: str                       # "pp", "ff", "crescendo", "diminuendo"

class Key:
    root: PitchClass
    mode: str                          # "major", "minor", "dorian", etc.
```

## LLM Tools (Claude tool_use)

### Structural Tools

```
create_section(name, bars, key, tempo, character)
    → adds a new section to the score

delete_section(name)
    → removes a section

reorder_sections(order: list[str])
    → rearrange section order

extend_section(name, bars)
    → add empty bars to a section

split_section(name, at_bar, new_name)
    → split a section into two
```

### Harmony Tools

```
set_progression(section, chords: list[str])
    → set chord progression using Roman numerals or chord names
    → engine voices automatically via DP

tonnetz_walk(section, start_chord, operations: list["P"|"R"|"L"])
    → generate progression via Neo-Riemannian operations

circle_of_fifths(section, start, steps, direction)
    → generate circle-of-fifths sequence

modulate(section, to_key, method: "pivot"|"chromatic"|"direct", at_bar)
    → insert modulation at specified point

set_pedal(section, voice, pitch, bars)
    → sustained or repeated pedal tone
```

### Figuration Tools

```
set_figuration(section, voice, pattern, params)
    patterns:
      - "tremolo": repeated notes, speed parameter
      - "alberti": alberti bass pattern (C-E-G-E)
      - "arpeggiation": rolled chords, direction (up/down/alternating)
      - "scale_run": scale passages connecting chord tones
      - "sequence": repeated melodic pattern transposed through progression
      - "walking_bass": stepwise bass line connecting chord roots
      - "ostinato": repeated rhythmic/melodic pattern
      - "broken_chord": arpeggiated chord in specified rhythm
      - "block_chord": chordal, homophonic texture
      - "unison_melody": all voices on the melody

set_rhythm(section, voice, pattern: list[float])
    → override rhythmic pattern (in beats)
    → e.g. [0.25, 0.25, 0.25, 0.25] = four 16th notes per beat
```

### Melody Tools

```
generate_melody(section, voice, params)
    params:
      - contour: "ascending"|"descending"|"arch"|"valley"|"static"|"wave"
      - range: (low_pitch, high_pitch)
      - character: "hesitant"|"confident"|"lyrical"|"aggressive"|"playful"
      - density: float (notes per beat)
      - use_chord_tones: float (0-1, how often to land on chord tones)

add_countermelody(section, voice, reference_voice, relationship)
    relationships:
      - "contrary_motion": moves opposite to reference
      - "parallel": same rhythm, offset interval
      - "imitation": delayed copy (canon/fugue)
      - "complementary": fills gaps in reference rhythm

develop_motif(source_section, source_bars, target_section, target_bars, technique)
    techniques:
      - "literal": exact repeat
      - "sequence": transposed repeat following harmony
      - "inversion": intervals flipped
      - "retrograde": backwards
      - "augmentation": doubled durations
      - "diminution": halved durations
      - "fragmentation": use only part of the motif
      - "embellishment": add passing/neighbor tones
```

### Expression Tools

```
set_dynamics(section, voice, marks: list[{beat, marking}])
    → place dynamics at specific beats

hairpin(section, voice, from_bar, to_bar, from_dynamic, to_dynamic)
    → gradual dynamic change

set_tempo_change(section, at_bar, new_tempo | "accelerando" | "ritardando")

set_articulation(section, voice, bars, style)
    styles: "legato", "staccato", "marcato", "tenuto", "pizzicato", "arco"

add_ornament(section, voice, bar, beat, ornament)
    ornaments: "trill", "mordent", "turn", "appoggiatura", "acciaccatura"
```

### Query Tools (read-only, for the LLM to understand current state)

```
get_score_summary()
    → returns section overview, keys, tempos, bar counts

get_section(name)
    → returns detailed section content

get_bars(section, voice, from_bar, to_bar)
    → returns specific bars with full note/dynamic data

get_harmony(section)
    → returns current chord progression

analyze_voice_leading(section)
    → returns parallel 5ths/octaves, voice crossing, range violations
```

## Figuration Engine (new module)

```python
# src/tonnetz/generators/figuration.py

class FigurationEngine:
    """Generates rhythmic/melodic patterns over chord progressions."""

    def tremolo(self, voicing: Voicing, voice_idx: int, subdivisions: int = 4) -> list[Note]:
        """Repeated notes. subdivisions = notes per beat."""

    def alberti(self, voicing: Voicing) -> list[Note]:
        """Bottom-top-middle-top pattern (classical keyboard)."""

    def arpeggiation(self, voicing: Voicing, direction: str, subdivisions: int) -> list[Note]:
        """Rolled chord. direction = 'up'|'down'|'alternating'."""

    def scale_run(self, from_pitch: Pitch, to_pitch: Pitch, key: Key, beats: float) -> list[Note]:
        """Scale passage filling duration between two pitches."""

    def sequence(self, motif: list[Note], progression: list[Chord], key: Key) -> list[list[Note]]:
        """Transpose motif through chord progression."""

    def walking_bass(self, progression: list[Chord], key: Key) -> list[Note]:
        """Stepwise bass line connecting chord roots via passing tones."""

    def broken_chord(self, voicing: Voicing, rhythm: list[float]) -> list[Note]:
        """Chord tones in specified rhythmic pattern."""

    def ostinato(self, pattern: list[Note], n_bars: int) -> list[Note]:
        """Repeat pattern for n bars, transposing to fit harmony."""
```

## Conductor Agent (new module)

```python
# src/tonnetz/llm/conductor.py

class Conductor:
    """LLM agent that interprets natural language → tool calls."""

    def __init__(self, score: Score, engine: CompositionEngine):
        self.score = score
        self.engine = engine
        self.client = Anthropic()
        self.tools = self._build_tools()  # all tools above as Claude tool definitions
        self.history = []  # conversation history

    def guidance(self, instruction: str) -> str:
        """Process a natural language instruction.
        Returns description of what was done + any questions."""
        # 1. Add instruction to history
        # 2. Call Claude with tools + current score state
        # 3. Execute tool calls
        # 4. Return summary of changes

    def _system_prompt(self) -> str:
        """Includes: music theory knowledge, current score state,
        available tools, style reference (e.g. 'Vivaldi Baroque concerto')."""

    def render(self) -> tuple[str, str]:
        """Export to LilyPond, render to audio.
        Returns (ly_path, audio_path)."""
```

## Pipeline for "Compose Vivaldi's Winter"

```
Human: "compose something like Vivaldi's Winter for solo violin and strings"

Conductor:
  1. Understands: Baroque concerto, F minor, fast, solo+ripieno, programmatic (winter)
  2. create_section("shivering", 8, Fm, 132, "tremolo, cold, exposed")
  3. create_section("solo_entry", 8, Fm, 132, "hesitant solo over tremolo")
  4. create_section("circle_descent", 8, Fm, 132, "virtuosic 16th runs")
  5. create_section("tonnetz_drift", 10, Fm, 120, "chromatic color shift")
  6. create_section("storm", 4, Fm, 144, "tutti, dramatic conclusion")
  7. For each section: set_progression → set_figuration → generate_melody
  8. Render, present to human