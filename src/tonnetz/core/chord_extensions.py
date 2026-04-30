"""Extended and altered chords.

The base ``Chord`` class is a frozenset of pitch classes — it knows the set
but not the function. ``ExtendedChord`` keeps the root explicit and adds
quality, extensions (7/9/11/13), and alterations. It is interoperable with
``Chord`` via the ``.as_chord()`` method.

Symbols are parsed by :func:`from_symbol`, which accepts strings like:
    C, Cm, Cdim, Caug, C7, Cmaj7, Cm7, Cm7b5, Co7, CmM7,
    C9, C11, C13, Csus2, Csus4,
    C7b5, C7#5, C7b9, C7#9, C7#11, C7b13,
    N6 (Neapolitan),
    It+6 / Fr+6 / Ger+6  (augmented sixth).

The augmented-6th and Neapolitan symbols use the upcoming KEY ROOT as the
prefix-less reference: e.g. ``ExtendedChord.italian_augmented_sixth(key=C)``.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import ClassVar, Optional
import re

from .pitch import PitchClass, Chord


# ---------------------------------------------------------------- intervals
# Map quality -> (basic triad intervals)
_TRIAD_QUALITY_INTERVALS: dict[str, tuple[int, ...]] = {
    "major":      (0, 4, 7),
    "minor":      (0, 3, 7),
    "diminished": (0, 3, 6),
    "augmented":  (0, 4, 8),
    "sus2":       (0, 2, 7),
    "sus4":       (0, 5, 7),
}

# 7th additions, given a base triad quality
_SEVENTH_INTERVAL_BY_KIND: dict[str, int] = {
    "dom7":          10,   # minor 7th — used over a major triad
    "maj7":          11,
    "min7":          10,
    "minmaj7":       11,
    "halfdim7":      10,   # over a diminished triad
    "fullydim7":     9,    # diminished 7th
}


@dataclass(frozen=True)
class ExtendedChord:
    """Root-aware chord with optional 7th and extensions/alterations."""

    root: PitchClass
    quality: str = "major"          # major/minor/diminished/augmented/sus2/sus4
    seventh: Optional[str] = None   # one of _SEVENTH_INTERVAL_BY_KIND or None
    extensions: tuple[int, ...] = ()  # extra interval offsets (e.g. (14,) for 9th)
    alterations: tuple[str, ...] = ()  # raw labels like "b5", "#5", "b9", "#9", "#11", "b13"
    bass: Optional[PitchClass] = None  # for slash chords / inversions

    # ------------------------------------------------------ pitch realisation
    def intervals(self) -> tuple[int, ...]:
        """Return the sorted interval set (mod 12) including extensions."""
        triad = list(_TRIAD_QUALITY_INTERVALS[self.quality])
        ints = list(triad)
        if self.seventh is not None:
            if self.seventh not in _SEVENTH_INTERVAL_BY_KIND:
                raise ValueError(f"Unknown 7th type: {self.seventh}")
            ints.append(_SEVENTH_INTERVAL_BY_KIND[self.seventh])
        for ext in self.extensions:
            ints.append(ext)
        # apply alterations
        ints = list(_apply_alterations(ints, self.alterations, self.quality))
        # dedupe mod 12, sorted
        return tuple(sorted({i % 12 for i in ints}))

    def pitch_classes(self) -> frozenset[PitchClass]:
        return frozenset(self.root.transpose(i) for i in self.intervals())

    def as_chord(self) -> Chord:
        return Chord(self.pitch_classes())

    # ------------------------------------------------------ named factories
    @classmethod
    def major_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="major", seventh="maj7")

    @classmethod
    def dominant_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="major", seventh="dom7")

    @classmethod
    def minor_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="minor", seventh="min7")

    @classmethod
    def minor_major_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="minor", seventh="minmaj7")

    @classmethod
    def half_diminished_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="diminished", seventh="halfdim7")

    @classmethod
    def fully_diminished_seventh(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="diminished", seventh="fullydim7")

    @classmethod
    def ninth(cls, root: PitchClass, base: str = "dominant") -> "ExtendedChord":
        """Build a 9th chord. base = dominant/major/minor."""
        if base == "dominant":
            return cls(root=root, quality="major", seventh="dom7", extensions=(14,))
        if base == "major":
            return cls(root=root, quality="major", seventh="maj7", extensions=(14,))
        if base == "minor":
            return cls(root=root, quality="minor", seventh="min7", extensions=(14,))
        raise ValueError(f"Unknown ninth base: {base}")

    @classmethod
    def eleventh(cls, root: PitchClass, base: str = "dominant") -> "ExtendedChord":
        if base == "dominant":
            return cls(root=root, quality="major", seventh="dom7", extensions=(14, 17))
        if base == "minor":
            return cls(root=root, quality="minor", seventh="min7", extensions=(14, 17))
        raise ValueError(f"Unknown eleventh base: {base}")

    @classmethod
    def thirteenth(cls, root: PitchClass, base: str = "dominant") -> "ExtendedChord":
        if base == "dominant":
            return cls(root=root, quality="major", seventh="dom7", extensions=(14, 17, 21))
        if base == "minor":
            return cls(root=root, quality="minor", seventh="min7", extensions=(14, 17, 21))
        raise ValueError(f"Unknown thirteenth base: {base}")

    @classmethod
    def sus2(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="sus2")

    @classmethod
    def sus4(cls, root: PitchClass) -> "ExtendedChord":
        return cls(root=root, quality="sus4")

    # -------------------------------------------------- chromatic chords
    @classmethod
    def neapolitan(cls, key: PitchClass) -> "ExtendedChord":
        """Neapolitan 6th: major triad on bII (e.g. Db major in C minor/major).

        Traditionally used in first inversion (with bass on scale degree 4),
        but here we return the chord identity; voicing/inversion is up to
        the caller. The bass is set to the third of the chord.
        """
        bii = key.transpose(1)
        third = bii.transpose(4)
        return cls(root=bii, quality="major", bass=third)

    @classmethod
    def italian_augmented_sixth(cls, key: PitchClass) -> "ExtendedChord":
        """It+6: bVI - 1 - #IV (e.g. Ab - C - F# in C). Three notes."""
        # bVI = key + 8, root of chord = bVI; intervals from root: 0, 4, 10 (aug 6th)
        # but the It+6 is a special chord — flat 6 + tonic + aug 4 from flat 6.
        b6 = key.transpose(8)
        # interval set from root b6: 0 (b6), 4 (1), 10 (#4 = aug 6th from b6)
        return cls(root=b6, quality="major",
                   extensions=(),  # 0,4,10 -> manually
                   alterations=("aug6",))  # marker handled in _apply_alterations

    @classmethod
    def french_augmented_sixth(cls, key: PitchClass) -> "ExtendedChord":
        """Fr+6: It+6 + 2 (the supertonic). Four notes: bVI - 1 - 2 - #IV."""
        b6 = key.transpose(8)
        return cls(root=b6, quality="major", alterations=("aug6", "fr"))

    @classmethod
    def german_augmented_sixth(cls, key: PitchClass) -> "ExtendedChord":
        """Ger+6: bVI - 1 - b3 - #IV (enharmonically a dominant 7th on bVI)."""
        b6 = key.transpose(8)
        return cls(root=b6, quality="major", alterations=("aug6", "ger"))

    # --------------------------------------------------------------- output
    def name(self) -> str:
        sym = self.root.name()
        if self.quality == "minor":
            sym += "m"
        elif self.quality == "diminished":
            sym += "dim"
        elif self.quality == "augmented":
            sym += "aug"
        elif self.quality == "sus2":
            sym += "sus2"
        elif self.quality == "sus4":
            sym += "sus4"
        if self.seventh == "maj7":
            sym += "maj7"
        elif self.seventh == "dom7":
            sym += "7"
        elif self.seventh == "min7":
            sym += "7"
        elif self.seventh == "minmaj7":
            sym += "M7"
        elif self.seventh == "halfdim7":
            sym += "ø7"
        elif self.seventh == "fullydim7":
            sym += "o7"
        if 14 in self.extensions:
            sym += "9"
        if 17 in self.extensions:
            sym = sym.rstrip("9") + "11"
        if 21 in self.extensions:
            sym = sym.rstrip("9").rstrip("11") + "13"
        for alt in self.alterations:
            if alt not in ("aug6", "fr", "ger"):
                sym += alt
        if self.bass is not None and self.bass.value != self.root.value:
            sym += f"/{self.bass.name()}"
        return sym


