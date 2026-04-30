"""Pitch algebra over Z/12Z."""

from __future__ import annotations
from dataclasses import dataclass
from typing import ClassVar
import math


@dataclass(frozen=True)
class PitchClass:
    """Element of Z/12Z. Immutable."""
    value: int  # 0-11 (C=0, C#=1, ..., B=11)

    # Class constants for note names
    CHROMATIC_NAMES: ClassVar[list[str]] = [
        "C", "C#", "D", "D#", "E", "F", "F#", "G", "G#", "A", "A#", "B"
    ]
    CHROMATIC_FLATS: ClassVar[list[str]] = [
        "C", "Db", "D", "Eb", "E", "F", "Gb", "G", "Ab", "A", "Bb", "B"
    ]

    def __post_init__(self):
        """Normalize value to 0-11."""
        object.__setattr__(self, 'value', self.value % 12)

    def transpose(self, interval: int) -> PitchClass:
        """Transpose by interval (semitones)."""
        return PitchClass((self.value + interval) % 12)

    def invert(self) -> PitchClass:
        """Invert around C (12 - value mod 12)."""
        return PitchClass((-self.value) % 12)

    def interval_to(self, other: PitchClass) -> int:
        """Ascending interval to other pitch class."""
        return (other.value - self.value) % 12

    def __add__(self, interval: int) -> PitchClass:
        return self.transpose(interval)

    def __sub__(self, other: PitchClass) -> int:
        return self.interval_to(other)

    def name(self, prefer_flat: bool = False) -> str:
        """Get note name."""
        names = self.CHROMATIC_FLATS if prefer_flat else self.CHROMATIC_NAMES
        return names[self.value]

    @classmethod
    def from_name(cls, name: str) -> PitchClass:
        """Create from note name (C, C#, Db, etc.)."""
        # Try exact match first
        for i, n in enumerate(cls.CHROMATIC_NAMES):
            if n == name:
                return cls(i)
        for i, n in enumerate(cls.CHROMATIC_FLATS):
            if n == name:
                return cls(i)

        # Try case-insensitive match
        name_upper = name.upper()
        for i, n in enumerate(cls.CHROMATIC_NAMES):
            if n.upper() == name_upper:
                return cls(i)
        for i, n in enumerate(cls.CHROMATIC_FLATS):
            if n.upper() == name_upper:
                return cls(i)

        raise ValueError(f"Unknown pitch class: {name}")


