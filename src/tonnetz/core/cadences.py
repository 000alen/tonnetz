"""Cadence detection and generation.

A cadence is a harmonic punctuation: a 2- or 3-chord pattern that closes a
phrase. We classify the major Western tonal cadences and provide both:
  - ``detect``: scan a progression for cadential gestures.
  - ``generate``: build the canonical chord sequence for a given type.

The PAC vs IAC distinction depends on the soprano voice — we accept either a
list of ``Chord`` (treated as IAC unless explicit) or a list of ``Voicing``
(soprano = highest pitch).
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence

from .pitch import PitchClass, Pitch, Chord, Voicing


# ----------------------------------------------------------------- types
class CadenceType(Enum):
    PERFECT_AUTHENTIC = "perfect_authentic"
    IMPERFECT_AUTHENTIC = "imperfect_authentic"
    HALF = "half"
    PLAGAL = "plagal"
    DECEPTIVE = "deceptive"
    PHRYGIAN = "phrygian"


@dataclass(frozen=True)
class CadenceMatch:
    """A cadence found at a specific position."""
    position: int           # index of the FIRST chord of the cadence
    type: CadenceType
    detail: str = ""


# ----------------------------------------------------------------- helpers
def _is_major_triad(chord: Chord, root: PitchClass) -> bool:
    return chord.pitch_classes == Chord.major(root).pitch_classes


def _is_minor_triad(chord: Chord, root: PitchClass) -> bool:
    return chord.pitch_classes == Chord.minor(root).pitch_classes


def _is_dominant(chord: Chord, key: PitchClass) -> bool:
    """Is this chord built on scale degree 5 (V or V7)?"""
    fifth = key.transpose(7)
    return _is_major_triad(chord, fifth) or chord.pitch_classes == Chord.dominant_seventh(fifth).pitch_classes


def _is_tonic(chord: Chord, key: PitchClass, mode: str = "major") -> bool:
    if mode == "major":
        return _is_major_triad(chord, key)
    return _is_minor_triad(chord, key)


def _is_subdominant(chord: Chord, key: PitchClass, mode: str = "major") -> bool:
    iv = key.transpose(5)
    if mode == "major":
        return _is_major_triad(chord, iv)
    return _is_minor_triad(chord, iv)


def _is_submediant(chord: Chord, key: PitchClass, mode: str = "major") -> bool:
    vi = key.transpose(9 if mode == "major" else 8)
    if mode == "major":
        return _is_minor_triad(chord, vi)
    return _is_major_triad(chord, vi)


def _is_iv6_minor(chord: Chord, key: PitchClass) -> bool:
    """Detect iv6 in minor key (the Phrygian cadence's penultimate)."""
    # iv in minor key (e.g. A minor) is D minor: D F A.
    iv_root = key.transpose(5)
    return _is_minor_triad(chord, iv_root)


def _soprano_pc(item) -> PitchClass | None:
    if isinstance(item, Voicing):
        if not item.pitches:
            return None
        top = max(item.pitches, key=lambda p: p.midi_number())
        return top.pitch_class
    return None


def _chord_of(item) -> Chord:
    if isinstance(item, Voicing):
        return item.chord()
    return item


# ----------------------------------------------------------------- detection
def detect(
    progression: Sequence,
    key: PitchClass,
    mode: str = "major",
) -> list[CadenceMatch]:
    """Scan progression for cadential gestures.

    ``progression`` is a list of Chord or Voicing. Voicings allow the
    PAC vs IAC distinction (soprano on tonic).
    """
    out: list[CadenceMatch] = []
    chords = [_chord_of(c) for c in progression]

    for i in range(len(chords) - 1):
        a, b = chords[i], chords[i + 1]

        # Authentic: V(7) -> I
        if _is_dominant(a, key) and _is_tonic(b, key, mode):
            sop = _soprano_pc(progression[i + 1])
            if sop is not None and sop.value == key.value:
                out.append(CadenceMatch(i, CadenceType.PERFECT_AUTHENTIC,
                                        "V->I, soprano on tonic"))
            else:
                out.append(CadenceMatch(i, CadenceType.IMPERFECT_AUTHENTIC,
                                        "V->I, soprano not on tonic"))
            continue

        # Plagal: IV -> I
        if _is_subdominant(a, key, mode) and _is_tonic(b, key, mode):
            out.append(CadenceMatch(i, CadenceType.PLAGAL, "IV->I"))
            continue

        # Deceptive: V -> vi
        if _is_dominant(a, key) and _is_submediant(b, key, mode):
            out.append(CadenceMatch(i, CadenceType.DECEPTIVE, "V->vi"))
            continue

        # Phrygian: in minor key, iv6 -> V (any chord into V where prev is iv)
        if mode == "minor" and _is_iv6_minor(a, key) and _is_dominant(b, key):
            out.append(CadenceMatch(i, CadenceType.PHRYGIAN, "iv6->V (Phrygian)"))
            continue

        # Half: anything -> V (at the end of the progression, or before a rest)
        if _is_dominant(b, key) and not _is_dominant(a, key):
            # only flag at the end of the progression to avoid false positives
            if i + 1 == len(chords) - 1:
                out.append(CadenceMatch(i, CadenceType.HALF, "->V"))

    return out


# ----------------------------------------------------------------- generation
def generate(cadence: CadenceType, key: PitchClass, mode: str = "major") -> list[Chord]:
    """Generate the canonical chord sequence for a cadence.

    Returns the minimum number of chords needed to characterise the cadence:
      PAC/IAC      : [V, I]    (use ``cadential_64()`` for I64-V-I form)
      HALF         : [I, V]
      PLAGAL       : [IV, I]
      DECEPTIVE    : [V, vi]
      PHRYGIAN     : [iv6, V]  (only valid in minor)
    """
    fifth = key.transpose(7)
    fourth = key.transpose(5)
    if mode == "major":
        sixth = key.transpose(9)
        tonic_chord = Chord.major(key)
        sub_chord = Chord.major(fourth)
        sub_minor = Chord.minor(sixth)
    else:
        sixth = key.transpose(8)
        tonic_chord = Chord.minor(key)
        sub_chord = Chord.minor(fourth)
        sub_minor = Chord.major(sixth)

    dom_chord = Chord.major(fifth)

    if cadence in (CadenceType.PERFECT_AUTHENTIC, CadenceType.IMPERFECT_AUTHENTIC):
        return [dom_chord, tonic_chord]
    if cadence == CadenceType.HALF:
        return [tonic_chord, dom_chord]
    if cadence == CadenceType.PLAGAL:
        return [sub_chord, tonic_chord]
    if cadence == CadenceType.DECEPTIVE:
        return [dom_chord, sub_minor]
    if cadence == CadenceType.PHRYGIAN:
        if mode != "minor":
            raise ValueError("Phrygian cadence is defined only in minor mode")
        return [Chord.minor(fourth), dom_chord]
    raise ValueError(f"Unknown cadence type: {cadence}")


def cadential_64(key: PitchClass, mode: str = "major") -> list[Chord]:
    """Cadential 6-4 figure: I64 -> V -> I.

    The I64 is harmonically a dominant prefix (root in the bass = V, with the
    upper voices spelling tonic-and-third before resolving).
    Returns three Chord objects with no inversion specifier; voicing is the
    caller's responsibility.
    """
    if mode == "major":
        tonic = Chord.major(key)
    else:
        tonic = Chord.minor(key)
    fifth = key.transpose(7)
    dominant = Chord.major(fifth)
    return [tonic, dominant, tonic]
