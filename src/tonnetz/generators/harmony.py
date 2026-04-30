"""Harmonic progression generation using Tonnetz walks and style-specific transition graphs."""

from __future__ import annotations
from typing import ClassVar
import random
from dataclasses import dataclass
import networkx as nx

from ..core.pitch import PitchClass, Chord
from ..core.tonnetz import Tonnetz
from ..core.form import FormSection


@dataclass
class ChordDuration:
    """A chord with its duration in beats."""
    chord: Chord
    duration: int  # Duration in beats

    def __str__(self) -> str:
        return f"{self.chord} ({self.duration} beats)"


class HarmonicGenerator:
    """Generate chord progressions using Tonnetz walks and style-specific transition graphs."""

    # Common chord progressions by style
    CLASSICAL_PROGRESSIONS: ClassVar[dict[str, list[str]]] = {
        "major": ["I", "IV", "V", "I"],
        "minor": ["i", "iv", "V", "i"],
        "sequence": ["I", "vi", "IV", "V"],
        "circle_of_fifths": ["I", "vi", "ii", "V", "I"],
    }

    ROMANTIC_PROGRESSIONS: ClassVar[dict[str, list[str]]] = {
        "major": ["I", "vi", "ii", "V7", "I"],
        "minor": ["i", "VI", "iv", "V7", "i"],
        "chromatic": ["I", "V7/vi", "vi", "V7", "I"],
    }

    JAZZ_PROGRESSIONS: ClassVar[dict[str, list[str]]] = {
        "ii_V_I": ["ii7", "V7", "I"],
        "turnaround": ["I", "vi7", "ii7", "V7"],
        "circle": ["I", "vi7", "ii7", "V7", "iii7", "vi7", "ii7", "V7"],
    }

    # Transition weights for different styles
    STYLE_WEIGHTS: ClassVar[dict[str, dict[tuple[str, str], float]]] = {
        "classical": {
            ("I", "IV"): 0.8, ("I", "V"): 0.9, ("I", "vi"): 0.7,
            ("IV", "V"): 0.9, ("IV", "I"): 0.6, ("IV", "ii"): 0.5,
            ("V", "I"): 1.0, ("V", "vi"): 0.4, ("V", "IV"): 0.3,
            ("vi", "IV"): 0.8, ("vi", "ii"): 0.7, ("vi", "V"): 0.6,
            ("ii", "V"): 0.9, ("ii", "vi"): 0.4,
        },
        "romantic": {
            ("I", "vi"): 0.9, ("I", "ii"): 0.6, ("I", "V7"): 0.8,
            ("vi", "ii"): 0.8, ("vi", "IV"): 0.7, ("vi", "V7"): 0.5,
            ("ii", "V7"): 0.9, ("ii", "vi"): 0.4,
            ("V7", "I"): 1.0, ("V7", "vi"): 0.6,
            ("IV", "V7"): 0.8, ("IV", "I"): 0.7,
        },
        "jazz": {
            ("I", "vi7"): 0.8, ("I", "ii7"): 0.7, ("I", "V7"): 0.6,
            ("vi7", "ii7"): 0.9, ("ii7", "V7"): 1.0, ("V7", "I"): 0.9,
            ("iii7", "vi7"): 0.8, ("vi7", "V7"): 0.4,
        },
    }

    def __init__(self, tonnetz: Tonnetz, style: str = "classical"):
        """Initialize harmonic generator."""
        self.tonnetz = tonnetz
        self.style = style.lower()
        self.transition_graph = None

    def _roman_to_chord(self, numeral: str, key: PitchClass) -> Chord:
        """Convert Roman numeral to Chord in given key."""
        # Handle extensions
        base_numeral = numeral.rstrip("7")
        has_seventh = "7" in numeral

        # Parse degree
        degree_map = {
            "I": 0, "i": 0, "II": 2, "ii": 2, "III": 4, "iii": 4,
            "IV": 5, "iv": 5, "V": 7, "v": 7, "VI": 9, "vi": 9,
            "VII": 11, "vii": 11
        }

        if base_numeral not in degree_map:
            raise ValueError(f"Unknown Roman numeral: {base_numeral}")

        degree = degree_map[base_numeral]
        root = key.transpose(degree)

        # Determine quality
        is_major = base_numeral[0].isupper()

        if has_seventh:
            if is_major:
                if base_numeral == "V":
                    return Chord.dominant_seventh(root)
                else:
                    return Chord.major_seventh(root)
            else:
                return Chord.minor_seventh(root)
        else:
            if is_major:
                return Chord.major(root)
            else:
                return Chord.minor(root)

    def build_transition_graph(self, key: PitchClass, style: str) -> nx.DiGraph:
        """Build weighted chord transition graph for a style."""
        graph = nx.DiGraph()

        # Get style-specific weights
        weights = self.STYLE_WEIGHTS.get(style, self.STYLE_WEIGHTS["classical"])

        # Add all chords as nodes
        chords = {}
        for from_numeral, to_numeral in weights.keys():
            if from_numeral not in chords:
                chords[from_numeral] = self._roman_to_chord(from_numeral, key)
            if to_numeral not in chords:
                chords[to_numeral] = self._roman_to_chord(to_numeral, key)

        for chord in chords.values():
            graph.add_node(chord)

        # Add weighted edges
        for (from_numeral, to_numeral), weight in weights.items():
            from_chord = chords[from_numeral]
            to_chord = chords[to_numeral]
            graph.add_edge(from_chord, to_chord, weight=weight)

        return graph

    def generate_progression(self, section: FormSection, length_bars: int) -> list[ChordDuration]:
        """Generate chord progression for a section."""
        # Build transition graph for this section's key
        if self.transition_graph is None or self._last_key != section.key:
            self.transition_graph = self.build_transition_graph(section.key, self.style)
            self._last_key = section.key

        # Calculate number of chords based on harmonic density
        chords_per_bar = max(0.25, section.harmonic_density)
        total_beats = length_bars * 4  # Assuming 4/4 time
        avg_chord_duration = int(4 / chords_per_bar)

        progression = []
        remaining_beats = total_beats

        # Start with tonic
        tonic = Chord.major(section.key) if section.character != "minor" else Chord.minor(section.key)
        current_chord = tonic

        while remaining_beats > 0:
            # Determine chord duration
            max_duration = min(avg_chord_duration * 2, remaining_beats)
            min_duration = max(1, avg_chord_duration // 2)
            duration = random.randint(min_duration, max(min_duration, int(max_duration)))
            duration = min(duration, remaining_beats)

            progression.append(ChordDuration(current_chord, duration))
            remaining_beats -= duration

            if remaining_beats <= 0:
                break

            # Choose next chord based on transition weights
            next_chord = self._choose_next_chord(current_chord)
            current_chord = next_chord

        # Ensure we end on tonic if this is a cadential section
        if section.character in ["lyrical", "conclusive"] and progression:
            progression[-1] = ChordDuration(tonic, progression[-1].duration)

        return progression

    def _choose_next_chord(self, current_chord: Chord) -> Chord:
        """Choose next chord based on transition weights."""
        if current_chord not in self.transition_graph:
            # Use Tonnetz operations as fallback
            neighbors = self.tonnetz.neighbors(current_chord)
            if neighbors:
                operation, next_chord = random.choice(neighbors)
                return next_chord
            return current_chord

        # Get weighted successors
        successors = list(self.transition_graph.successors(current_chord))
        if not successors:
            return current_chord

        weights = [
            self.transition_graph[current_chord][succ]["weight"]
            for succ in successors
        ]

        # Weighted random choice
        total_weight = sum(weights)
        if total_weight == 0:
            return random.choice(successors)

        rand_val = random.random() * total_weight
        cumulative = 0
        for successor, weight in zip(successors, weights):
            cumulative += weight
            if rand_val <= cumulative:
                return successor

        return successors[-1]

    def generate_from_tonnetz_walk(
        self,
        start: Chord,
        n_chords: int,
        operations: list[str] | None = None
    ) -> list[Chord]:
        """Generate progression via Neo-Riemannian operations on the Tonnetz."""
        if operations is None:
            # Use random operations weighted by musical naturalness
            operation_weights = {"P": 0.3, "R": 0.4, "L": 0.3}
            operations = [
                self._weighted_choice(operation_weights)
                for _ in range(n_chords - 1)
            ]

        try:
            return self.tonnetz.walk(start, operations)
        except ValueError:
            # Fallback to single operations if walk fails
            result = [start]
            current = start
            for op in operations:
                neighbors = self.tonnetz.neighbors(current)
                for op_name, neighbor in neighbors:
                    if op_name == op:
                        current = neighbor
                        result.append(current)
                        break
            return result

    def _weighted_choice(self, weights: dict[str, float]) -> str:
        """Make a weighted random choice."""
        items = list(weights.keys())
        weight_values = list(weights.values())
        total = sum(weight_values)

        rand_val = random.random() * total
        cumulative = 0
        for item, weight in zip(items, weight_values):
            cumulative += weight
            if rand_val <= cumulative:
                return item

        return items[-1]

    def generate_cadence(self, key: PitchClass, cadence_type: str = "authentic") -> list[Chord]:
        """Generate specific cadence patterns."""
        if cadence_type == "authentic":
            # V -> I
            dominant = Chord.major(key.transpose(7))
            tonic = Chord.major(key)
            return [dominant, tonic]
        elif cadence_type == "plagal":
            # IV -> I
            subdominant = Chord.major(key.transpose(5))
            tonic = Chord.major(key)
            return [subdominant, tonic]
        elif cadence_type == "deceptive":
            # V -> vi
            dominant = Chord.major(key.transpose(7))
            relative_minor = Chord.minor(key.transpose(9))
            return [dominant, relative_minor]
        elif cadence_type == "half":
            # ? -> V
            tonic = Chord.major(key)
            dominant = Chord.major(key.transpose(7))
            return [tonic, dominant]
        else:
            raise ValueError(f"Unknown cadence type: {cadence_type}")

    def analyze_progression(self, progression: list[ChordDuration], key: PitchClass) -> dict:
        """Analyze a chord progression."""
        analysis = {
            "total_duration": sum(cd.duration for cd in progression),
            "num_chords": len(progression),
            "key_center": key,
            "modulations": [],
            "cadences": [],
            "non_chord_tones": 0,
        }

        # Simple analysis - can be extended
        for i, chord_dur in enumerate(progression):
            # Check for cadential motion
            if i > 0:
                prev_chord = progression[i - 1].chord
                curr_chord = chord_dur.chord

                # Check for V-I motion
                dominant = Chord.major(key.transpose(7))
                tonic = Chord.major(key)

                if (prev_chord.pitch_classes == dominant.pitch_classes and
                    curr_chord.pitch_classes == tonic.pitch_classes):
                    analysis["cadences"].append(("authentic", i - 1))

        return analysis