# ---------------------------------------------------------------- alterations
def _apply_alterations(
    intervals: list[int],
    alterations: tuple[str, ...],
    quality: str,
) -> list[int]:
    """Apply chord alterations. Mutates and returns a new list (mod 12)."""
    out = list(intervals)

    # Augmented-6th family: build from scratch using semitone math.
    if "aug6" in alterations:
        # Italian: 0 (b6), 4 (1), 10 (#4 from b6).
        # French: + 6 (2 from b6 — the supertonic) -> {0,4,6,10}
        # German: replace 4 with both 4 (1) and 7 (b3 from b6) — actually
        #   {0, 4, 7, 10} (enharmonically a dom7 chord on b6).
        # But: the It+6 specifically is {0, 4, 10}.
        if "fr" in alterations:
            return [0, 4, 6, 10]
        if "ger" in alterations:
            return [0, 4, 7, 10]
        return [0, 4, 10]

    def replace_or_add(target_offset: int, replacement: int):
        for i, val in enumerate(out):
            if val % 12 == target_offset:
                out[i] = replacement
                return
        out.append(replacement)

    for alt in alterations:
        if alt == "b5":
            replace_or_add(7, 6)
        elif alt == "#5":
            replace_or_add(7, 8)
        elif alt == "b9":
            replace_or_add(14, 13)
        elif alt == "#9":
            replace_or_add(14, 15)
        elif alt == "#11":
            replace_or_add(17, 18)
        elif alt == "b13":
            replace_or_add(21, 20)
    return out


