"""Information-content scoring for melodic note selection.

Models the listener's expectation of the next note given a recent context
(last N notes + current chord + key). The information content (IC) of a
candidate note is

    IC(note) = -log2( P(note | context) )

A high-probability note (e.g. an in-chord tone repeating a recent pitch)
has low IC; a chromatic neighbour or a wild leap has high IC.

PNAS 2025 "Predictability and the pleasure of music" found pleasure follows
an inverted U-curve over IC: too low is boring, too high is noise. The
sweet spot for tonal melody is roughly 1.0 - 4.0 bits. The selector here
ranks candidates by their distance from a target IC and returns the best.
"""

from __future__ import annotations
from dataclasses import dataclass
from math import log2
from typing import Iterable, Sequence

from .pitch import Pitch, PitchClass, Chord
from .scales import Scale


# Default sweet-spot band (bits). Inverted-U peaks ~ 2.5.
TARGET_IC_LOW = 1.0
TARGET_IC_HIGH = 4.0
TARGET_IC_CENTER = 2.5


@dataclass
class Context:
    """The conditioning context for IC scoring."""
    chord: Chord
    scale: Scale
    recent: tuple[Pitch, ...] = ()    # most recent first NOT enforced; insertion order
    repeat_count: int = 0             # how many times the last pitch was repeated

    def last(self) -> Pitch | None:
        return self.recent[-1] if self.recent else None


def _pc_in_chord(pc: PitchClass, chord: Chord) -> bool:
    return pc in chord.pitch_classes


def _interval_from_last(note: Pitch, ctx: Context) -> int | None:
    last = ctx.last()
    if last is None:
        return None
    return abs(note.midi_number() - last.midi_number())


def probability(note: Pitch, ctx: Context) -> float:
    """Heuristic conditional probability of ``note`` given ``ctx``.

    The values are not a real distribution — they are weights designed to
    rank candidates so that IC = -log2(P) ends up in a usable range.
    Combines several factors:
      * chord membership (chord tones common, non-chord rare)
      * scale membership (chromatic tones rare)
      * step vs leap (steps preferred)
      * repetition bias (one repeat OK, three+ in a row fatigues)
      * voice-leading direction (after a leap, expect a step back)
    """
    in_chord = _pc_in_chord(note.pitch_class, ctx.chord)
    in_scale = ctx.scale.contains(note.pitch_class)

    # Base prior over membership classes.
    if in_chord:
        p = 0.35
    elif in_scale:
        p = 0.15
    else:
        p = 0.03

    interval = _interval_from_last(note, ctx)
    if interval is None:
        return p

    # Same-pitch repeat — depends on how long it has already lasted.
    if interval == 0:
        if ctx.repeat_count == 0:
            p *= 1.4          # one immediate repeat is natural
        elif ctx.repeat_count == 1:
            p *= 0.9          # second repeat: a touch tedious
        elif ctx.repeat_count == 2:
            p *= 0.4
        else:
            p *= 0.15         # 4+ identical notes — unlikely in a tune

    # Stepwise motion is the high-prior gesture in tonal music.
    elif interval <= 2:
        p *= 1.5
    elif interval <= 4:        # third — still common
        p *= 1.0
    elif interval <= 7:        # fourth/fifth — flagged but accepted
        p *= 0.6
    elif interval <= 12:       # sixth/seventh/octave — rarer
        p *= 0.3
    else:                      # > octave — very rare
        p *= 0.08

    # Recovery from a recent leap: prefer steps in the opposite direction.
    if len(ctx.recent) >= 2:
        a, b = ctx.recent[-2], ctx.recent[-1]
        last_move = b.midi_number() - a.midi_number()
        if abs(last_move) >= 5:
            this_move = note.midi_number() - b.midi_number()
            if last_move * this_move < 0 and abs(this_move) <= 2:
                p *= 1.4
            elif last_move * this_move > 0 and abs(this_move) >= 3:
                p *= 0.5

    return max(p, 1e-6)


def information_content(note: Pitch, ctx: Context) -> float:
    """IC in bits: -log2(P(note | ctx))."""
    return -log2(probability(note, ctx))


def select_best(
    candidates: Sequence[Pitch],
    ctx: Context,
    *,
    target: float = TARGET_IC_CENTER,
    low: float = TARGET_IC_LOW,
    high: float = TARGET_IC_HIGH,
) -> Pitch:
    """Pick the candidate whose IC sits closest to the sweet spot.

    Within the band [low, high] we minimise distance to ``target``. Outside
    the band we still return the closest-to-band candidate (so the function
    never raises) but with a strong penalty.
    """
    if not candidates:
        raise ValueError("select_best requires at least one candidate")

    def score(p: Pitch) -> float:
        ic = information_content(p, ctx)
        if ic < low:
            return (low - ic) * 4.0     # boredom penalty
        if ic > high:
            return (ic - high) * 4.0    # noise penalty
        return abs(ic - target)

    return min(candidates, key=score)


def rank(
    candidates: Iterable[Pitch],
    ctx: Context,
) -> list[tuple[Pitch, float]]:
    """Return [(pitch, IC)] sorted by ascending IC."""
    return sorted(((p, information_content(p, ctx)) for p in candidates),
                  key=lambda x: x[1])
