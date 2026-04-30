"""Orchestration as constraint satisfaction using python-constraint."""

from __future__ import annotations
from dataclasses import dataclass
from typing import ClassVar
from constraint import Problem, AllDifferentConstraint, FunctionConstraint

from ..core.pitch import Pitch, PitchClass, Voicing


@dataclass(frozen=True)
class Instrument:
    """An instrument with its properties and constraints."""
    name: str
    family: str  # "strings", "woodwinds", "brass", "percussion", "keyboard"
    range_low: Pitch
    range_high: Pitch
    clef: str  # "treble", "bass", "alto", "tenor"
    transposition: int  # semitones (0 for concert pitch instruments)
    capabilities: frozenset[str] = frozenset()  # "pizzicato", "tremolo", "mute", etc.
    timbre_weight: float = 1.0  # For timbral balance calculations

    def __post_init__(self):
        """Ensure capabilities is a frozenset."""
        if isinstance(self.capabilities, set):
            object.__setattr__(self, 'capabilities', frozenset(self.capabilities))

    def can_play(self, pitch: Pitch) -> bool:
        """Check if instrument can play this pitch."""
        # Account for transposition
        concert_pitch = pitch + self.transposition
        return (self.range_low.midi_number() <= concert_pitch.midi_number()
                <= self.range_high.midi_number())

    def written_pitch(self, concert_pitch: Pitch) -> Pitch:
        """Convert concert pitch to written pitch for this instrument."""
        return concert_pitch + (-self.transposition)

    def __str__(self) -> str:
        return f"{self.name} ({self.family})"


