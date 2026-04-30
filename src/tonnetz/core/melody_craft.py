"""Memorable melody generator.

A correct-notes melody is not the same as a hummable melody. The rules
below come straight from songwriting craft and the analytical
literature on melodic memorability:

  * **Strong-beat chord tones, weak-beat NCTs.** Beat 1 (and beat 3 in
    triple meter / beat 1 of every group of 2 in duple) lands on a
    chord tone; off-beats may decorate with passing/neighbor notes.
  * **Repeat the opening rhythm.** A theme is recognisable largely by
    its rhythmic gestalt — repeat the opening rhythmic cell at least
    once. Pitches can vary; the rhythm is the hook.
  * **One clear high point per phrase.** Approached by step. A phrase
    with three peaks has none.
  * **End phrases on stable tones.** The root or the third — not the
    leading tone, not the 7th.
  * **No more than two consecutive leaps in the same direction.**
    After two leaps, the line must step back the other way (the law
    of recovery — Schoenberg, Schenker, etc).
  * **Range 8th–12th per phrase.** Narrower than an octave is dull;
    wider than a 12th is hard to sing.

The output is a list of ``Note`` objects sized to the requested
``phrase_length`` in beats, ready to drop into a ``Voice``.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Optional, Sequence, Tuple

from .pitch import Pitch, PitchClass, Chord
from .scales import Scale
from .score import Note


# Character → (target high range, base octave, prefer_steps)
_CHARACTER_PROFILES: dict[str, dict] = {
    "tender":      {"base_octave": 5, "range_semitones": 9,  "step_bias": 0.85},
    "lyrical":     {"base_octave": 5, "range_semitones": 12, "step_bias": 0.78},
    "passionate":  {"base_octave": 5, "range_semitones": 15, "step_bias": 0.55},
    "playful":     {"base_octave": 5, "range_semitones": 10, "step_bias": 0.7},
    "triumphant":  {"base_octave": 5, "range_semitones": 14, "step_bias": 0.55},
    "hesitant":    {"base_octave": 5, "range_semitones": 7,  "step_bias": 0.92},
    "dissolving":  {"base_octave": 5, "range_semitones": 8,  "step_bias": 0.9},
}


# Default rhythmic cell for the opening (beats: e.g. 3/4 → 1.0 + 0.5 + 0.5 + 1.0)
DEFAULT_OPENING_CELLS_3_4 = [
    (1.0, 0.5, 0.5, 1.0),
    (1.5, 0.5, 1.0),
    (1.0, 1.0, 1.0),
    (2.0, 1.0),
]
DEFAULT_OPENING_CELLS_4_4 = [
    (1.0, 0.5, 0.5, 1.0, 1.0),
    (1.0, 1.0, 0.5, 0.5, 1.0),
    (2.0, 1.0, 1.0),
    (1.5, 0.5, 1.0, 1.0),
]


@dataclass
class _MelodyState:
    last_pitch: Optional[Pitch] = None
    last_move: int = 0
    consecutive_leaps_dir: int = 0  # +1 up, -1 down, 0 none
    consecutive_leap_count: int = 0


def _scale_offsets(scale: Scale) -> List[int]:
    return list(scale.intervals)


def _scale_pitch_at_offset(scale: Scale, offset: int, octave: int) -> Pitch:
    pc = scale.tonic.transpose(offset)
    return Pitch(pc, octave)


def _chord_tones_in_scale(chord: Chord, scale: Scale, octave: int) -> List[Pitch]:
    """Return chord-tone pitches (within one octave above the given octave)."""
    out: List[Pitch] = []
    for pc in chord.pitch_classes:
        out.append(Pitch(pc, octave))
    out.sort(key=lambda p: p.midi_number())
    return out


def _nearest_chord_tone(
    chord: Chord, anchor: Pitch, octave_floor: int, octave_ceiling: int,
) -> Pitch:
    target_midi = anchor.midi_number()
    cands: List[Pitch] = []
    for pc in chord.pitch_classes:
        for octv in range(octave_floor, octave_ceiling + 1):
            cands.append(Pitch(pc, octv))
    return min(cands, key=lambda p: abs(p.midi_number() - target_midi))


def _step_in_scale(p: Pitch, scale: Scale, direction: int) -> Pitch:
    offsets = _scale_offsets(scale)
    cur = (p.pitch_class.value - scale.tonic.value) % 12
    if cur in offsets:
        idx = offsets.index(cur)
    else:
        idx = min(range(len(offsets)), key=lambda k: abs(offsets[k] - cur))
    new_idx = idx + direction
    octave_shift = 0
    while new_idx < 0:
        new_idx += len(offsets)
        octave_shift -= 1
    while new_idx >= len(offsets):
        new_idx -= len(offsets)
        octave_shift += 1
    new_pc = scale.tonic.transpose(offsets[new_idx])
    new_octave = p.octave + octave_shift
    return Pitch(new_pc, new_octave)


def _rhythm_for_phrase_length(
    phrase_length: float, time_signature: Tuple[int, int],
) -> List[Tuple[float, ...]]:
    """Pick rhythmic cells whose total duration matches a single bar.

    Returns a list of cells (one per bar) that the phrase will use,
    where the FIRST cell is the opening and is repeated AT LEAST ONCE.
    """
    bar_beats = time_signature[0] * (4.0 / time_signature[1])
    n_bars = max(1, int(round(phrase_length / bar_beats)))
    if time_signature[0] == 3:
        cells = DEFAULT_OPENING_CELLS_3_4
    else:
        cells = DEFAULT_OPENING_CELLS_4_4
    # Filter to cells whose durations sum to one bar.
    valid = [c for c in cells if abs(sum(c) - bar_beats) < 1e-3]
    if not valid:
        valid = [tuple([bar_beats])]
    opening = valid[0]
    # Repeat the opening rhythm at least once (memorability rule).
    out: List[Tuple[float, ...]] = [opening, opening]
    # Then vary, but keep a closing held tone at the end of the phrase.
    while len(out) < n_bars - 1:
        out.append(valid[len(out) % len(valid)])
    if n_bars >= 1:
        # Last bar: held + tail (closure).
        held = (bar_beats - 1.0, 1.0) if bar_beats > 1.0 else (bar_beats,)
        out.append(held)
    return out[:n_bars]


def _is_stable_ending(p: Pitch, chord: Chord) -> bool:
    """Stable = root or third of the prevailing chord."""
    pcs = sorted(chord.pitch_classes, key=lambda x: x.value)
    if not pcs:
        return False
    root = chord.root() if hasattr(chord, "root") else pcs[0]
    third_offsets = (3, 4)
    if p.pitch_class.value == root.value:
        return True
    for off in third_offsets:
        if p.pitch_class.value == root.transpose(off).value:
            return True
    return False


def _enforce_recovery_after_leaps(
    state: _MelodyState, candidate: Pitch,
) -> bool:
    """Return True if ``candidate`` respects the leap-recovery rule."""
    if state.last_pitch is None:
        return True
    move = candidate.midi_number() - state.last_pitch.midi_number()
    if state.consecutive_leap_count >= 2:
        # Must step in the OPPOSITE direction.
        if state.consecutive_leaps_dir > 0 and move < -2:
            return True
        if state.consecutive_leaps_dir < 0 and move > 2:
            return True
        if abs(move) <= 2:
            return True
        return False
    return True


def _update_state(state: _MelodyState, new_pitch: Pitch) -> None:
    if state.last_pitch is None:
        state.last_pitch = new_pitch
        state.last_move = 0
        return
    move = new_pitch.midi_number() - state.last_pitch.midi_number()
    state.last_move = move
    if abs(move) >= 3:
        direction = 1 if move > 0 else -1
        if state.consecutive_leaps_dir == direction:
            state.consecutive_leap_count += 1
        else:
            state.consecutive_leaps_dir = direction
            state.consecutive_leap_count = 1
    else:
        state.consecutive_leaps_dir = 0
        state.consecutive_leap_count = 0
    state.last_pitch = new_pitch


def _select_pitch(
    is_strong_beat: bool,
    chord: Chord,
    scale: Scale,
    state: _MelodyState,
    base_octave: int,
    register_floor_midi: int,
    register_ceiling_midi: int,
    target_high: Optional[Pitch] = None,
    is_phrase_end: bool = False,
) -> Pitch:
    """Pick a pitch obeying strong/weak-beat + leap-recovery rules."""
    if is_phrase_end:
        # End on a stable chord tone (root or third), close to last pitch.
        anchor = state.last_pitch or Pitch(scale.tonic, base_octave)
        cands: List[Pitch] = []
        for octv in (base_octave - 1, base_octave, base_octave + 1):
            for pc in chord.pitch_classes:
                p = Pitch(pc, octv)
                if (register_floor_midi <= p.midi_number()
                        <= register_ceiling_midi
                        and _is_stable_ending(p, chord)):
                    cands.append(p)
        if not cands:
            return _nearest_chord_tone(chord, anchor,
                                        base_octave - 1, base_octave + 1)
        return min(cands, key=lambda p: abs(p.midi_number() - anchor.midi_number()))

    if is_strong_beat:
        anchor = state.last_pitch or Pitch(scale.tonic, base_octave)
        # Prefer chord tones near the anchor, with leap-recovery.
        cands: List[Pitch] = []
        for octv in (base_octave - 1, base_octave, base_octave + 1):
            for pc in chord.pitch_classes:
                p = Pitch(pc, octv)
                if not (register_floor_midi <= p.midi_number()
                        <= register_ceiling_midi):
                    continue
                if _enforce_recovery_after_leaps(state, p):
                    cands.append(p)
        if not cands:
            return _nearest_chord_tone(chord, anchor,
                                        base_octave - 1, base_octave + 1)
        # Bias toward minimal motion (smooth voice-leading).
        return min(cands, key=lambda p: abs(p.midi_number() - anchor.midi_number()))

    # Weak beat — passing/neighbor tone (in scale, not necessarily in chord).
    if state.last_pitch is None:
        return _nearest_chord_tone(chord, Pitch(scale.tonic, base_octave),
                                    base_octave - 1, base_octave + 1)
    # Step up or down in scale, choosing whichever stays closer to chord.
    up = _step_in_scale(state.last_pitch, scale, +1)
    down = _step_in_scale(state.last_pitch, scale, -1)
    cands = [c for c in (up, down)
             if register_floor_midi <= c.midi_number() <= register_ceiling_midi
             and _enforce_recovery_after_leaps(state, c)]
    if not cands:
        return state.last_pitch
    return cands[0]


def _make_phrase_high_point(
    pitches: List[Pitch], peak_idx: int, scale: Scale, lift: int = 4,
) -> List[Pitch]:
    """Approach the peak by step from below, then descend by step.

    ``peak_idx`` indexes into ``pitches`` (must be > 0). The peak is set
    to a pitch ``lift`` semitones above the peak's neighbour, snapped to
    the scale.
    """
    if not pitches or peak_idx <= 0 or peak_idx >= len(pitches):
        return pitches
    out = list(pitches)
    base = out[peak_idx - 1]
    raw = base + lift
    # Snap to scale.
    if scale.contains(raw):
        peak = raw
    else:
        for delta in (1, -1, 2, -2):
            if scale.contains(raw + delta):
                peak = raw + delta
                break
        else:
            peak = raw
    out[peak_idx] = peak
    # Approach: step from below.
    out[peak_idx - 1] = _step_in_scale(peak, scale, -1)
    # Descent.
    cur = peak
    for k in range(peak_idx + 1, len(out)):
        cur = _step_in_scale(cur, scale, -1)
        out[k] = cur
    return out


def generate_theme(
    key,                       # accepts core.score.Key or modulation.Key
    chord_progression: Sequence[Chord],
    phrase_length: float,
    *,
    character: str = "lyrical",
    time_signature: Tuple[int, int] = (4, 4),
    register_floor_midi: int = 60,
    register_ceiling_midi: int = 84,
) -> List[Note]:
    """Generate a hummable phrase as a flat list of Note.

    ``phrase_length`` is in beats; the function lays out one rhythmic cell
    per bar (the opening cell is repeated at least once for memorability),
    fills each cell with strong-beat chord tones + weak-beat NCTs, places
    a single high point in the second half of the phrase approached by
    step, and ends on a stable chord tone (root or third).
    """
    profile = _CHARACTER_PROFILES.get(character.lower(), _CHARACTER_PROFILES["lyrical"])
    base_octave = profile["base_octave"]
    range_semitones = profile["range_semitones"]

    # Build a scale from the key.
    if hasattr(key, "scale"):
        scale = key.scale()
    else:
        mode = getattr(key, "mode", "major")
        root = getattr(key, "root", getattr(key, "tonic", PitchClass(0)))
        try:
            scale = Scale.from_mode(root, mode)
        except ValueError:
            scale = Scale.from_mode(root, "major")

    cells = _rhythm_for_phrase_length(phrase_length, time_signature)
    if not cells:
        return []
    if not chord_progression:
        return []

    # Walk through bars; assign one chord per bar (cycle the progression).
    state = _MelodyState()
    out_pitches: List[Pitch] = []
    out_durations: List[float] = []
    out_strong: List[bool] = []
    out_chords: List[Chord] = []

    bar_beats = time_signature[0] * (4.0 / time_signature[1])
    total_bars = len(cells)
    peak_target_bar = max(1, int(round(total_bars * 0.55)))  # high point in 2nd half

    for bar_idx, cell in enumerate(cells):
        chord = chord_progression[bar_idx % len(chord_progression)]
        is_last_bar = bar_idx == total_bars - 1

        beat_in_bar = 0.0
        for slot_idx, dur in enumerate(cell):
            is_strong = (slot_idx == 0) or (
                time_signature[0] in (4, 6) and slot_idx == len(cell) // 2
            )
            is_phrase_end = is_last_bar and slot_idx == len(cell) - 1
            pitch = _select_pitch(
                is_strong_beat=is_strong,
                chord=chord,
                scale=scale,
                state=state,
                base_octave=base_octave,
                register_floor_midi=register_floor_midi,
                register_ceiling_midi=register_ceiling_midi,
                is_phrase_end=is_phrase_end,
            )
            _update_state(state, pitch)
            out_pitches.append(pitch)
            out_durations.append(dur)
            out_strong.append(is_strong)
            out_chords.append(chord)
            beat_in_bar += dur

    # Place the single phrase high point. Find the strong-beat slot at
    # ~peak_target_bar and lift it.
    bar_starts: List[int] = []
    cum_bars = 0
    cum_dur = 0.0
    for i, dur in enumerate(out_durations):
        if cum_dur < 1e-6:
            bar_starts.append(i)
        cum_dur += dur
        if cum_dur + 1e-6 >= bar_beats:
            cum_dur = 0.0
    if peak_target_bar < len(bar_starts):
        peak_idx = bar_starts[peak_target_bar]
        out_pitches = _make_phrase_high_point(out_pitches, peak_idx, scale, lift=5)

    # Verify range — collapse octaves if too wide.
    if out_pitches:
        lo = min(p.midi_number() for p in out_pitches)
        hi = max(p.midi_number() for p in out_pitches)
        if hi - lo > range_semitones + 5:
            # Compress: drop highest notes by an octave.
            for i, p in enumerate(out_pitches):
                if p.midi_number() - lo > range_semitones:
                    out_pitches[i] = p + (-12)

    # Materialize Notes.
    notes: List[Note] = []
    for p, d in zip(out_pitches, out_durations):
        if register_floor_midi <= p.midi_number() <= register_ceiling_midi:
            notes.append(Note(p, d))
        else:
            # Out-of-range — clip by octave.
            adj = p
            while adj.midi_number() < register_floor_midi:
                adj = adj + 12
            while adj.midi_number() > register_ceiling_midi:
                adj = adj + (-12)
            notes.append(Note(adj, d))
    return notes


def opening_rhythm_cell(notes: Sequence[Note], beats_per_bar: float) -> Tuple[float, ...]:
    """Extract the opening rhythmic cell (durations of bar 1).

    Used downstream to verify the rhythm-repetition rule held.
    """
    out: list[float] = []
    total = 0.0
    for n in notes:
        if total + n.duration > beats_per_bar + 1e-6:
            break
        out.append(n.duration)
        total += n.duration
        if abs(total - beats_per_bar) < 1e-6:
            break
    return tuple(out)


def has_rhythm_repetition(notes: Sequence[Note], beats_per_bar: float) -> bool:
    """True when the opening rhythmic cell appears at least once more.

    Compares cell-by-cell on bar boundaries, so unaligned coincidences
    don't count.
    """
    if not notes:
        return False
    opening = opening_rhythm_cell(notes, beats_per_bar)
    if not opening:
        return False
    # Walk the rest in bar-sized chunks and compare durations.
    chunk: list[float] = []
    total = 0.0
    seen = False  # have we passed the opening?
    saw_repeat = False
    for n in notes:
        chunk.append(n.duration)
        total += n.duration
        if abs(total - beats_per_bar) < 1e-6:
            if seen:
                if tuple(chunk) == opening:
                    saw_repeat = True
                    break
            seen = True
            chunk = []
            total = 0.0
    return saw_repeat
