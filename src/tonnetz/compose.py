"""Main composition pipeline chaining all modules together."""

from __future__ import annotations
from dataclasses import dataclass
from typing import Any, Optional
import random

from .core.pitch import PitchClass, Pitch
from .core.form import FormGraph, FormSection
from .core.tonnetz import Tonnetz
from .core.voice_leading import VoiceLeadingOptimizer
from .generators.harmony import HarmonicGenerator, ChordDuration
from .generators.melody import MelodyGenerator, MelodyNote
from .solvers.orchestration import OrchestrationSolver, Instrument
from .exporters.lilypond import LilyPondExporter
from .llm.expression import ExpressionAgent


@dataclass
class CompositionRequest:
    """Request parameters for composition."""
    title: str
    composer: str = "Tonnetz Engine"
    key: PitchClass = None
    style: str = "classical"
    mood: str = "lyrical"
    form: str = "ternary"
    instrumentation: str = "string_quartet"
    length_bars: int = 64
    tempo: int = 120
    seed: int | None = None
    use_llm: bool = False
    llm_api_key: str | None = None

    def __post_init__(self):
        if self.key is None:
            self.key = PitchClass(0)  # Default to C major


@dataclass
class CompositionSection:
    """A completed section of music."""
    form_section: FormSection
    harmony: list[ChordDuration]
    voices: dict[Instrument, list[MelodyNote]]
    dynamics: list[dict] | None = None


@dataclass
class Composition:
    """Complete composition result."""
    title: str
    composer: str
    form: FormGraph
    sections: list[CompositionSection]
    instrumentation: list[Instrument]
    key: PitchClass
    tempo: int

    def total_duration(self) -> float:
        """Total duration in beats."""
        return sum(
            sum(cd.duration for cd in section.harmony)
            for section in self.sections
        )


