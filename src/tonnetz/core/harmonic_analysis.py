"""Roman numeral and functional analysis.

Given a key and a sequence of chords, label each chord with:
  - a Roman-numeral string (I, ii, V7, viio, V7/V, bII, +6, etc.)
  - a *function* in {T, PD, D} (tonic, predominant, dominant)
  - flags for borrowed (modal mixture), Neapolitan, augmented-6th, secondary
    dominants, etc.

Reduction collapses the analysis to a T-PD-D-T skeleton: a sequence of
function symbols where each cadential gesture becomes a closing T.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from enum import Enum
from typing import Optional, Sequence

from .pitch import PitchClass, Chord
from .scales import Scale
from .modulation import Key
from .chord_extensions import ExtendedChord


# ----------------------------------------------------------------- function
class Function(Enum):
    TONIC = "T"
    PREDOMINANT = "PD"
    DOMINANT = "D"
    OTHER = "?"


# ----------------------------------------------------------------- analysis
@dataclass(frozen=True)
class RomanAnalysis:
    """One chord, analysed in a key context."""
    chord: Chord
    numeral: str                   # e.g. "I", "ii", "V7", "viio", "V/V", "bII", "It+6"
    function: Function
    is_borrowed: bool = False      # from parallel mode
    is_secondary: bool = False     # secondary dominant or leading-tone
    is_neapolitan: bool = False
    is_augmented_sixth: bool = False
    quality: str = "major"         # major/minor/diminished/augmented/dom7/half_dim/etc

    def __str__(self) -> str:
        return self.numeral


# ----------------------------------------------------------------- helpers
DEGREE_LABELS_MAJOR: tuple[str, ...] = (
    "I", "ii", "iii", "IV", "V", "vi", "vii"
)
DEGREE_LABELS_MINOR: tuple[str, ...] = (
    "i", "ii", "III", "iv", "v", "VI", "VII"
)


def _identify_triad(chord: Chord) -> tuple[Optional[PitchClass], Optional[str]]:
    """Return (root, quality) if chord is a triad/seventh; else (None, None).

    Quality is one of "major", "minor", "diminished", "augmented",
    "dom7", "maj7", "min7", "halfdim7", "fullydim7", or "unknown".
    """
    pcs = chord.pitch_classes
    n = len(pcs)
    for root in pcs:
        offsets = sorted({(pc.value - root.value) % 12 for pc in pcs})
        if offsets == [0, 4, 7]:
            return root, "major"
        if offsets == [0, 3, 7]:
            return root, "minor"
        if offsets == [0, 3, 6]:
            return root, "diminished"
        if offsets == [0, 4, 8]:
            return root, "augmented"
        if offsets == [0, 4, 7, 10]:
            return root, "dom7"
        if offsets == [0, 4, 7, 11]:
            return root, "maj7"
        if offsets == [0, 3, 7, 10]:
            return root, "min7"
        if offsets == [0, 3, 6, 10]:
            return root, "halfdim7"
        if offsets == [0, 3, 6, 9]:
            return root, "fullydim7"
    return None, None


def _augmented_sixth_kind(chord: Chord, key: Key) -> Optional[str]:
    """Return It/Fr/Ger if chord is an aug-6th in this key, else None."""
    b6 = key.tonic.transpose(8)
    pcs = {(pc.value - b6.value) % 12 for pc in chord.pitch_classes}
    if pcs == {0, 4, 10}:
        return "It"
    if pcs == {0, 4, 6, 10}:
        return "Fr"
    if pcs == {0, 4, 7, 10}:
        return "Ger"
    return None


def _is_neapolitan(chord: Chord, key: Key) -> bool:
    bii = key.tonic.transpose(1)
    return chord.pitch_classes == Chord.major(bii).pitch_classes


def _function_for_degree(degree: int, mode: str) -> Function:
    """Map a scale-degree (1..7) to its function in tonal music.

    The standard mapping (see Riemann/Krumhansl) groups:
      I (i)  vi (VI)             -> T
      ii    IV (iv)              -> PD
      V (v) vii° (VII°)          -> D
      iii   (the "weak tonic")   -> T (via Riemann; some theorists put it in D)
    """
    if degree in (1, 6):
        return Function.TONIC
    if degree == 3:
        return Function.TONIC
    if degree in (2, 4):
        return Function.PREDOMINANT
    if degree in (5, 7):
        return Function.DOMINANT
    return Function.OTHER


# ----------------------------------------------------------------- main API
def analyze_chord(chord: Chord, key: Key) -> RomanAnalysis:
    """Analyse a single chord in a key context."""
    # 1) augmented sixths
    aug6 = _augmented_sixth_kind(chord, key)
    if aug6 is not None:
        return RomanAnalysis(
            chord=chord, numeral=f"{aug6}+6", function=Function.PREDOMINANT,
            is_augmented_sixth=True, quality="aug6",
        )

    # 2) Neapolitan
    if _is_neapolitan(chord, key):
        return RomanAnalysis(
            chord=chord, numeral="bII", function=Function.PREDOMINANT,
            is_neapolitan=True, quality="major",
        )

    root, quality = _identify_triad(chord)
    if root is None:
        return RomanAnalysis(chord=chord, numeral="?", function=Function.OTHER)

    # offset from key tonic
    off = (root.value - key.tonic.value) % 12

    # First: try the diatonic interpretation. We only want to invoke
    # "secondary dominant" when the chord isn't already a normal diatonic
    # chord with the right quality.
    diatonic_offsets = list(key.scale().intervals)
    diatonic_chords = key.scale().diatonic_chords(3)

    diatonic_match = (
        off in diatonic_offsets
        and chord.pitch_classes == diatonic_chords[diatonic_offsets.index(off)].pitch_classes
    )
    # also consider 7th-chord matches: if the chord is a 7th and its triad
    # part matches a diatonic triad on the same root, treat as diatonic.
    if not diatonic_match and len(chord.pitch_classes) == 4 and off in diatonic_offsets:
        triad_pcs = {root.transpose(i) for i in (0, 4, 7) if quality in ("dom7", "maj7")}
        if quality == "min7":
            triad_pcs = {root.transpose(i) for i in (0, 3, 7)}
        elif quality == "halfdim7" or quality == "fullydim7":
            triad_pcs = {root.transpose(i) for i in (0, 3, 6)}
        diatonic_triad_pcs = diatonic_chords[diatonic_offsets.index(off)].pitch_classes
        if triad_pcs == set(diatonic_triad_pcs):
            diatonic_match = True

    # 3) Secondary dominant — only if NOT a clean diatonic chord.
    if not diatonic_match and quality in ("major", "dom7"):
        target = root.transpose(-7)
        target_off = (target.value - key.tonic.value) % 12
        if off != 7 and target_off in diatonic_offsets and target_off != 0:
            target_label = _diatonic_label(target_off, key)
            ext = "7" if quality == "dom7" else ""
            return RomanAnalysis(
                chord=chord, numeral=f"V{ext}/{target_label}",
                function=Function.DOMINANT, is_secondary=True,
                quality=quality,
            )

    # 4) viio7/x — leading-tone diminished of x — only if NOT diatonic vii.
    if not diatonic_match and quality in ("diminished", "halfdim7", "fullydim7"):
        target = root.transpose(1)
        target_off = (target.value - key.tonic.value) % 12
        if target_off in diatonic_offsets and target_off != 0 and off != 11:
            target_label = _diatonic_label(target_off, key)
            return RomanAnalysis(
                chord=chord,
                numeral=f"vii°/{target_label}",
                function=Function.DOMINANT,
                is_secondary=True,
                quality=quality,
            )

    # 5) diatonic numeral
    if off in diatonic_offsets:
        idx = diatonic_offsets.index(off)
        labels = DEGREE_LABELS_MAJOR if key.mode in ("major", "ionian") else DEGREE_LABELS_MINOR
        base = labels[idx]
        # adjust case based on actual quality
        if quality == "major" and base != base.upper():
            base = base.upper()
        elif quality == "minor" and base == base.upper():
            base = base.lower()
        elif quality == "diminished":
            base = base.lower() + "°"
        elif quality == "augmented":
            base = base.upper() + "+"
        # 7th decoration
        if quality == "dom7":
            base = base + "7"
        elif quality == "maj7":
            base = base + "M7"
        elif quality == "min7":
            base = base + "7"
        elif quality == "halfdim7":
            base = base + "ø7"
        elif quality == "fullydim7":
            base = base + "°7"
        return RomanAnalysis(
            chord=chord, numeral=base,
            function=_function_for_degree(idx + 1, key.mode),
            quality=quality,
        )

    # 6) borrowed chord: chord root is in the parallel mode
    parallel_mode = "natural_minor" if key.mode in ("major", "ionian") else "major"
    parallel = Scale.from_mode(key.tonic, parallel_mode)
    if off in parallel.intervals:
        idx = list(parallel.intervals).index(off)
        labels = DEGREE_LABELS_MINOR if parallel_mode == "natural_minor" else DEGREE_LABELS_MAJOR
        base = "b" + labels[idx].upper()
        return RomanAnalysis(
            chord=chord, numeral=base, function=Function.OTHER,
            is_borrowed=True, quality=quality,
        )

    # 7) fallback
    return RomanAnalysis(chord=chord, numeral=f"?{root.name()}{quality}",
                         function=Function.OTHER, quality=quality or "unknown")


def _diatonic_label(offset: int, key: Key) -> str:
    """Return the Roman-numeral label of the diatonic degree at ``offset``."""
    diatonic_offsets = list(key.scale().intervals)
    if offset not in diatonic_offsets:
        return "?"
    idx = diatonic_offsets.index(offset)
    labels = DEGREE_LABELS_MAJOR if key.mode in ("major", "ionian") else DEGREE_LABELS_MINOR
    return labels[idx]


def analyze_progression(chords: Sequence[Chord], key: Key) -> list[RomanAnalysis]:
    """Apply ``analyze_chord`` to each chord in turn."""
    return [analyze_chord(c, key) for c in chords]


def reduction(analyses: Sequence[RomanAnalysis]) -> list[Function]:
    """Collapse adjacent same-function chords into a T-PD-D-T skeleton."""
    out: list[Function] = []
    for a in analyses:
        if out and out[-1] == a.function:
            continue
        out.append(a.function)
    return out
