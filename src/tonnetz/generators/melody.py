"""Melody generation over harmonic progressions."""

from __future__ import annotations
from typing import ClassVar
import random
import math
from dataclasses import dataclass

from ..core.pitch import Pitch, PitchClass, Chord
from ..core.form import FormSection
from ..generators.harmony import ChordDuration


@dataclass
class MelodyNote:
    """A melody note with pitch and duration."""
    pitch: Pitch
    duration: float  # Duration in beats
    articulation: str = "normal"  # "normal", "staccato", "legato", "accent"

    def __str__(self) -> str:
        return f"{self.pitch.name()} ({self.duration} beats)"


class MelodyGenerator:
    """Generate melodies over harmonic progressions.

    Hybrid: algorithmic contour + rhythm generation with chord tone emphasis.
    """

    # Contour shapes for different characters
    CONTOUR_SHAPES: ClassVar[dict[str, list[str]]] = {
        "lyrical": ["arch", "descending", "wave"],
        "dramatic": ["ascending", "leap", "arch"],
        "playful": ["zigzag", "bounce", "wave"],
        "peaceful": ["descending", "gentle_arch", "plateau"],
        "heroic": ["ascending", "arch", "leap"],
    }

    # Rhythm patterns for different meters and characters
    RHYTHM_PATTERNS: ClassVar[dict[str, list[list[float]]]] = {
        "lyrical": [
            [1.0, 1.0, 2.0],  # Quarter, quarter, half
            [2.0, 1.0, 1.0],  # Half, quarter, quarter
            [0.5, 0.5, 1.0, 2.0],  # Two eighths, quarter, half
        ],
        "dramatic": [
            [4.0],  # Whole note
            [1.0, 1.0, 1.0, 1.0],  # Four quarters
            [2.0, 2.0],  # Two halves
        ],
        "playful": [
            [0.5, 0.5, 0.5, 0.5, 1.0, 1.0],  # Four eighths, two quarters
            [1.0, 0.5, 0.5, 1.0, 1.0],  # Quarter, two eighths, two quarters
            [0.25, 0.25, 0.5, 1.0, 2.0],  # Sixteenths to half
        ],
    }

    def __init__(self, seed: int | None = None):
        """Initialize melody generator."""
        if seed is not None:
            random.seed(seed)

    def generate_contour(
        self,
        section: FormSection,
        progression: list[ChordDuration]
    ) -> list[int]:
        """Generate abstract melodic contour (intervals, no specific pitches yet)."""
        total_beats = sum(cd.duration for cd in progression)

        # Choose contour shape based on character
        shapes = self.CONTOUR_SHAPES.get(section.character, ["arch"])
        shape = random.choice(shapes)

        # Generate basic contour points
        num_points = max(4, total_beats // 2)
        contour = self._generate_shape(shape, num_points)

        # Scale contour based on character intensity
        intensity = self._get_character_intensity(section.character)
        scaled_contour = [int(point * intensity) for point in contour]

        return scaled_contour

    def _generate_shape(self, shape: str, length: int) -> list[float]:
        """Generate a contour shape."""
        if shape == "arch":
            return self._arch_contour(length)
        elif shape == "ascending":
            return self._ascending_contour(length)
        elif shape == "descending":
            return self._descending_contour(length)
        elif shape == "wave":
            return self._wave_contour(length)
        elif shape == "zigzag":
            return self._zigzag_contour(length)
        elif shape == "leap":
            return self._leap_contour(length)
        elif shape == "bounce":
            return self._bounce_contour(length)
        elif shape == "gentle_arch":
            return self._gentle_arch_contour(length)
        elif shape == "plateau":
            return self._plateau_contour(length)
        else:
            return self._arch_contour(length)

    def _arch_contour(self, length: int) -> list[float]:
        """Generate arch-shaped contour (low-high-low)."""
        contour = []
        peak = length // 2
        max_height = 12  # Octave

        for i in range(length):
            if i <= peak:
                height = (i / peak) * max_height
            else:
                height = ((length - 1 - i) / (length - 1 - peak)) * max_height
            contour.append(height)

        return contour

    def _ascending_contour(self, length: int) -> list[float]:
        """Generate ascending contour."""
        max_height = 10
        return [i * max_height / (length - 1) for i in range(length)]

    def _descending_contour(self, length: int) -> list[float]:
        """Generate descending contour."""
        max_height = 10
        return [max_height - i * max_height / (length - 1) for i in range(length)]

    def _wave_contour(self, length: int) -> list[float]:
        """Generate wave-like contour."""
        amplitude = 6
        frequency = 2 * math.pi / length
        return [amplitude * (1 + math.sin(i * frequency)) for i in range(length)]

    def _zigzag_contour(self, length: int) -> list[float]:
        """Generate zigzag contour."""
        amplitude = 4
        return [amplitude * (1 if i % 2 == 0 else -1) for i in range(length)]

    def _leap_contour(self, length: int) -> list[float]:
        """Generate contour with dramatic leaps."""
        contour = [0]
        current = 0

        for i in range(1, length):
            leap = random.choice([-7, -5, 5, 7, 8, -8])  # Perfect fourths, fifths, octaves
            current += leap
            contour.append(current)

        return contour

    def _bounce_contour(self, length: int) -> list[float]:
        """Generate bouncing contour."""
        contour = [0]
        direction = 1
        amplitude = 3

        for i in range(1, length):
            step = direction * amplitude
            contour.append(contour[-1] + step)
            direction *= -1  # Bounce
            amplitude *= 0.9  # Decay

        return contour

    def _gentle_arch_contour(self, length: int) -> list[float]:
        """Generate gentle arch contour."""
        contour = self._arch_contour(length)
        return [c * 0.5 for c in contour]  # Half the height

    def _plateau_contour(self, length: int) -> list[float]:
        """Generate plateau contour (mostly flat with small variations)."""
        base_height = 5
        return [base_height + random.uniform(-1, 1) for _ in range(length)]

    def _get_character_intensity(self, character: str) -> float:
        """Get intensity multiplier for character."""
        intensity_map = {
            "lyrical": 0.8,
            "dramatic": 1.5,
            "playful": 1.0,
            "peaceful": 0.6,
            "heroic": 1.3,
            "mysterious": 0.7,
            "energetic": 1.2,
        }
        return intensity_map.get(character, 1.0)

    def realize_melody(
        self,
        contour: list[int],
        progression: list[ChordDuration],
        range_pitch: tuple[Pitch, Pitch]
    ) -> list[Pitch]:
        """Map contour to specific pitches that fit the harmony."""
        melody = []
        contour_idx = 0
        range_low, range_high = range_pitch

        for chord_dur in progression:
            chord = chord_dur.chord

            # Get available chord tones
            chord_tones = self._get_chord_tones_in_range(chord, range_low, range_high)

            if contour_idx < len(contour):
                target_interval = contour[contour_idx]
                pitch = self._choose_pitch_for_interval(
                    target_interval, chord_tones, melody[-1] if melody else None
                )
                melody.append(pitch)
                contour_idx += 1

        return melody

    def _get_chord_tones_in_range(self, chord: Chord, low: Pitch, high: Pitch) -> list[Pitch]:
        """Get all chord tones within the specified range."""
        chord_tones = []

        for octave in range(low.octave - 1, high.octave + 2):
            for pc in chord.pitch_classes:
                pitch = Pitch(pc, octave)
                if low.midi_number() <= pitch.midi_number() <= high.midi_number():
                    chord_tones.append(pitch)

        return sorted(chord_tones, key=lambda p: p.midi_number())

    def _choose_pitch_for_interval(
        self,
        target_interval: int,
        available_pitches: list[Pitch],
        last_pitch: Pitch | None
    ) -> Pitch:
        """Choose the best pitch for a target interval."""
        if not available_pitches:
            return Pitch(PitchClass(0), 4)  # Default to middle C

        if last_pitch is None:
            # First note - choose something in the middle of available pitches
            return available_pitches[len(available_pitches) // 2]

        # Find the pitch that best matches the target interval
        target_midi = last_pitch.midi_number() + target_interval
        best_pitch = available_pitches[0]
        best_distance = abs(target_midi - best_pitch.midi_number())

        for pitch in available_pitches:
            distance = abs(target_midi - pitch.midi_number())
            if distance < best_distance:
                best_distance = distance
                best_pitch = pitch

        return best_pitch

    def add_rhythm(
        self,
        pitches: list[Pitch],
        section: FormSection
    ) -> list[MelodyNote]:
        """Assign durations and create melody notes."""
        if not pitches:
            return []

        # Choose rhythm pattern based on character
        patterns = self.RHYTHM_PATTERNS.get(section.character, [[1.0] * len(pitches)])
        pattern = random.choice(patterns)

        melody = []
        pattern_idx = 0

        for pitch in pitches:
            duration = pattern[pattern_idx % len(pattern)]

            # Add some rhythmic variation
            if random.random() < 0.2:  # 20% chance of variation
                duration *= random.choice([0.5, 1.5, 2.0])

            # Choose articulation based on character
            articulation = self._choose_articulation(section.character)

            melody.append(MelodyNote(pitch, duration, articulation))
            pattern_idx += 1

        return melody

    def _choose_articulation(self, character: str) -> str:
        """Choose articulation based on character."""
        articulation_weights = {
            "lyrical": {"normal": 0.6, "legato": 0.4},
            "dramatic": {"normal": 0.4, "accent": 0.4, "legato": 0.2},
            "playful": {"normal": 0.4, "staccato": 0.4, "accent": 0.2},
            "peaceful": {"normal": 0.3, "legato": 0.7},
            "heroic": {"normal": 0.3, "accent": 0.5, "legato": 0.2},
        }

        weights = articulation_weights.get(character, {"normal": 1.0})
        return self._weighted_choice(weights)

    def _weighted_choice(self, weights: dict[str, float]) -> str:
        """Make a weighted random choice."""
        items = list(weights.keys())
        weight_values = list(weights.values())
        total = sum(weight_values)

        if total == 0:
            return items[0]

        rand_val = random.random() * total
        cumulative = 0

        for item, weight in zip(items, weight_values):
            cumulative += weight
            if rand_val <= cumulative:
                return item

        return items[-1]

    def add_passing_tones(self, melody: list[MelodyNote], chord_progression: list[ChordDuration]) -> list[MelodyNote]:
        """Add passing tones and neighbor tones for more sophisticated melody."""
        if len(melody) < 2:
            return melody

        enhanced = []

        for i, note in enumerate(melody):
            enhanced.append(note)

            # 30% chance to add a passing tone before the next note
            if i < len(melody) - 1 and random.random() < 0.3:
                current_pitch = note.pitch
                next_pitch = melody[i + 1].pitch

                interval = next_pitch.midi_number() - current_pitch.midi_number()

                # Add passing tone for intervals larger than a major second
                if abs(interval) > 2:
                    passing_midi = current_pitch.midi_number() + (1 if interval > 0 else -1)
                    passing_pc = PitchClass(passing_midi % 12)
                    passing_octave = passing_midi // 12 - 1
                    passing_pitch = Pitch(passing_pc, passing_octave)

                    # Use half the duration of the original note
                    passing_duration = note.duration * 0.5
                    note.duration *= 0.5  # Shorten original note

                    passing_note = MelodyNote(passing_pitch, passing_duration, "staccato")
                    enhanced.append(passing_note)

        return enhanced

    def generate_complete_melody(
        self,
        section: FormSection,
        progression: list[ChordDuration],
        range_pitch: tuple[Pitch, Pitch]
    ) -> list[MelodyNote]:
        """Generate a complete melody with contour, pitches, and rhythm."""
        # Generate contour
        contour = self.generate_contour(section, progression)

        # Realize pitches
        pitches = self.realize_melody(contour, progression, range_pitch)

        # Add rhythm
        melody = self.add_rhythm(pitches, section)

        # Add passing tones
        melody = self.add_passing_tones(melody, progression)

        return melody