class CompositionEngine:
    """Main composition engine coordinating all modules."""

    def __init__(self):
        """Initialize the composition engine."""
        self.tonnetz = Tonnetz()
        self.voice_leading_optimizer = VoiceLeadingOptimizer()
        self.exporter = LilyPondExporter()

    def compose(self, request: CompositionRequest) -> Composition:
        """Generate a complete composition."""
        # Set random seed for reproducibility
        if request.seed is not None:
            random.seed(request.seed)

        print(f"🎵 Composing '{request.title}' in {request.style} style...")

        # Step 1: Generate form
        print("📋 Planning musical form...")
        form = self._create_form(request)

        # Step 2: Set up instrumentation
        print("🎻 Setting up instrumentation...")
        instruments = self._setup_instrumentation(request.instrumentation)
        orchestration_solver = OrchestrationSolver(instruments)

        # Step 3: Generate each section
        print("🎼 Generating musical content...")
        sections = []
        harmony_generator = HarmonicGenerator(self.tonnetz, request.style)
        melody_generator = MelodyGenerator(request.seed)

        # Optional LLM setup
        expression_agent = None
        if request.use_llm and request.llm_api_key:
            try:
                expression_agent = ExpressionAgent(request.llm_api_key)
                print("🤖 LLM expression agent initialized")
            except Exception as e:
                print(f"⚠️  LLM initialization failed: {e}")

        for i, form_section in enumerate(form.sections()):
            print(f"   Generating section {i+1}: {form_section.name}")
            section = self._compose_section(
                form_section,
                harmony_generator,
                melody_generator,
                orchestration_solver,
                expression_agent,
                request
            )
            sections.append(section)

        # Step 4: Create final composition
        composition = Composition(
            title=request.title,
            composer=request.composer,
            form=form,
            sections=sections,
            instrumentation=instruments,
            key=request.key,
            tempo=request.tempo
        )

        print(f"✅ Composition complete! Duration: {composition.total_duration():.1f} beats")
        return composition

    def _create_form(self, request: CompositionRequest) -> FormGraph:
        """Create the musical form."""
        if request.form.lower() == "sonata":
            return FormGraph.sonata(request.key, request.tempo)
        elif request.form.lower() == "ternary":
            return FormGraph.ternary(request.key, request.tempo)
        elif request.form.lower() == "rondo":
            return FormGraph.rondo(request.key, request.tempo)
        elif request.form.lower() == "binary":
            return FormGraph.binary(request.key, request.tempo)
        elif request.form.lower() == "theme_and_variations":
            return FormGraph.theme_and_variations(request.key, request.tempo, 3)
        elif request.form.lower() == "blues":
            return FormGraph.twelve_bar_blues(request.key, request.tempo)
        else:
            # Default to ternary
            return FormGraph.ternary(request.key, request.tempo)

    def _setup_instrumentation(self, instrumentation: str) -> list[Instrument]:
        """Set up instruments for the composition."""
        from .solvers.orchestration import (
            STRING_QUARTET_PRESET, CHAMBER_PRESET, PIANO_PRESET, ORCHESTRA_PRESET
        )

        if instrumentation.lower() == "string_quartet":
            return STRING_QUARTET_PRESET.copy()
        elif instrumentation.lower() == "chamber":
            return CHAMBER_PRESET.copy()
        elif instrumentation.lower() == "piano":
            return PIANO_PRESET.copy()
        elif instrumentation.lower() == "orchestra":
            return ORCHESTRA_PRESET.copy()
        else:
            # Default to string quartet
            return STRING_QUARTET_PRESET.copy()

    def _compose_section(
        self,
        form_section: FormSection,
        harmony_generator: HarmonicGenerator,
        melody_generator: MelodyGenerator,
        orchestration_solver: OrchestrationSolver,
        expression_agent: Optional[ExpressionAgent],
        request: CompositionRequest
    ) -> CompositionSection:
        """Compose a single section."""

        # Generate harmony
        harmony = harmony_generator.generate_progression(form_section, form_section.bars)

        # Convert chord progressions to voicings
        chords = [cd.chord for cd in harmony]
        voicings = self.voice_leading_optimizer.realize_progression(chords)

        # Assign instruments to voices
        voice_assignments = orchestration_solver.solve(
            voicings,
            {"ensemble_type": request.instrumentation}
        )

        # Generate melodies for each voice
        voices = {}
        for voice_idx, instrument in voice_assignments.items():
            # Determine range for this voice
            voice_range = (instrument.range_low, instrument.range_high)

            # Generate melody for this voice
            melody = melody_generator.generate_complete_melody(
                form_section, harmony, voice_range
            )

            # Apply LLM refinement if available
            if expression_agent:
                try:
                    context = f"Section: {form_section.name}, Character: {form_section.character}, Key: {form_section.key.name()}"
                    melody = expression_agent.refine_melody(melody, context, request.style)
                except Exception as e:
                    print(f"⚠️  LLM melody refinement failed: {e}")

            voices[instrument] = melody

        return CompositionSection(
            form_section=form_section,
            harmony=harmony,
            voices=voices
        )

    def export_to_lilypond(self, composition: Composition, output_path: str = None) -> str:
        """Export composition to LilyPond format."""
        if output_path is None:
            # Generate filename from title
            safe_title = "".join(c for c in composition.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_title = safe_title.replace(' ', '_').lower()
            output_path = f"{safe_title}.ly"

        print(f"📄 Exporting to {output_path}...")

        if len(composition.instrumentation) == 1:
            # Single instrument
            instrument = composition.instrumentation[0]
            all_notes = []

            for section in composition.sections:
                if instrument in section.voices:
                    all_notes.extend(section.voices[instrument])

            return self.exporter.export_melody(
                all_notes, instrument, composition.title, output_path
            )

        elif len(composition.instrumentation) == 4 and all(
            inst.family == "strings" for inst in composition.instrumentation
        ):
            # String quartet
            violin1_notes = []
            violin2_notes = []
            viola_notes = []
            cello_notes = []

            for section in composition.sections:
                instruments = list(section.voices.keys())
                if len(instruments) >= 4:
                    violin1_notes.extend(section.voices[instruments[0]])
                    violin2_notes.extend(section.voices[instruments[1]])
                    viola_notes.extend(section.voices[instruments[2]])
                    cello_notes.extend(section.voices[instruments[3]])

            return self.exporter.export_string_quartet(
                violin1_notes, violin2_notes, viola_notes, cello_notes,
                composition.title, output_path
            )

        else:
            # General multi-instrument score
            all_voices = {}
            for section in composition.sections:
                for instrument, notes in section.voices.items():
                    if instrument not in all_voices:
                        all_voices[instrument] = []
                    all_voices[instrument].extend(notes)

            return self.exporter.export_score(
                all_voices, composition.title, output_path
            )

    def analyze_composition(self, composition: Composition) -> dict[str, Any]:
        """Analyze the completed composition."""
        analysis = {
            "title": composition.title,
            "total_duration_beats": composition.total_duration(),
            "total_measures": sum(section.form_section.bars for section in composition.sections),
            "key": composition.key.name(),
            "tempo": composition.tempo,
            "instrumentation": [inst.name for inst in composition.instrumentation],
            "form_analysis": [],
            "harmonic_analysis": [],
            "voice_leading_analysis": [],
        }

        # Analyze each section
        for i, section in enumerate(composition.sections):
            # Form analysis
            analysis["form_analysis"].append({
                "section": section.form_section.name,
                "bars": section.form_section.bars,
                "key": section.form_section.key.name(),
                "character": section.form_section.character,
                "harmonic_density": section.form_section.harmonic_density,
            })

            # Harmonic analysis
            chord_names = []
            for cd in section.harmony:
                root = cd.chord.root()
                quality = cd.chord.quality()
                chord_names.append(f"{root.name()}{quality}")

            analysis["harmonic_analysis"].append({
                "section": section.form_section.name,
                "progression": chord_names,
                "total_chords": len(section.harmony),
            })

        return analysis

    def save_analysis(self, composition: Composition, output_path: str = None) -> str:
        """Save composition analysis to JSON file."""
        if output_path is None:
            safe_title = "".join(c for c in composition.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_title = safe_title.replace(' ', '_').lower()
            output_path = f"{safe_title}_analysis.json"

        analysis = self.analyze_composition(composition)

        import json
        with open(output_path, 'w') as f:
            json.dump(analysis, f, indent=2)

        return output_path


# Convenience function for quick composition
def quick_compose(
    title: str,
    style: str = "classical",
    form: str = "ternary",
    key: str = "C",
    instrumentation: str = "string_quartet",
    tempo: int = 120,
    seed: int | None = None
) -> Composition:
    """Quick composition with sensible defaults."""

    # Parse key
    try:
        key_pc = PitchClass.from_name(key)
    except ValueError:
        key_pc = PitchClass(0)  # Default to C

    request = CompositionRequest(
        title=title,
        style=style,
        form=form,
        key=key_pc,
        instrumentation=instrumentation,
        tempo=tempo,
        seed=seed
    )

    engine = CompositionEngine()
    return engine.compose(request)