@dataclass(frozen=True)
class Pitch:
    """Absolute pitch = PitchClass + octave."""
    pitch_class: PitchClass
    octave: int  # Scientific pitch notation (middle C = C4)

    def midi_number(self) -> int:
        """MIDI note number (C4 = 60)."""
        return self.pitch_class.value + (self.octave + 1) * 12

    def frequency(self) -> float:
        """Frequency in Hz (A4 = 440Hz)."""
        # A4 (MIDI 69) = 440Hz
        midi = self.midi_number()
        return 440.0 * (2.0 ** ((midi - 69) / 12.0))

    def semitones_to(self, other: Pitch) -> int:
        """Directed interval in semitones."""
        return other.midi_number() - self.midi_number()

    def __add__(self, semitones: int) -> Pitch:
        """Transpose by semitones."""
        new_midi = self.midi_number() + semitones
        new_octave = (new_midi // 12) - 1
        new_pc = PitchClass(new_midi % 12)
        return Pitch(new_pc, new_octave)

    def __sub__(self, other: Pitch) -> int:
        return self.semitones_to(other)

    def name(self, prefer_flat: bool = False) -> str:
        """Full pitch name with octave."""
        return f"{self.pitch_class.name(prefer_flat)}{self.octave}"

    def __lt__(self, other: Pitch) -> bool:
        return self.midi_number() < other.midi_number()

    def __le__(self, other: Pitch) -> bool:
        return self.midi_number() <= other.midi_number()

    def __gt__(self, other: Pitch) -> bool:
        return self.midi_number() > other.midi_number()

    def __ge__(self, other: Pitch) -> bool:
        return self.midi_number() >= other.midi_number()

    def to_dict(self) -> dict:
        """Serialize to dict for JSON/LLM context."""
        return {
            "pitch_class": self.pitch_class.name(),
            "octave": self.octave,
            "midi": self.midi_number(),
            "name": self.name()
        }


@dataclass(frozen=True)
class Interval:
    """Directed interval in semitones."""
    semitones: int

    # Interval quality mappings
    INTERVAL_NAMES: ClassVar[dict[int, str]] = {
        0: "P1", 1: "m2", 2: "M2", 3: "m3", 4: "M3", 5: "P4",
        6: "A4", 7: "P5", 8: "m6", 9: "M6", 10: "m7", 11: "M7"
    }

    @property
    def quality(self) -> str:
        """Interval quality name (m2, M3, P5, etc.)."""
        normalized = self.semitones % 12
        return self.INTERVAL_NAMES.get(normalized, f"?{normalized}")


@dataclass(frozen=True)
class Chord:
    """Unordered set of PitchClasses (abstract harmony)."""
    pitch_classes: frozenset[PitchClass]

    def __post_init__(self):
        """Ensure we have a frozenset."""
        if not isinstance(self.pitch_classes, frozenset):
            object.__setattr__(self, 'pitch_classes', frozenset(self.pitch_classes))

    @classmethod
    def from_intervals(cls, root: PitchClass, intervals: list[int]) -> Chord:
        """Build chord from root + interval list."""
        pcs = {root}
        for interval in intervals:
            pcs.add(root.transpose(interval))
        return cls(frozenset(pcs))

    @classmethod
    def major(cls, root: PitchClass) -> Chord:
        """Major triad."""
        return cls.from_intervals(root, [0, 4, 7])

    @classmethod
    def minor(cls, root: PitchClass) -> Chord:
        """Minor triad."""
        return cls.from_intervals(root, [0, 3, 7])

    @classmethod
    def diminished(cls, root: PitchClass) -> Chord:
        """Diminished triad."""
        return cls.from_intervals(root, [0, 3, 6])

    @classmethod
    def augmented(cls, root: PitchClass) -> Chord:
        """Augmented triad."""
        return cls.from_intervals(root, [0, 4, 8])

    @classmethod
    def dominant_seventh(cls, root: PitchClass) -> Chord:
        """Dominant seventh chord."""
        return cls.from_intervals(root, [0, 4, 7, 10])

    @classmethod
    def minor_seventh(cls, root: PitchClass) -> Chord:
        """Minor seventh chord."""
        return cls.from_intervals(root, [0, 3, 7, 10])

    @classmethod
    def major_seventh(cls, root: PitchClass) -> Chord:
        """Major seventh chord."""
        return cls.from_intervals(root, [0, 4, 7, 11])

    @classmethod
    def from_roman(cls, numeral: str, key: PitchClass) -> Chord:
        """Build chord from Roman numeral analysis."""
        # Basic Roman numeral parsing - extend as needed
        numeral = numeral.strip()

        # Parse degree
        if numeral.lower().startswith('i'):
            degree = 0 if len(numeral) == 1 or numeral[1] not in 'ivx' else None
        elif numeral.lower().startswith('ii'):
            degree = 2
        elif numeral.lower().startswith('iii'):
            degree = 4
        elif numeral.lower().startswith('iv'):
            degree = 5
        elif numeral.lower().startswith('v'):
            degree = 7 if len(numeral) == 1 or numeral[1] not in 'i' else None
        elif numeral.lower().startswith('vi'):
            degree = 9
        elif numeral.lower().startswith('vii'):
            degree = 11
        else:
            raise ValueError(f"Cannot parse Roman numeral: {numeral}")

        root = key.transpose(degree)

        # Major vs minor based on case
        if numeral[0].isupper():
            return cls.major(root)
        else:
            return cls.minor(root)

    def inversion(self, n: int) -> tuple[PitchClass, ...]:
        """Get nth inversion as ordered tuple."""
        sorted_pcs = sorted(self.pitch_classes, key=lambda pc: pc.value)
        return tuple(sorted_pcs[n:] + sorted_pcs[:n])

    def is_subset_of(self, other: Chord) -> bool:
        """Check if this chord is a subset of another."""
        return self.pitch_classes.issubset(other.pitch_classes)

    def root(self) -> PitchClass:
        """Guess the root based on chord quality and intervals."""
        if len(self.pitch_classes) == 3:
            # Try all possible roots to find the one that forms a root-position triad
            for pc in self.pitch_classes:
                pcs_from_root = sorted(self.pitch_classes, key=lambda p: (p.value - pc.value) % 12)
                intervals = [
                    (pcs_from_root[1].value - pcs_from_root[0].value) % 12,
                    (pcs_from_root[2].value - pcs_from_root[0].value) % 12
                ]

                if intervals == [4, 7] or intervals == [3, 7] or intervals == [3, 6] or intervals == [4, 8]:
                    return pc  # This is the root

        # Fallback to lowest pitch class
        return min(self.pitch_classes, key=lambda pc: pc.value)

    def quality(self) -> str:
        """Guess chord quality."""
        if len(self.pitch_classes) == 3:
            # Try all possible roots to identify chord type
            for root in self.pitch_classes:
                pcs_from_root = sorted(self.pitch_classes, key=lambda pc: (pc.value - root.value) % 12)
                intervals = [
                    (pcs_from_root[1].value - pcs_from_root[0].value) % 12,
                    (pcs_from_root[2].value - pcs_from_root[0].value) % 12
                ]

                if intervals == [4, 7]:  # Major third and perfect fifth
                    return "major"
                elif intervals == [3, 7]:  # Minor third and perfect fifth
                    return "minor"
                elif intervals == [3, 6]:  # Minor third and tritone
                    return "diminished"
                elif intervals == [4, 8]:  # Major third and augmented fifth
                    return "augmented"
        return "unknown"


@dataclass(frozen=True)
class Voicing:
    """Ordered assignment of Chord to specific Pitches."""
    pitches: tuple[Pitch, ...]

    def __post_init__(self):
        """Ensure we have a tuple."""
        if not isinstance(self.pitches, tuple):
            object.__setattr__(self, 'pitches', tuple(self.pitches))

    def total_movement_to(self, other: Voicing) -> int:
        """Sum of semitone distances between corresponding voices."""
        if len(self.pitches) != len(other.pitches):
            raise ValueError("Voicings must have same number of voices")
        return sum(abs(p1.semitones_to(p2)) for p1, p2 in zip(self.pitches, other.pitches))

    def smooth_movement_to(self, other: Voicing) -> int:
        """Maximum single voice distance."""
        if len(self.pitches) != len(other.pitches):
            raise ValueError("Voicings must have same number of voices")
        return max(abs(p1.semitones_to(p2)) for p1, p2 in zip(self.pitches, other.pitches))

    def chord(self) -> Chord:
        """Extract the underlying chord."""
        return Chord(frozenset(p.pitch_class for p in self.pitches))

    def range_span(self) -> int:
        """Total range in semitones from lowest to highest voice."""
        if not self.pitches:
            return 0
        lowest = min(self.pitches, key=lambda p: p.midi_number())
        highest = max(self.pitches, key=lambda p: p.midi_number())
        return highest.semitones_to(lowest)