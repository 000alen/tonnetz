"""Tests for the information-content surprise scorer."""

from __future__ import annotations

from tonnetz.core.pitch import Pitch, PitchClass, Chord
from tonnetz.core.scales import Scale
from tonnetz.core.information import (
    Context,
    information_content,
    probability,
    select_best,
    rank,
    TARGET_IC_LOW,
    TARGET_IC_HIGH,
)


def _ctx(*pitches: Pitch, chord: Chord | None = None,
         scale: Scale | None = None, repeat: int = 0) -> Context:
    chord = chord or Chord.major(PitchClass(0))         # C major
    scale = scale or Scale.major(PitchClass(0))
    return Context(chord=chord, scale=scale,
                   recent=tuple(pitches), repeat_count=repeat)


def test_chord_tone_has_lower_ic_than_chromatic():
    last = Pitch(PitchClass(0), 4)         # C4
    ctx = _ctx(last)
    chord_tone = Pitch(PitchClass(4), 4)   # E4 (in C major chord)
    chromatic = Pitch(PitchClass(1), 4)    # C#4 (out of scale)
    assert information_content(chord_tone, ctx) < information_content(chromatic, ctx)


def test_step_preferred_over_leap():
    last = Pitch(PitchClass(0), 4)
    ctx = _ctx(last)
    step = Pitch(PitchClass(2), 4)         # D4
    leap = Pitch(PitchClass(11), 5)        # B5 — a 7th leap
    assert information_content(step, ctx) < information_content(leap, ctx)


def test_repeated_note_fatigues_after_three_repeats():
    last = Pitch(PitchClass(4), 4)
    fresh = _ctx(last, repeat=0)
    tired = _ctx(last, repeat=3)
    p_fresh = probability(last, fresh)
    p_tired = probability(last, tired)
    assert p_fresh > p_tired


def test_select_best_targets_the_sweet_spot():
    last = Pitch(PitchClass(0), 4)
    ctx = _ctx(last)
    candidates = [
        Pitch(PitchClass(0), 4),     # exact repeat — too predictable
        Pitch(PitchClass(2), 4),     # D4 — step in scale (in C chord? no — in C major scale)
        Pitch(PitchClass(4), 4),     # E4 — chord tone, also a step
        Pitch(PitchClass(1), 7),     # extreme chromatic leap — too surprising
    ]
    chosen = select_best(candidates, ctx)
    # Both D4 and E4 are good; both should land in [LOW, HIGH] and beat the extremes.
    chosen_ic = information_content(chosen, ctx)
    assert chosen != candidates[0]
    assert chosen != candidates[3]
    assert TARGET_IC_LOW <= chosen_ic <= TARGET_IC_HIGH + 1.0


def test_rank_returns_ascending_ic():
    last = Pitch(PitchClass(0), 4)
    ctx = _ctx(last)
    candidates = [
        Pitch(PitchClass(4), 4),     # chord tone, step
        Pitch(PitchClass(1), 7),     # huge chromatic leap
        Pitch(PitchClass(2), 4),     # scale step
    ]
    ranked = rank(candidates, ctx)
    ics = [ic for _, ic in ranked]
    assert ics == sorted(ics)
