"""Motif transformations as group operations on pitch sequences.

A Motif is a sequence of (interval_from_root, duration, articulation) tuples.
Intervals are signed semitone offsets from a (chord/scale) root.
"""

from __future__ import annotations
from dataclasses import dataclass, field, replace
from typing import Iterable, List, Sequence

from .pitch import Pitch, PitchClass, Chord


@dataclass(frozen=True)
class MotifNote:
    """One element of a motif."""
    interval: int            # signed semitones from the motif root
    duration: float          # beats
    articulation: str = "normal"

    def with_(self, **kw) -> "MotifNote":
        return replace(self, **kw)


@dataclass(frozen=True)
class Motif:
    """Ordered, transposable, transformable pitch sequence."""
    notes: tuple[MotifNote, ...]

    @classmethod
    def from_intervals(
        cls,
        intervals: Sequence[int],
        duration: float = 1.0,
        articulation: str = "normal",
    ) -> "Motif":
        return cls(tuple(
            MotifNote(int(i), float(duration), articulation) for i in intervals
        ))

    @classmethod
    def from_tuples(cls, items: Iterable[tuple]) -> "Motif":
        out: list[MotifNote] = []
        for item in items:
            if len(item) == 2:
                out.append(MotifNote(int(item[0]), float(item[1])))
            elif len(item) >= 3:
                out.append(MotifNote(int(item[0]), float(item[1]), str(item[2])))
        return cls(tuple(out))

    # ------------------------------------------------------------ properties
    def __len__(self) -> int:
        return len(self.notes)

    def total_duration(self) -> float:
        return sum(n.duration for n in self.notes)

    def intervals(self) -> tuple[int, ...]:
        return tuple(n.interval for n in self.notes)

    def durations(self) -> tuple[float, ...]:
        return tuple(n.duration for n in self.notes)

    # ------------------------------------------------------- group operations
    def transpose(self, interval: int) -> "Motif":
        """Add a constant semitone offset to every note."""
        return Motif(tuple(n.with_(interval=n.interval + interval) for n in self.notes))

    def invert(self, axis: int | None = None) -> "Motif":
        """Mirror intervals around an axis (default = first interval)."""
        if not self.notes:
            return self
        a = self.notes[0].interval if axis is None else axis
        return Motif(tuple(
            n.with_(interval=2 * a - n.interval) for n in self.notes
        ))

    def retrograde(self) -> "Motif":
        """Reverse the order of notes (intervals + durations together)."""
        return Motif(tuple(reversed(self.notes)))

    def augment(self, factor: float) -> "Motif":
        """Multiply every duration by `factor` (factor > 1 makes longer)."""
        if factor <= 0:
            raise ValueError("augmentation factor must be positive")
        return Motif(tuple(n.with_(duration=n.duration * factor) for n in self.notes))

    def diminish(self, factor: float) -> "Motif":
        """Divide every duration by `factor` (factor > 1 makes shorter)."""
        if factor <= 0:
            raise ValueError("diminution factor must be positive")
        return Motif(tuple(n.with_(duration=n.duration / factor) for n in self.notes))

    def retrograde_inversion(self, axis: int | None = None) -> "Motif":
        """Combination of retrograde and inversion (the RI operation)."""
        return self.invert(axis).retrograde()

    # ----------------------------------------------------- realisation helpers
    def realize_at(self, root: Pitch) -> list[Pitch]:
        """Return absolute pitches assuming `root` corresponds to interval=0."""
        out: list[Pitch] = []
        for n in self.notes:
            out.append(root + n.interval)
        return out

    def sequence(
        self,
        progression: Sequence[Chord],
        base_octave: int = 4,
    ) -> list["RealizedMotif"]:
        """Transpose this motif through each chord root in `progression`.

        Each instance keeps the same intervals/durations; the root pitch is
        the chord's root in `base_octave`.
        """
        instances: list[RealizedMotif] = []
        for chord in progression:
            root_pc = chord.root() if hasattr(chord, "root") else None
            if root_pc is None:
                root_pc = next(iter(chord.pitch_classes))
            root = Pitch(root_pc, base_octave)
            instances.append(RealizedMotif(motif=self, root=root))
        return instances


@dataclass(frozen=True)
class RealizedMotif:
    """A motif anchored at a concrete root pitch."""
    motif: Motif
    root: Pitch

    def pitches(self) -> list[Pitch]:
        return self.motif.realize_at(self.root)

    def notes(self) -> list[tuple[Pitch, float, str]]:
        out = []
        pitches = self.pitches()
        for p, n in zip(pitches, self.motif.notes):
            out.append((p, n.duration, n.articulation))
        return out
