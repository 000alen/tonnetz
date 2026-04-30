"""Key modulation: pivot chords, secondary dominants, enharmonic moves.

A key is represented as ``(tonic: PitchClass, mode: str)``. We model:

  - Common-chord modulation: a triad that is diatonic in BOTH keys; the
    chord acts as a hinge (II in key A == V in key B, etc).
  - Chromatic modulation via secondary dominants: V/x in the new key acts as
    a tonicising pivot.
  - Enharmonic modulation via fully-diminished 7th: ``Co7`` is enharmonically
    the same as ``D#o7``, ``F#o7``, ``Ao7`` — so a single chord can pivot
    into any of four keys. Similarly the German aug-6th in key A is
    enharmonically the V7 of bII.

The Circle-of-Fifths distance between two majors keys is |Δ steps| around the
12-vertex cycle, with ties broken by going the shorter way.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Optional, Sequence

from .pitch import PitchClass, Chord
from .scales import Scale
from .chord_extensions import ExtendedChord


# ---------------------------------------------------------------- key
@dataclass(frozen=True)
class Key:
    tonic: PitchClass
    mode: str = "major"

    def scale(self) -> Scale:
        return Scale.from_mode(self.tonic, self.mode)

    def name(self) -> str:
        return f"{self.tonic.name()} {self.mode}"

    def __str__(self) -> str:
        return self.name()

    def diatonic_chords(self, n_voices: int = 3) -> list[Chord]:
        return self.scale().diatonic_chords(n_voices)


# ---------------------------------------------------------------- circle of fifths
def circle_of_fifths_distance(a: Key, b: Key) -> int:
    """Distance on the major-key circle of fifths.

    Both keys are mapped to their relative major (a minor key shares its
    signature with the major a minor third up). Returns the smaller of
    clockwise/anti-clockwise step counts (0..6).
    """
    def relative_major_tonic(k: Key) -> int:
        if k.mode in ("major", "ionian"):
            return k.tonic.value
        if k.mode in ("natural_minor", "aeolian"):
            return (k.tonic.value + 3) % 12
        # other modes: snap to the parent major
        # parse pattern - find a 'major-like' parent
        return k.tonic.value
    av = relative_major_tonic(a)
    bv = relative_major_tonic(b)
    # convert to "fifth count": each step on the circle is +7 semitones
    # number of fifths from C: we want n s.t. (n*7) % 12 == v
    # equivalently n % 12 = v * 7^{-1} mod 12. Inverse of 7 mod 12 is 7.
    n_a = (av * 7) % 12
    n_b = (bv * 7) % 12
    diff = abs(n_a - n_b) % 12
    return min(diff, 12 - diff)


# ---------------------------------------------------------------- pivot chords
def common_chords(a: Key, b: Key, n_voices: int = 3) -> list[Chord]:
    """Triads (or 7th chords) diatonic to both keys.

    These are the "pivot" candidates for a smooth modulation A -> B.
    """
    aset = {frozenset(c.pitch_classes): c for c in a.diatonic_chords(n_voices)}
    bset = {frozenset(c.pitch_classes): c for c in b.diatonic_chords(n_voices)}
    shared_keys = set(aset.keys()) & set(bset.keys())
    return [aset[k] for k in shared_keys]


def shortest_path(a: Key, b: Key) -> list[Chord]:
    """A short pivot-chord progression from key A to key B.

    If a common chord exists, returns ``[I_a, common, V_b, I_b]``. Otherwise
    falls back to a chromatic mediant pair via secondary dominant of B's
    tonic: ``[I_a, V/I_b, I_b]``.
    """
    pivots = common_chords(a, b)
    if a.tonic.value == b.tonic.value and a.mode == b.mode:
        return []  # same key
    if pivots:
        # prefer pivots that are PD or D function in B (more cadential)
        # heuristic: pick the one whose root is on degree 2,4 in B
        b_scale = b.scale()
        def rank(ch: Chord) -> int:
            try:
                root = ch.root()
            except ValueError:
                return 99
            offset = (root.value - b.tonic.value) % 12
            # IV (5), ii (2) -> good predominants
            if offset in (5, 2):
                return 0
            if offset == 9:  # vi
                return 1
            return 2
        pivots.sort(key=rank)
        pivot = pivots[0]
        a_tonic = Chord.major(a.tonic) if a.mode == "major" else Chord.minor(a.tonic)
        b_tonic = Chord.major(b.tonic) if b.mode == "major" else Chord.minor(b.tonic)
        b_dom = Chord.major(b.tonic.transpose(7))
        return [a_tonic, pivot, b_dom, b_tonic]

    # No diatonic pivot — use V/I_b (secondary dominant) as a chromatic hinge
    return chromatic_modulation(a, b)


def chromatic_modulation(a: Key, b: Key) -> list[Chord]:
    """Chromatic modulation via the secondary dominant V7/I_b.

    Returns ``[I_a, V7/I_b, I_b]``.
    """
    a_tonic = Chord.major(a.tonic) if a.mode == "major" else Chord.minor(a.tonic)
    b_tonic = Chord.major(b.tonic) if b.mode == "major" else Chord.minor(b.tonic)
    v_of_b = ExtendedChord.dominant_seventh(b.tonic.transpose(7)).as_chord()
    return [a_tonic, v_of_b, b_tonic]


# ---------------------------------------------------------------- enharmonic
def enharmonic_diminished_modulation(diminished_root: PitchClass) -> list[Key]:
    """Possible target keys via a fully-diminished-7th pivot.

    A o7 chord has 4 enharmonic spellings. Each spelling implies it is the
    leading-tone-7 (vii°7) of some key. The four candidate tonics are a
    semitone above each chord tone.
    """
    chord = ExtendedChord.fully_diminished_seventh(diminished_root).as_chord()
    targets = []
    for pc in chord.pitch_classes:
        # vii°7 -> tonic is a half-step above the leading tone
        targets.append(Key(pc.transpose(1), "major"))
        targets.append(Key(pc.transpose(1), "minor"))
    return targets


def german_sixth_modulation(a: Key) -> Key:
    """Ger+6 in key A is enharmonically the V7 of bII (the Neapolitan key).

    Returns the target key. (Convention: bII as major key.)
    """
    return Key(a.tonic.transpose(1), "major")


# ---------------------------------------------------------------- form plan
@dataclass(frozen=True)
class ModulationPlan:
    """A high-level modulation plan for a single movement.

    ``segments`` is an ordered list of ``(label, key)`` pairs. Adjacent
    segments are connected by ``transitions[i]`` — a list of pivot chords
    bridging segment i to segment i+1.
    """
    segments: tuple[tuple[str, Key], ...]
    transitions: tuple[tuple[Chord, ...], ...]


def sonata_modulation_plan(home_key: Key) -> ModulationPlan:
    """Plan for a sonata-form movement: I -> V (or i -> III) -> dev -> I.

    Major: exposition I -> V; development cycles to vi/IV; recap returns to I.
    Minor: exposition i -> III; development; recap i.
    """
    if home_key.mode == "major":
        contrast = Key(home_key.tonic.transpose(7), "major")  # V
        development_a = Key(home_key.tonic.transpose(9), "minor")  # vi
        development_b = Key(home_key.tonic.transpose(5), "major")  # IV
    else:
        contrast = Key(home_key.tonic.transpose(3), "major")        # III
        development_a = Key(home_key.tonic.transpose(8), "major")   # VI
        development_b = Key(home_key.tonic.transpose(5), "minor")   # iv

    segs = (
        ("exposition_P", home_key),
        ("exposition_S", contrast),
        ("development_a", development_a),
        ("development_b", development_b),
        ("recapitulation", home_key),
    )
    transitions = tuple(
        tuple(shortest_path(segs[i][1], segs[i + 1][1])) for i in range(len(segs) - 1)
    )
    return ModulationPlan(segments=segs, transitions=transitions)
