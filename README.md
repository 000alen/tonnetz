# Tonnetz

A computational music composition engine that combines mathematical music theory with AI assistance. Math-first, LLM-assisted.

## Overview

Tonnetz generates complete musical compositions using:

- **Tonnetz Graph Theory**: Neo-Riemannian operations (P, R, L) for harmonic progression
- **Voice Leading Optimization**: Tymoczko's orbifold model with dynamic programming
- **Constraint Satisfaction**: CSP-based orchestration with real instrument ranges
- **Form Generation**: Classical musical forms as directed graphs
- **LLM Enhancement**: Claude integration for melodic refinement and expression

## Installation

```bash
git clone <repository-url>
cd tonnetz
uv sync
```

### Dependencies

- **Core**: `numpy`, `networkx`, `python-constraint`, `abjad`
- **LLM** (optional): `anthropic`

## Quick Start

```python
from tonnetz import quick_compose

# Generate a string quartet
composition = quick_compose(
    title="My First Tonnetz Piece",
    style="classical",
    form="ternary",
    key="D",
    instrumentation="string_quartet",
    tempo=120
)

# Export to LilyPond
from tonnetz.compose import CompositionEngine
engine = CompositionEngine()
engine.export_to_lilypond(composition, "my_piece.ly")
```

## Architecture

### Pipeline

```
Input (style, mood, form, instrumentation)
    ↓
[1] FormGraph — plan sections as state machine traversal
    ↓
[2] HarmonicGenerator (Tonnetz) — progressions as constrained walks
    ↓
[3] VoiceLeadingOptimizer — minimize movement in voicing orbifold
    ↓
[4] MelodyGenerator — contour + rhythm over harmonic skeleton
    ↓
[5] OrchestrationSolver — instrument assignment via CSP
    ↓
[6] ExpressionLayer — dynamics, articulation, phrasing (LLM)
    ↓
[7] LilyPondExporter — render to .ly file
```

### Core Modules

- **`tonnetz/core/pitch.py`**: Pitch algebra over Z/12Z
- **`tonnetz/core/tonnetz.py`**: Tonnetz graph, Neo-Riemannian operations
- **`tonnetz/core/voice_leading.py`**: Voice leading optimization
- **`tonnetz/core/form.py`**: Musical forms as directed graphs

### Generators

- **`tonnetz/generators/harmony.py`**: Harmonic progression generation
- **`tonnetz/generators/melody.py`**: Melody generation with contour and rhythm

### Solvers

- **`tonnetz/solvers/orchestration.py`**: Constraint-based instrument assignment

### Exporters

- **`tonnetz/exporters/lilypond.py`**: LilyPond score generation via Abjad

### LLM Integration

- **`tonnetz/llm/expression.py`**: Claude-assisted melody refinement and expression

## Examples

### Basic Usage

```python
from tonnetz import CompositionRequest, CompositionEngine

# Detailed composition request
request = CompositionRequest(
    title="Tonnetz Symphony",
    style="romantic",
    form="sonata",
    key=PitchClass.from_name("G"),
    instrumentation="orchestra",
    tempo=120,
    use_llm=True,
    llm_api_key="your-anthropic-api-key"
)

engine = CompositionEngine()
composition = engine.compose(request)
engine.export_to_lilypond(composition)
```

### Tonnetz Operations

```python
from tonnetz.core.tonnetz import Tonnetz
from tonnetz.core.pitch import Chord, PitchClass

tonnetz = Tonnetz()
c_major = Chord.major(PitchClass(0))

# Neo-Riemannian transformations
c_minor = tonnetz.parallel(c_major)      # Parallel (major ↔ minor)
a_minor = tonnetz.relative(c_major)      # Relative (C major → A minor)
e_minor = tonnetz.leading_tone(c_major)  # Leading-tone exchange

# Tonnetz walks
progression = tonnetz.walk(c_major, ["P", "R", "L", "P"])
```

### Voice Leading

