"""Scales and modes as ordered pitch class sequences.

A Scale is defined by:
  - tonic: PitchClass
  - mode: name (major, minor, dorian, etc.)
  - intervals: tuple of ascending semitone offsets from the tonic

Every scale is derivable from its interval pattern; we keep the canonical
patterns as a class-level table so that ``Scale.major(C)`` and
``Scale.from_intervals(C, MAJOR_INTERVALS, "major")`` agree.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import ClassVar, Sequence

from .pitch import PitchClass, Pitch, Chord


# ----------------------------------------------------------------------- table
# Canonical interval patterns (semitones from tonic, ascending, including 0).
# A scale of length L has L distinct pitch classes; the octave is implicit.
SCALE_PATTERNS: dict[str, tuple[int, ...]] = {
    # diatonic (church modes)
    "major":           (0, 2, 4, 5, 7, 9, 11),
    "ionian":          (0, 2, 4, 5, 7, 9, 11),
    "minor":           (0, 2, 3, 5, 7, 8, 10),  # alias for natural_minor
    "natural_minor":   (0, 2, 3, 5, 7, 8, 10),
    "aeolian":         (0, 2, 3, 5, 7, 8, 10),
    "harmonic_minor":  (0, 2, 3, 5, 7, 8, 11),
    "melodic_minor":   (0, 2, 3, 5, 7, 9, 11),  # ascending form
    "dorian":          (0, 2, 3, 5, 7, 9, 10),
    "phrygian":        (0, 1, 3, 5, 7, 8, 10),
    "lydian":          (0, 2, 4, 6, 7, 9, 11),
    "mixolydian":      (0, 2, 4, 5, 7, 9, 10),
    "locrian":         (0, 1, 3, 5, 6, 8, 10),

    # symmetric
    "whole_tone":            (0, 2, 4, 6, 8, 10),
    "diminished_half_whole": (0, 1, 3, 4, 6, 7, 9, 10),
    "diminished_whole_half": (0, 2, 3, 5, 6, 8, 9, 11),
    "chromatic":             tuple(range(12)),

    # pentatonic / blues
    "pentatonic_major": (0, 2, 4, 7, 9),
    "pentatonic_minor": (0, 3, 5, 7, 10),
    "blues":            (0, 3, 5, 6, 7, 10),

    # exotic
    "hungarian_minor":  (0, 2, 3, 6, 7, 8, 11),
    "double_harmonic":  (0, 1, 4, 5, 7, 8, 11),  # "byzantine"
}


# Triad qualities for diatonic chords on each scale degree, indexed by the
# scale name. We compute them on the fly from the interval pattern but keep
# this table for verification in tests.
TRIAD_QUALITIES_MAJOR: tuple[str, ...] = (
    "major", "minor", "minor", "major", "major", "minor", "diminished"
)


@dataclass(frozen=True)
class Scale:
    """Ordered set of PitchClasses anchored on a tonic.

    The class is immutable. ``intervals`` is the canonical ascending interval
    pattern starting from 0; ``mode`` is a human-readable label.
    """

    tonic: PitchClass
    mode: str
    intervals: tuple[int, ...]

    KNOWN_MODES: ClassVar[tuple[str, ...]] = tuple(SCALE_PATTERNS.keys())

    # ---------------------------------------------------------- constructors
    @classmethod
    def from_intervals(
        cls,
        tonic: PitchClass,
        intervals: Sequence[int],
        mode: str = "custom",
    ) -> "Scale":
        ints = tuple(int(i) % 12 for i in intervals)
        if 0 not in ints:
            raise ValueError("Interval pattern must include 0 (the tonic)")
        if len(set(ints)) != len(ints):
            raise ValueError("Interval pattern must be unique mod 12")
        # Sort ascending and ensure starts at 0
        sorted_ints = tuple(sorted(set(ints)))
        return cls(tonic=tonic, mode=mode, intervals=sorted_ints)

    @classmethod
    def from_mode(cls, tonic: PitchClass, mode: str) -> "Scale":
        key = mode.lower().replace(" ", "_")
        if key not in SCALE_PATTERNS:
            raise ValueError(f"Unknown mode: {mode!r}")
        return cls(tonic=tonic, mode=key, intervals=SCALE_PATTERNS[key])

    # convenience constructors
    @classmethod
    def major(cls, tonic: PitchClass) -> "Scale":
        return cls.from_mode(tonic, "major")

    @classmethod
    def natural_minor(cls, tonic: PitchClass) -> "Scale":
        return cls.from_mode(tonic, "natural_minor")

    @classmethod
    def harmonic_minor(cls, tonic: PitchClass) -> "Scale":
        return cls.from_mode(tonic, "harmonic_minor")

    @classmethod
    def melodic_minor(cls, tonic: PitchClass) -> "Scale":
        return cls.from_mode(tonic, "melodic_minor")

    # --------------------------------------------------------------- protocol
    def __len__(self) -> int:
        return len(self.intervals)

    def __iter__(self):
        for i in self.intervals:
            yield self.tonic.transpose(i)

    def __contains__(self, item) -> bool:
        if isinstance(item, Pitch):
            return self.contains(item)
        if isinstance(item, PitchClass):
            return any(item.value == self.tonic.transpose(i).value for i in self.intervals)
        return False

    # ------------------------------------------------------------- accessors
    def degree(self, n: int) -> PitchClass:
        """Return the pitch class on scale degree n (1-indexed).

        n is taken modulo the scale length, so degree(8) == degree(1).
        """
        if n < 1:
            raise ValueError("Scale degree is 1-indexed")
        idx = (n - 1) % len(self.intervals)
        return self.tonic.transpose(self.intervals[idx])

    def pitch_classes(self) -> tuple[PitchClass, ...]:
        return tuple(self.tonic.transpose(i) for i in self.intervals)

    def interval_pattern(self) -> tuple[int, ...]:
        """Step intervals between adjacent degrees (and wrap back to tonic).

        For C major returns (2, 2, 1, 2, 2, 2, 1).
        """
        steps: list[int] = []
        for i in range(len(self.intervals)):
            cur = self.intervals[i]
            nxt = self.intervals[(i + 1) % len(self.intervals)]
            step = (nxt - cur) % 12
            steps.append(step)
        return tuple(steps)

    def contains(self, pitch: Pitch | PitchClass) -> bool:
        """Whether the pitch (or pitch class) is in this scale."""
        pc = pitch.pitch_class if isinstance(pitch, Pitch) else pitch
        offset = (pc.value - self.tonic.value) % 12
        return offset in self.intervals

    # -------------------------------------------------------- transformations
    def transpose(self, semitones: int) -> "Scale":
        """Move the whole scale up by ``semitones`` (preserving mode)."""
        return Scale(
            tonic=self.tonic.transpose(semitones),
            mode=self.mode,
            intervals=self.intervals,
        )

    def parallel_mode(self, mode: str) -> "Scale":
        """Same tonic, different mode (e.g. C major -> C minor)."""
        return Scale.from_mode(self.tonic, mode)

    def relative_minor(self) -> "Scale":
        """Major key -> its relative natural minor (down a minor third)."""
        if self.mode not in ("major", "ionian"):
            raise ValueError("relative_minor() is defined for major scales")
        return Scale.from_mode(self.tonic.transpose(9), "natural_minor")

    def relative_major(self) -> "Scale":
        """Minor key -> its relative major (up a minor third)."""
        if self.mode not in ("natural_minor", "aeolian", "minor"):
            raise ValueError("relative_major() is defined for natural minor scales")
        return Scale.from_mode(self.tonic.transpose(3), "major")

    # ----------------------------------------------------------- harmony
    def diatonic_chord(self, degree: int, n_voices: int = 3) -> Chord:
        """Build a diatonic triad/seventh chord on ``degree`` (1-indexed).

        With n_voices=3 we get a triad (1-3-5 within the scale); n_voices=4
        adds the 7th. Stacking is done by skipping every other scale step,
        which is mode-aware (so ii in major comes out minor, viio in major
        comes out diminished, etc.).
        """
        if n_voices not in (3, 4):
            raise ValueError("n_voices must be 3 or 4")
        if degree < 1:
            raise ValueError("Scale degree is 1-indexed")
        offsets = [0, 2, 4] if n_voices == 3 else [0, 2, 4, 6]
        pcs: list[PitchClass] = []
        for off in offsets:
            pcs.append(self.degree(degree + off))
        return Chord(frozenset(pcs))

    def diatonic_chords(self, n_voices: int = 3) -> list[Chord]:
        """Triads (or seventh chords) on every scale degree."""
        return [self.diatonic_chord(d, n_voices) for d in range(1, len(self.intervals) + 1)]

    # ---------------------------------------------------------------- output
    def name(self) -> str:
        return f"{self.tonic.name()} {self.mode}"

    def __str__(self) -> str:
        return self.name()

    def to_dict(self) -> dict:
        return {
            "tonic": self.tonic.name(),
            "mode": self.mode,
            "intervals": list(self.intervals),
            "pitch_classes": [pc.name() for pc in self.pitch_classes()],
        }
