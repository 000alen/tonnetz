"""Contrapuntal conversation between voices.

Voices in a real chamber piece talk to each other: one states, another
echoes, a third answers. This module supplies the patterns:

  - ``echo`` — copy a source voice's last phrase into a target voice
    after a delay, optionally transposed.
  - ``imitation`` — canon-like staggered entries of one motif across
    several voices.
  - ``call_and_response`` — voice A states a phrase, voice B answers with
    a small variation (inversion / retrograde / step-down).

All functions operate on per-bar lists of ``Note`` (the unit
``art_composer`` and ``symphony`` already pass around). They do not
generate harmony — they shape *how voices listen to each other*.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Dict, List, Optional, Sequence, Tuple

from .pitch import Pitch
from .score import Note


# ----------------------------------------------------------------------- helpers
def _flatten_phrase(per_bar: Sequence[Sequence[Note]],
                    start: int, end: int) -> List[Note]:
    """Concatenate notes of bars [start, end] into a single flat list."""
    flat: List[Note] = []
    for b in range(start, end + 1):
        if 0 <= b < len(per_bar):
            flat.extend(per_bar[b])
    return flat


def _transpose_notes(notes: Sequence[Note], semitones: int) -> List[Note]:
    """Return a copy of ``notes`` shifted by ``semitones`` (rests preserved)."""
    out: List[Note] = []
    for n in notes:
        if n.pitch is None:
            out.append(Note(None, n.duration))
        else:
            out.append(Note(
                n.pitch + semitones,
                n.duration,
                tie=n.tie,
                ornament=n.ornament,
            ))
    return out


def _invert_notes(notes: Sequence[Note], pivot: Optional[Pitch] = None) -> List[Note]:
    """Mirror the contour: every interval flips sign around ``pivot``.

    If ``pivot`` is None, pivot on the first sounding pitch.
    """
    pivot_pitch: Optional[Pitch] = pivot
    out: List[Note] = []
    for n in notes:
        if n.pitch is None:
            out.append(Note(None, n.duration))
            continue
        if pivot_pitch is None:
            pivot_pitch = n.pitch
            out.append(n)
            continue
        delta = n.pitch.midi_number() - pivot_pitch.midi_number()
        out.append(Note(
            pivot_pitch + (-delta),
            n.duration,
            tie=n.tie,
            ornament=n.ornament,
        ))
    return out


def _retrograde_notes(notes: Sequence[Note]) -> List[Note]:
    """Reverse the order — the classical answer of an inverted question."""
    return [
        Note(n.pitch, n.duration, tie=n.tie, ornament=n.ornament)
        for n in reversed(notes)
    ]


def _bar_durations(per_bar: Sequence[Sequence[Note]]) -> List[float]:
    """Per-bar total duration (so we can re-pack a phrase into bars)."""
    return [sum(n.duration for n in bar) for bar in per_bar]


def _repack_into_bars(
    flat: Sequence[Note],
    target_bar_lengths: Sequence[float],
) -> List[List[Note]]:
    """Greedy redistribute a flat note list into bars of the given lengths.

    Notes whose duration would overrun a bar are split; the leftover
    continues into the next bar with a tie. Rests are inserted to fill
    short bars, and the trailing remainder is dropped.
    """
    out: List[List[Note]] = [[] for _ in target_bar_lengths]
    if not target_bar_lengths:
        return out
    bar_idx = 0
    remaining_in_bar = target_bar_lengths[0]
    queue: List[Note] = list(flat)
    qi = 0
    while qi < len(queue) and bar_idx < len(target_bar_lengths):
        n = queue[qi]
        if n.duration <= remaining_in_bar + 1e-6:
            out[bar_idx].append(n)
            remaining_in_bar -= n.duration
            qi += 1
            if remaining_in_bar < 1e-6:
                bar_idx += 1
                if bar_idx < len(target_bar_lengths):
                    remaining_in_bar = target_bar_lengths[bar_idx]
        else:
            head_dur = remaining_in_bar
            tail_dur = n.duration - head_dur
            head = Note(n.pitch, head_dur, tie=(n.pitch is not None),
                        ornament=n.ornament)
            tail = Note(n.pitch, tail_dur, tie=n.tie, ornament=None)
            out[bar_idx].append(head)
            queue[qi] = tail
            bar_idx += 1
            if bar_idx < len(target_bar_lengths):
                remaining_in_bar = target_bar_lengths[bar_idx]
    while bar_idx < len(target_bar_lengths):
        if remaining_in_bar > 1e-6:
            out[bar_idx].append(Note(None, remaining_in_bar))
        bar_idx += 1
        if bar_idx < len(target_bar_lengths):
            remaining_in_bar = target_bar_lengths[bar_idx]
    return out


# =====================================================================
#  echo
# =====================================================================
def echo(
    source_per_bar: Sequence[Sequence[Note]],
    target_per_bar: Sequence[Sequence[Note]],
    *,
    source_start_bar: int,
    source_end_bar: int,
    delay_bars: int,
    transposition: int = 0,
    invert: bool = False,
) -> List[List[Note]]:
    """Make ``target`` echo a phrase from ``source``.

    The target voice's bars in the echo region are overwritten with the
    source phrase, optionally transposed (and optionally inverted —
    the classic "answer" gesture in tonal music).

    Args:
        source_per_bar: per-bar Note lists for the source voice.
        target_per_bar: per-bar Note lists for the target voice (mutated).
        source_start_bar / source_end_bar: bar range whose contents to echo.
        delay_bars: number of bars to wait before the echo starts.
        transposition: semitone shift applied to the echoed phrase.
        invert: if True, mirror the phrase contour around its first pitch.

    Returns:
        A new per-bar list (does not mutate the input).
    """
    out = [list(bar) for bar in target_per_bar]
    if source_end_bar < source_start_bar:
        return out
    phrase = _flatten_phrase(source_per_bar, source_start_bar, source_end_bar)
    if not phrase:
        return out
    if invert:
        phrase = _invert_notes(phrase)
    if transposition:
        phrase = _transpose_notes(phrase, transposition)

    target_start = source_start_bar + delay_bars
    target_end = source_end_bar + delay_bars
    if target_start >= len(out):
        return out
    target_end = min(target_end, len(out) - 1)
    bar_lengths = _bar_durations(target_per_bar[target_start:target_end + 1])
    repacked = _repack_into_bars(phrase, bar_lengths)
    for i, bar in enumerate(repacked):
        out[target_start + i] = bar
    return out


# =====================================================================
#  imitation (canon-like staggered entries)
# =====================================================================
def imitation(
    motif_notes: Sequence[Note],
    voices: Sequence[Sequence[Sequence[Note]]],
    *,
    stagger_bars: int = 2,
    transpositions: Optional[Sequence[int]] = None,
    start_bar: int = 0,
) -> List[List[List[Note]]]:
    """Lay ``motif_notes`` into multiple voices with staggered entries.

    The first voice enters at ``start_bar``, the second at
    ``start_bar + stagger_bars``, the third at ``start_bar +
    2*stagger_bars``, and so on — a fugal/canonic exposition.

    Each voice can optionally be transposed (the classical answer at the
    fifth, etc) via ``transpositions[i]``. The phrase length per voice is
    inferred from the motif's total duration plus the bar lengths.

    Returns a fresh list of per-bar lists (one per voice).
    """
    out: List[List[List[Note]]] = [[list(b) for b in v] for v in voices]
    if not motif_notes:
        return out
    if transpositions is None:
        transpositions = [0] * len(voices)

    for i, voice_bars in enumerate(out):
        entry = start_bar + i * stagger_bars
        if entry >= len(voice_bars):
            continue
        phrase = list(motif_notes)
        if i < len(transpositions) and transpositions[i]:
            phrase = _transpose_notes(phrase, transpositions[i])
        # repack into the remaining bars of this voice from `entry` onward
        rem = voice_bars[entry:]
        rem_lens = _bar_durations(rem)
        repacked = _repack_into_bars(phrase, rem_lens)
        for j, bar in enumerate(repacked):
            voice_bars[entry + j] = bar
    return out


# =====================================================================
#  call & response
# =====================================================================
def call_and_response(
    phrase_notes: Sequence[Note],
    a_per_bar: Sequence[Sequence[Note]],
    b_per_bar: Sequence[Sequence[Note]],
    *,
    call_start_bar: int,
    phrase_bars: int,
    variation: str = "invert",
    transposition: int = 0,
) -> Tuple[List[List[Note]], List[List[Note]]]:
    """Voice A states ``phrase_notes``; voice B answers with a variation.

    The "call" runs in voice A from ``call_start_bar`` for ``phrase_bars``
    bars; the "response" runs in voice B for the same length immediately
    after. The response is a transformation of the call:
      - "invert"     : melodic inversion (good for question/answer).
      - "retrograde" : reversed (formal, ricercar-like).
      - "literal"    : repeat — best when you also pass ``transposition``.

    Returns a fresh (a_per_bar', b_per_bar') tuple; inputs are not mutated.
    """
    a_out = [list(bar) for bar in a_per_bar]
    b_out = [list(bar) for bar in b_per_bar]
    if not phrase_notes or phrase_bars <= 0:
        return a_out, b_out
    call_end = min(call_start_bar + phrase_bars - 1, len(a_out) - 1)
    if call_end < call_start_bar:
        return a_out, b_out

    # Lay the call into A.
    call = list(phrase_notes)
    if transposition:
        call = _transpose_notes(call, transposition)
    a_lens = _bar_durations(a_per_bar[call_start_bar:call_end + 1])
    a_repacked = _repack_into_bars(call, a_lens)
    for i, bar in enumerate(a_repacked):
        a_out[call_start_bar + i] = bar

    # Build the response.
    if variation == "invert":
        resp = _invert_notes(phrase_notes)
    elif variation == "retrograde":
        resp = _retrograde_notes(phrase_notes)
    else:
        resp = list(phrase_notes)
    if transposition:
        resp = _transpose_notes(resp, transposition)

    resp_start = call_end + 1
    resp_end = min(resp_start + phrase_bars - 1, len(b_out) - 1)
    if resp_start >= len(b_out) or resp_end < resp_start:
        return a_out, b_out
    b_lens = _bar_durations(b_per_bar[resp_start:resp_end + 1])
    b_repacked = _repack_into_bars(resp, b_lens)
    for i, bar in enumerate(b_repacked):
        b_out[resp_start + i] = bar
    return a_out, b_out