class OrchestrationSolver:
    """Assign voices to instruments using constraint satisfaction."""

    def __init__(self, instruments: list[Instrument]):
        """Initialize solver with available instruments."""
        self.instruments = instruments
        self.family_groups = self._group_by_family()

    def _group_by_family(self) -> dict[str, list[Instrument]]:
        """Group instruments by family."""
        groups = {}
        for instrument in self.instruments:
            if instrument.family not in groups:
                groups[instrument.family] = []
            groups[instrument.family].append(instrument)
        return groups

    def solve(
        self,
        voicings: list[Voicing],
        style_constraints: dict | None = None
    ) -> dict[int, Instrument]:
        """Assign each voice index to an instrument.

        Args:
            voicings: List of voicings to orchestrate
            style_constraints: Additional style-specific constraints

        Returns:
            Mapping from voice_index -> Instrument
        """
        if not voicings:
            return {}

        # Use the first voicing to determine voice count and ranges
        first_voicing = voicings[0]
        n_voices = len(first_voicing.pitches)

        # Calculate pitch ranges for each voice across all voicings
        voice_ranges = self._calculate_voice_ranges(voicings)

        # Create constraint problem
        problem = Problem()

        # Add variables (one per voice)
        for voice_idx in range(n_voices):
            problem.addVariable(voice_idx, self.instruments)

        # Add range constraints
        for voice_idx, (low_pitch, high_pitch) in enumerate(voice_ranges):
            def range_constraint(instrument: Instrument, low=low_pitch, high=high_pitch) -> bool:
                return (instrument.can_play(low) and instrument.can_play(high))

            problem.addConstraint(range_constraint, [voice_idx])

        # Add family balance constraints
        self._add_family_constraints(problem, n_voices, style_constraints)

        # Add instrument-specific constraints
        self._add_instrument_constraints(problem, voicings, style_constraints)

        # Solve
        solutions = problem.getSolutions()

        if not solutions:
            raise ValueError("No valid orchestration found")

        # Choose best solution based on scoring
        best_solution = self._score_solutions(solutions, voicings, style_constraints)

        return best_solution

    def _calculate_voice_ranges(self, voicings: list[Voicing]) -> list[tuple[Pitch, Pitch]]:
        """Calculate the pitch range for each voice across all voicings."""
        if not voicings:
            return []

        n_voices = len(voicings[0].pitches)
        ranges = []

        for voice_idx in range(n_voices):
            pitches = [voicing.pitches[voice_idx] for voicing in voicings]
            low_pitch = min(pitches, key=lambda p: p.midi_number())
            high_pitch = max(pitches, key=lambda p: p.midi_number())
            ranges.append((low_pitch, high_pitch))

        return ranges

    def _add_family_constraints(
        self,
        problem: Problem,
        n_voices: int,
        style_constraints: dict | None
    ) -> None:
        """Add constraints for family balance."""
        style_constraints = style_constraints or {}

        # Prefer diverse families for larger ensembles
        if n_voices >= 4:
            def family_diversity_constraint(*instruments):
                families = [inst.family for inst in instruments]
                unique_families = len(set(families))
                # Prefer at least 2 different families
                return unique_families >= min(2, len(self.family_groups))

            problem.addConstraint(family_diversity_constraint, list(range(n_voices)))

        # String quartet specific constraints
        if (n_voices == 4 and
            style_constraints.get("ensemble_type") == "string_quartet" and
            "strings" in self.family_groups):

            string_instruments = self.family_groups["strings"]
            if len(string_instruments) >= 4:
                def string_quartet_constraint(*instruments):
                    # All must be strings
                    return all(inst.family == "strings" for inst in instruments)

                problem.addConstraint(string_quartet_constraint, list(range(n_voices)))

    def _add_instrument_constraints(
        self,
        problem: Problem,
        voicings: list[Voicing],
        style_constraints: dict | None
    ) -> None:
        """Add instrument-specific constraints."""
        style_constraints = style_constraints or {}

        # No instrument doubling (unless explicitly allowed)
        if not style_constraints.get("allow_doubling", False):
            problem.addConstraint(AllDifferentConstraint(), list(range(len(voicings[0].pitches))))

        # Avoid parallel motion in same family
        def parallel_family_constraint(*instruments):
            families = [inst.family for inst in instruments]
            # Check if any family appears more than once
            family_counts = {}
            for family in families:
                family_counts[family] = family_counts.get(family, 0) + 1

            # If same family, voices should not move in parallel
            # This is simplified - in real implementation would check actual voice leading
            return True  # Placeholder - would need voicing analysis

        # Add voice crossing constraints
        def voice_crossing_constraint(*instruments):
            # Higher voices should generally be assigned to higher-ranged instruments
            # Simplified implementation
            for i in range(len(instruments) - 1):
                if (instruments[i].range_low.midi_number() >
                    instruments[i + 1].range_high.midi_number()):
                    return False
            return True

        if len(voicings[0].pitches) > 1:
            problem.addConstraint(voice_crossing_constraint, list(range(len(voicings[0].pitches))))

    def _score_solutions(
        self,
        solutions: list[dict],
        voicings: list[Voicing],
        style_constraints: dict | None
    ) -> dict[int, Instrument]:
        """Score solutions and return the best one."""
        if not solutions:
            raise ValueError("No solutions to score")

        best_solution = solutions[0]
        best_score = -float('inf')

        for solution in solutions:
            score = self._calculate_solution_score(solution, voicings, style_constraints)
            if score > best_score:
                best_score = score
                best_solution = solution

        return best_solution

    def _calculate_solution_score(
        self,
        solution: dict[int, Instrument],
        voicings: list[Voicing],
        style_constraints: dict | None
    ) -> float:
        """Calculate quality score for a solution."""
        score = 0.0
        style_constraints = style_constraints or {}

        # Range utilization score - prefer instruments using comfortable range
        for voice_idx, instrument in solution.items():
            voice_pitches = [voicing.pitches[voice_idx] for voicing in voicings]
            range_score = self._calculate_range_score(voice_pitches, instrument)
            score += range_score

        # Family balance score
        families = [inst.family for inst in solution.values()]
        unique_families = len(set(families))
        family_score = unique_families / len(self.family_groups)
        score += family_score * 10

        # Timbre balance score
        timbre_score = self._calculate_timbre_balance(solution)
        score += timbre_score

        # Style-specific bonuses
        if style_constraints.get("prefer_strings", False):
            string_count = sum(1 for inst in solution.values() if inst.family == "strings")
            score += string_count * 2

        return score

    def _calculate_range_score(self, pitches: list[Pitch], instrument: Instrument) -> float:
        """Calculate how well the pitches fit the instrument's range."""
        if not pitches:
            return 0.0

        range_span = instrument.range_high.midi_number() - instrument.range_low.midi_number()
        comfortable_low = instrument.range_low.midi_number() + range_span * 0.2
        comfortable_high = instrument.range_high.midi_number() - range_span * 0.2

        score = 0.0
        for pitch in pitches:
            midi_num = pitch.midi_number()
            if comfortable_low <= midi_num <= comfortable_high:
                score += 1.0  # Comfortable range
            elif instrument.range_low.midi_number() <= midi_num <= instrument.range_high.midi_number():
                score += 0.5  # Playable but not comfortable
            else:
                score -= 1.0  # Out of range

        return score / len(pitches) if pitches else 0.0

    def _calculate_timbre_balance(self, solution: dict[int, Instrument]) -> float:
        """Calculate timbral balance of the solution."""
        if not solution:
            return 0.0

        # Simple implementation - prefer balanced timbre weights
        weights = [inst.timbre_weight for inst in solution.values()]
        if not weights:
            return 0.0

        # Prefer solutions where instruments have similar weights (balanced)
        avg_weight = sum(weights) / len(weights)
        variance = sum((w - avg_weight) ** 2 for w in weights) / len(weights)
        return max(0.0, 5.0 - variance)  # Lower variance = higher score

    def add_doublings(
        self,
        assignment: dict[int, Instrument],
        voicings: list[Voicing]
    ) -> dict[int, list[Instrument]]:
        """Add orchestral doublings (e.g., flute doubles violin melody at octave)."""
        doublings = {}

        for voice_idx, primary_instrument in assignment.items():
            doublings[voice_idx] = [primary_instrument]

            # Add doublings based on family and style
            if primary_instrument.family == "strings":
                # Woodwinds can double strings
                woodwinds = self.family_groups.get("woodwinds", [])
                for woodwind in woodwinds:
                    if self._can_double(voice_idx, woodwind, voicings):
                        doublings[voice_idx].append(woodwind)
                        break  # Only one doubling per voice

        return doublings

    def _can_double(self, voice_idx: int, instrument: Instrument, voicings: list[Voicing]) -> bool:
        """Check if an instrument can double a voice."""
        voice_pitches = [voicing.pitches[voice_idx] for voicing in voicings]
        return all(instrument.can_play(pitch) for pitch in voice_pitches)