# ---------------------------------------------------------------- parser
_SYMBOL_RE = re.compile(
    r"^"
    r"(?P<root>[A-Ga-g][b#]?)"
    r"(?P<quality>min|m(?!aj)|dim|aug|sus2|sus4|°|ø|o)?"
    r"(?P<ext>M7|maj7|7|9|11|13|6)?"
    r"(?P<alt>(?:[b#](?:5|9|11|13))*)"
    r"(?:/(?P<bass>[A-Ga-g][b#]?))?"
    r"$"
)


def from_symbol(symbol: str) -> ExtendedChord:
    """Parse a chord symbol into an ExtendedChord.

    Examples:
        >>> from_symbol("Cmaj7")
        >>> from_symbol("Dm7b5")
        >>> from_symbol("G7#9")
        >>> from_symbol("F#dim7")
        >>> from_symbol("C/E")
    """
    s = symbol.strip()
    # special tokens for augmented-6th / Neapolitan are handled by their own
    # factories — fail if a user tries to parse them via from_symbol since they
    # need a key context.
    if s.lower() in ("n6", "neap6", "it+6", "fr+6", "ger+6"):
        raise ValueError(
            f"Symbol {symbol!r} requires a key context — use the factory instead."
        )

    m = _SYMBOL_RE.match(s)
    if not m:
        raise ValueError(f"Unrecognised chord symbol: {symbol!r}")

    root = PitchClass.from_name(m.group("root").capitalize())
    qstr = m.group("quality") or ""
    ext = m.group("ext") or ""
    alt = m.group("alt") or ""
    bass_str = m.group("bass")

    # --- decode quality
    quality = "major"
    if qstr in ("m", "min"):
        quality = "minor"
    elif qstr in ("dim", "°", "o"):
        quality = "diminished"
    elif qstr == "ø":
        quality = "diminished"
    elif qstr == "aug":
        quality = "augmented"
    elif qstr == "sus2":
        quality = "sus2"
    elif qstr == "sus4":
        quality = "sus4"

    # --- decode 7ths/extensions
    seventh: Optional[str] = None
    extensions: list[int] = []
    if ext == "maj7" or ext == "M7":
        if quality == "minor":
            seventh = "minmaj7"
        else:
            seventh = "maj7"
    elif ext == "7":
        if qstr == "ø":
            seventh = "halfdim7"
        elif qstr in ("dim", "°", "o"):
            seventh = "fullydim7"
        elif quality == "minor":
            seventh = "min7"
        else:
            seventh = "dom7"
    elif ext == "9":
        seventh = "dom7" if quality == "major" else "min7"
        extensions.append(14)
    elif ext == "11":
        seventh = "dom7" if quality == "major" else "min7"
        extensions.extend([14, 17])
    elif ext == "13":
        seventh = "dom7" if quality == "major" else "min7"
        extensions.extend([14, 17, 21])
    elif ext == "6":
        # add a 6 (M6) on top of the triad — model as extension 9 (the 6th = 9 semitones)
        extensions.append(9)

    # --- decode alterations like b5, #5, b9, #9, #11, b13
    alterations: list[str] = []
    for am in re.finditer(r"([b#])(5|9|11|13)", alt):
        alterations.append(f"{am.group(1)}{am.group(2)}")

    bass = PitchClass.from_name(bass_str.capitalize()) if bass_str else None

    return ExtendedChord(
        root=root,
        quality=quality,
        seventh=seventh,
        extensions=tuple(extensions),
        alterations=tuple(alterations),
        bass=bass,
    )
