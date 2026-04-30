# Tonnetz Architecture

Computational music composition engine. Math-first, LLM-assisted.

## Pipeline

```
input (style, mood, form, instrumentation)
    |
[1] FormGraph — plan sections as state machine traversal
    |
[2] HarmonicGenerator (Tonnetz graph) — progressions as constrained walks
    |
[3] VoiceLeadingOptimizer — minimize movement in voicing orbifold
    |
[4] MelodyGenerator — contour + rhythm over harmonic skeleton (LLM-assisted)
    |
[5] OrchestrationSolver — instrument assignment via constraint satisfaction
    |
[6] ExpressionLayer — dynamics, articulation, phrasing (LLM-assisted)
    |
[7] LilyPondExporter — render to .ly file
```

## Core Module (src/tonnetz/core/)

### pitch.py — Pitch algebra over Z/12Z

```python
class PitchClass:
    """Element of Z/12Z. Immutable."""
    value: int  # 0-11 (C=0, C#=1, ..., B=11)

    def transpose(self, interval: int) -> PitchClass
    def invert(self) -> PitchClass  # 12 - value mod 12
    def interval_to(self, other: PitchClass) -> int
    def __add__(self, interval: int) -> PitchClass
    def __sub__(self, other: PitchClass) -> int
    def name(self, prefer_flat: bool = False) -> str

class Pitch:
    """Absolute pitch = PitchClass + octave."""
    pitch_class: PitchClass
    octave: int  # scientific pitch notation (middle C = C4)

    def midi_number(self) -> int
    def frequency(self) -> float  # A4 = 440Hz
    def semitones_to(self, other: Pitch) -> int

class Interval:
    """Directed interval in semitones."""
    semitones: int

    @property
    def quality(self) -> str  # "m2", "M3", "P5", "A4", "d5", etc.

class Chord:
    """Unordered set of PitchClasses (abstract harmony)."""
    pitch_classes: frozenset[PitchClass]

    @classmethod
    def from_roman(cls, numeral: str, key: PitchClass) -> Chord
    @classmethod
    def major(cls, root: PitchClass) -> Chord
    @classmethod
    def minor(cls, root: PitchClass) -> Chord
    @classmethod
    def diminished(cls, root: PitchClass) -> Chord
    @classmethod
    def dominant_seventh(cls, root: PitchClass) -> Chord

    def inversion(self, n: int) -> tuple[PitchClass, ...]
    def is_subset_of(self, other: Chord) -> bool

class Voicing:
    """Ordered assignment of Chord to specific Pitches."""
    pitches: tuple[Pitch, ...]

    def total_movement_to(self, other: Voicing) -> int  # sum of semitone distances
    def smooth_movement_to(self, other: Voicing) -> int  # max single voice distance
```

### tonnetz.py — The Tonnetz graph

```python
class Tonnetz:
    """2D lattice: x-axis = perfect fifths, y-axis = major thirds.
    Nodes are PitchClasses. Chords are triangles.
    Neo-Riemannian operations are graph transformations."""

    graph: nx.Graph  # 12 nodes (pitch classes), edges for M3 and P5 relationships

    def __init__(self)  # builds the standard Tonnetz
    def get_triangle(self, root: PitchClass, quality: str) -> tuple[PitchClass, PitchClass, PitchClass]
    def parallel(self, chord: Chord) -> Chord  # P: major <-> minor (shared root + fifth)
    def relative(self, chord: Chord) -> Chord  # R: relative major/minor
    def leading_tone(self, chord: Chord) -> Chord  # L: leading-tone exchange

    def walk(self, start: Chord, operations: list[str]) -> list[Chord]
    def shortest_path(self, start: Chord, end: Chord) -> list[str]  # returns sequence of P/R/L
    def neighbors(self, chord: Chord) -> list[tuple[str, Chord]]  # all single-operation neighbors
```

### voice_leading.py — Optimal voice leading via orbifold geometry

```python
class VoiceLeadingOptimizer:
    """Finds optimal voice leading between chord sequences.
    Based on Tymoczko's orbifold model."""

    def __init__(self, n_voices: int = 4)

    def realize(self, chord: Chord, n_voices: int, range_low: Pitch, range_high: Pitch) -> list[Voicing]
        """All possible voicings of chord within range."""

    def optimal_path(self, voicings_a: list[Voicing], voicings_b: list[Voicing]) -> tuple[Voicing, Voicing, int]
        """Find pair of voicings minimizing total voice movement."""

    def realize_progression(self, chords: list[Chord], ranges: list[tuple[Pitch, Pitch]]) -> list[Voicing]
        """Optimally voice a full chord progression. Dynamic programming over voicing graph."""

    def check_parallels(self, v1: Voicing, v2: Voicing) -> list[str]
        """Detect parallel fifths and octaves."""
```

### form.py — Musical form as directed graph / state machine