# Instrument presets

# String instruments
VIOLIN = Instrument(
    name="Violin",
    family="strings",
    range_low=Pitch(PitchClass(7), 3),   # G3
    range_high=Pitch(PitchClass(4), 7),  # E7
    clef="treble",
    transposition=0,
    capabilities=frozenset({"pizzicato", "tremolo", "harmonics", "double_stop"})
)

VIOLA = Instrument(
    name="Viola",
    family="strings",
    range_low=Pitch(PitchClass(0), 3),   # C3
    range_high=Pitch(PitchClass(4), 6),  # E6
    clef="alto",
    transposition=0,
    capabilities=frozenset({"pizzicato", "tremolo", "harmonics"})
)

CELLO = Instrument(
    name="Cello",
    family="strings",
    range_low=Pitch(PitchClass(0), 2),   # C2
    range_high=Pitch(PitchClass(0), 6),  # C6
    clef="bass",
    transposition=0,
    capabilities=frozenset({"pizzicato", "tremolo", "harmonics"})
)

DOUBLE_BASS = Instrument(
    name="Double Bass",
    family="strings",
    range_low=Pitch(PitchClass(4), 1),   # E1
    range_high=Pitch(PitchClass(7), 4),  # G4
    clef="bass",
    transposition=12,  # Sounds octave lower
    capabilities=frozenset({"pizzicato", "tremolo"})
)