```python
from tonnetz.core.voice_leading import VoiceLeadingOptimizer

optimizer = VoiceLeadingOptimizer(4)
chords = [Chord.major(pc) for pc in [0, 5, 7, 0]]  # I-IV-V-I
voicings = optimizer.realize_progression(chords)

for voicing in voicings:
    print([pitch.name() for pitch in voicing.pitches])
```

### Running Examples

```bash
uv run python examples/string_quartet.py
```

This generates:
- `examples/quartet_simple.ly` - Basic string quartet
- `examples/quartet_detailed.ly` - Advanced composition with analysis
- `examples/quartet_analysis.json` - Harmonic and formal analysis

## Musical Forms Supported

- **Sonata Form**: Exposition - Development - Recapitulation
- **Ternary (ABA)**: Contrasting middle section
- **Rondo**: ABACA... with recurring refrain
- **Theme and Variations**: Progressive elaborations
- **Binary (AB)**: Two-part form
- **12-Bar Blues**: Jazz/blues structure

## Instrumentation Presets

- **String Quartet**: 2 Violins, Viola, Cello
- **Chamber Ensemble**: Strings + Winds
- **Piano**: Solo keyboard
- **Orchestra**: Full orchestral forces

## Testing

```bash
uv run pytest tests/
```

Key test files:
- `tests/test_pitch.py` - Pitch algebra and chord theory
- `tests/test_tonnetz.py` - Neo-Riemannian operations
- `tests/test_voice_leading.py` - Voice leading optimization

## Advanced Features

### LLM Integration

With an Anthropic API key, enable AI-assisted refinement:

```python
request = CompositionRequest(
    # ... other parameters
    use_llm=True,
    llm_api_key="your-api-key"
)
```

The LLM will:
- Add passing tones and ornaments to melodies
- Generate appropriate dynamics and articulations
- Refine phrasing based on musical context

### Custom Instruments

```python
from tonnetz.solvers.orchestration import Instrument

custom_instrument = Instrument(
    name="Alto Saxophone",
    family="woodwinds",
    range_low=Pitch(PitchClass(10), 2),  # Bb2
    range_high=Pitch(PitchClass(6), 5),  # F#5
    clef="treble",
    transposition=-2,  # Bb instrument
    capabilities={"glissando", "growl"}
)
```

### Style-Specific Generation

```python
# Different styles affect:
# - Chord transition probabilities
# - Voice leading preferences  
# - Rhythmic patterns
# - Articulation choices

composition = quick_compose(
    title="Baroque Invention",
    style="baroque",  # vs "classical", "romantic", "jazz"
    form="binary"
)
```

## Output Formats

### LilyPond Export

Generated `.ly` files include:
- Full score layout with proper clefs and key signatures
- Instrument names and ranges
- Time signatures and tempo markings
- Basic dynamics and articulations

Render to PDF:
```bash
lilypond output.ly
```

### Analysis Export

JSON analysis includes:
- Form structure and section analysis
- Harmonic progressions with Roman numeral analysis
- Voice leading statistics
- Instrument range utilization

## Performance Notes

- Voice leading optimization uses dynamic programming for efficiency
- Tonnetz operations are O(1) graph lookups
- CSP orchestration scales with available instruments
- LLM calls are batched and cached when possible

## Contributing

The codebase is designed for extensibility:

1. **New Forms**: Add methods to `FormGraph` class
2. **New Instruments**: Extend orchestration presets
3. **New Styles**: Add transition weights to `HarmonicGenerator`
4. **New Operations**: Extend the Tonnetz graph with additional transformations

## License

MIT License - See LICENSE file for details.

## References

1. **Neo-Riemannian Theory**: Cohn, R. "Audacious Euphony" (2012)
2. **Voice Leading Geometry**: Tymoczko, D. "Geometry of Music" (2011)
3. **Tonnetz**: Riemann, H. "Ideen zu einer 'Lehre von den Tonvorstellungen'" (1914)
4. **Constraint Programming in Music**: Truchet, C. & Assayag, G. "Constraint Programming in Music" (2011)