```python
class FormSection:
    """A section of a musical form."""
    name: str  # "exposition", "development", "recapitulation", "A", "B", etc.
    bars: int
    key: PitchClass
    tempo: int  # BPM
    dynamic_range: tuple[str, str]  # ("pp", "ff")
    harmonic_density: float  # 0-1, how many chord changes per bar
    character: str  # "lyrical", "dramatic", "playful", etc.

class FormGraph:
    """Musical form as a directed graph."""
    graph: nx.DiGraph  # nodes = FormSections, edges = transitions

    @classmethod
    def sonata(cls, key: PitchClass, tempo: int) -> FormGraph
    @classmethod
    def ternary(cls, key: PitchClass, tempo: int) -> FormGraph  # ABA
    @classmethod
    def rondo(cls, key: PitchClass, tempo: int) -> FormGraph  # ABACABA
    @classmethod
    def theme_and_variations(cls, key: PitchClass, tempo: int, n_variations: int) -> FormGraph
    @classmethod
    def twelve_bar_blues(cls, key: PitchClass, tempo: int) -> FormGraph

    def sections(self) -> list[FormSection]
    def transitions(self) -> list[tuple[FormSection, FormSection, dict]]
    def total_bars(self) -> int
```

## Generators Module (src/tonnetz/generators/)

### harmony.py — Harmonic progression generation

```python
class HarmonicGenerator:
    """Generate chord progressions using Tonnetz walks and style-specific transition graphs."""

    def __init__(self, tonnetz: Tonnetz, style: str = "classical")

    def build_transition_graph(self, key: PitchClass, style: str) -> nx.DiGraph
        """Build weighted chord transition graph for a style.
        Weights = probability/naturalness of transition."""

    def generate_progression(self, section: FormSection, length_bars: int) -> list[tuple[Chord, int]]
        """Generate chord progression for a section.
        Returns list of (chord, duration_in_beats)."""

    def generate_from_tonnetz_walk(self, start: Chord, n_chords: int, operations: list[str] | None = None) -> list[Chord]
        """Generate progression via Neo-Riemannian operations on the Tonnetz."""
```

### melody.py — Melody generation

```python
class MelodyGenerator:
    """Generate melodies over harmonic progressions.
    Hybrid: algorithmic contour + LLM refinement."""

    def generate_contour(self, section: FormSection, progression: list[tuple[Chord, int]]) -> list[int]
        """Generate abstract melodic contour (intervals, no specific pitches yet)."""

    def realize_melody(self, contour: list[int], progression: list[tuple[Chord, int]], range: tuple[Pitch, Pitch]) -> list[Pitch]
        """Map contour to specific pitches that fit the harmony."""

    def add_rhythm(self, pitches: list[Pitch], section: FormSection) -> list[tuple[Pitch, float]]
        """Assign durations. Returns (pitch, duration_in_beats) pairs."""
```

## Solvers Module (src/tonnetz/solvers/)

### orchestration.py — Orchestration as constraint satisfaction

```python
class Instrument:
    name: str
    family: str  # "strings", "woodwinds", "brass", "percussion", "keyboard"
    range_low: Pitch
    range_high: Pitch
    clef: str
    transposition: int  # semitones (0 for concert pitch instruments)
    capabilities: set[str]  # "pizzicato", "tremolo", "mute", "double_stop", etc.

class OrchestrationSolver:
    """Assign voices to instruments using constraint satisfaction."""

    def __init__(self, instruments: list[Instrument])

    def solve(self, voicings: list[Voicing], style_constraints: dict | None = None) -> dict[int, Instrument]
        """Assign each voice index to an instrument.
        Constraints: range, avoid parallel motion in same family, timbral balance.
        Returns mapping voice_index -> Instrument."""

    def add_doublings(self, assignment: dict[int, Instrument], voicings: list[Voicing]) -> dict[int, list[Instrument]]
        """Add orchestral doublings (e.g., flute doubles violin melody at octave)."""

ORCHESTRA_PRESET: list[Instrument]  # Full orchestra
STRING_QUARTET_PRESET: list[Instrument]
CHAMBER_PRESET: list[Instrument]
PIANO_PRESET: list[Instrument]
```

## Exporters Module (src/tonnetz/exporters/)

### lilypond.py — LilyPond score generation

```python
class LilyPondExporter:
    """Convert internal representation to LilyPond .ly files."""

    def export(self, composition: Composition, path: str) -> str
        """Write .ly file. Returns the path."""

    def pitch_to_ly(self, pitch: Pitch) -> str
    def duration_to_ly(self, beats: float, time_sig: tuple[int, int]) -> str
    def chord_to_ly(self, voicing: Voicing) -> str
```

## LLM Module (src/tonnetz/llm/)

### expression.py — LLM-assisted expression and melody refinement

```python
class ExpressionAgent:
    """Uses Claude to add musical expression to a mathematically-generated skeleton."""

    def refine_melody(self, melody: list[tuple[Pitch, float]], context: str) -> list[tuple[Pitch, float]]
        """Refine melody with passing tones, ornaments, rhythmic variation."""

    def add_dynamics(self, score: list, form: FormGraph) -> list
        """Add dynamic markings, crescendos, diminuendos based on form."""

    def add_articulation(self, score: list, style: str) -> list
        """Add staccato, legato, accents, etc. based on style."""
```

## Composition Object

```python
class Composition:
    """The full score. Assembled by the pipeline."""
    title: str
    composer: str
    form: FormGraph
    sections: list[ScoredSection]  # each section has voices, instruments, dynamics
    tempo_map: list[tuple[int, int]]  # (bar_number, bpm)
    key_map: list[tuple[int, PitchClass]]  # (bar_number, key)

class ScoredSection:
    voices: dict[Instrument, list[tuple[Pitch | None, float, str]]]  # (pitch, duration, articulation)
    dynamics: list[tuple[int, str]]  # (beat_offset, dynamic_marking)
```