# Woodwind instruments
FLUTE = Instrument(
    name="Flute",
    family="woodwinds",
    range_low=Pitch(PitchClass(0), 4),   # C4
    range_high=Pitch(PitchClass(0), 7),  # C7
    clef="treble",
    transposition=0,
    capabilities=frozenset({"flutter", "harmonics"})
)

OBOE = Instrument(
    name="Oboe",
    family="woodwinds",
    range_low=Pitch(PitchClass(10), 3),  # Bb3
    range_high=Pitch(PitchClass(7), 6),  # G6
    clef="treble",
    transposition=0,
    capabilities=frozenset()
)

CLARINET_BB = Instrument(
    name="Clarinet in Bb",
    family="woodwinds",
    range_low=Pitch(PitchClass(4), 3),   # E3
    range_high=Pitch(PitchClass(7), 6),  # G6
    clef="treble",
    transposition=-2,  # Bb instrument
    capabilities=frozenset()
)

BASSOON = Instrument(
    name="Bassoon",
    family="woodwinds",
    range_low=Pitch(PitchClass(10), 1),  # Bb1
    range_high=Pitch(PitchClass(4), 5),  # E5
    clef="bass",
    transposition=0,
    capabilities=frozenset()
)

# Brass instruments
HORN_F = Instrument(
    name="Horn in F",
    family="brass",
    range_low=Pitch(PitchClass(10), 2),  # Bb2
    range_high=Pitch(PitchClass(5), 5),  # F5
    clef="treble",
    transposition=7,  # F instrument
    capabilities=frozenset({"mute", "stopped"})
)

TRUMPET_BB = Instrument(
    name="Trumpet in Bb",
    family="brass",
    range_low=Pitch(PitchClass(4), 3),   # E3
    range_high=Pitch(PitchClass(10), 5), # Bb5
    clef="treble",
    transposition=-2,  # Bb instrument
    capabilities=frozenset({"mute"})
)

TROMBONE = Instrument(
    name="Trombone",
    family="brass",
    range_low=Pitch(PitchClass(4), 2),   # E2
    range_high=Pitch(PitchClass(10), 4), # Bb4
    clef="bass",
    transposition=0,
    capabilities=frozenset({"mute", "glissando"})
)

TUBA = Instrument(
    name="Tuba",
    family="brass",
    range_low=Pitch(PitchClass(2), 1),   # D1
    range_high=Pitch(PitchClass(5), 4),  # F4
    clef="bass",
    transposition=0,
    capabilities=frozenset()
)

# Piano
PIANO = Instrument(
    name="Piano",
    family="keyboard",
    range_low=Pitch(PitchClass(9), 0),   # A0
    range_high=Pitch(PitchClass(0), 8),  # C8
    clef="treble",  # Uses both treble and bass
    transposition=0,
    capabilities=frozenset({"sustain", "soft", "sostenuto"})
)

# Presets
STRING_QUARTET_PRESET = [VIOLIN, VIOLIN, VIOLA, CELLO]  # Two violins
CHAMBER_PRESET = [VIOLIN, VIOLA, CELLO, FLUTE, CLARINET_BB]
PIANO_PRESET = [PIANO]

ORCHESTRA_PRESET = [
    VIOLIN, VIOLIN, VIOLA, CELLO, DOUBLE_BASS,  # Strings
    FLUTE, OBOE, CLARINET_BB, BASSOON,          # Woodwinds
    HORN_F, TRUMPET_BB, TROMBONE, TUBA         # Brass
]