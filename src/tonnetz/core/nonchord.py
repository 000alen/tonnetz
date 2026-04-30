"""Non-chord tones (NCTs).

A note in a melody is a *chord tone* if its pitch class is in the prevailing
chord, otherwise it is a *non-chord tone*. NCTs are classified by the
intervallic relationship to their neighbours and to the bar pulse:

  - passing       : step approached, step left in the same direction.
  - neighbor      : step away from a chord tone, step back to the same one.
  - suspension    : tied/repeated chord tone, then resolves DOWN by step.
  - retardation   : tied/repeated chord tone, then resolves UP by step.
  - appoggiatura  : leap in, step out (typically on a strong beat).
  - escape (echappee): step in, leap out (typically away from the resolution).
  - anticipation  : early arrival of the next chord's tone.
  - pedal         : sustained bass note over changing harmonies.

The classifier returns one of these labels (or ``"chord_tone"``) given the
note, the prevailing chord, and the previous/next melody notes.
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import Iterable, Optional, Sequence

from .pitch import Pitch, PitchClass, Chord, Voicing
from .scales import Scale


# ---------------------------------------------------------------- helpers
def _pc_in_chord(pitch: Pitch, chord: Chord) -> bool:
    return pitch.pitch_class in chord.pitch_classes


def _is_step(a: Pitch, b: Pitch) -> bool:
    """Step = 1 or 2 semitones (chromatic or diatonic)."""
    return 1 <= abs(a.midi_number() - b.midi_number()) <= 2


def _is_leap(a: Pitch, b: Pitch) -> bool:
    return abs(a.midi_number() - b.midi_number()) >= 3


def _direction(a: Pitch, b: Pitch) -> int:
    """+1 ascending, -1 descending, 0 same pitch."""
    da = b.midi_number() - a.midi_number()
    return (da > 0) - (da < 0)


# ---------------------------------------------------------------- classifier
def classify_nct(
    note: Pitch,
    chord: Chord,
    prev_note: Optional[Pitch] = None,
    next_note: Optional[Pitch] = None,
    prev_chord: Optional[Chord] = None,
    next_chord: Optional[Chord] = None,
) -> str:
    """Classify ``note`` against the prevailing chord and its neighbours.

    Returns one of {"chord_tone", "passing", "neighbor", "suspension",
    "retardation", "appoggiatura", "escape", "anticipation"}.
    """
    if _pc_in_chord(note, chord):
        # An anticipation is itself a chord tone of the NEXT chord arriving
        # early, which is also a chord tone of the present chord only if the
        # two chords share that tone — to avoid false positives, we mark
        # anticipation only when it is NOT in the current chord.
        return "chord_tone"

    # From here on, ``note`` is a non-chord tone.
    if prev_note is None and next_note is None:
        return "appoggiatura"  # isolated dissonance — best generic label

    in_prev = prev_note is not None and _pc_in_chord(prev_note, chord)
    in_next = next_note is not None and _pc_in_chord(next_note, chord)

    # suspension / retardation: held over from previous chord
    if prev_note is not None and prev_chord is not None:
        # tied/repeated pitch
        if prev_note.midi_number() == note.midi_number() and _pc_in_chord(prev_note, prev_chord):
            if next_note is not None:
                d = _direction(note, next_note)
                if d < 0:
                    return "suspension"
                if d > 0:
                    return "retardation"
            return "suspension"

    # anticipation: same pitch as the next note, which will be a chord tone
    # of the upcoming chord.
    if (
        next_note is not None
        and next_chord is not None
        and note.midi_number() == next_note.midi_number()
        and _pc_in_chord(next_note, next_chord)
    ):
        return "anticipation"

    if prev_note is not None and next_note is not None:
        step_in = _is_step(prev_note, note)
        step_out = _is_step(note, next_note)
        leap_in = _is_leap(prev_note, note)
        leap_out = _is_leap(note, next_note)
        same_dir = _direction(prev_note, note) == _direction(note, next_note) and _direction(prev_note, note) != 0

        if step_in and step_out and same_dir:
            return "passing"
        if step_in and step_out and prev_note.midi_number() == next_note.midi_number():
            return "neighbor"
        if leap_in and step_out:
            return "appoggiatura"
        if step_in and leap_out:
            return "escape"

    # fallbacks
    if prev_note is not None and _is_step(prev_note, note):
        return "passing"
    return "appoggiatura"


# ---------------------------------------------------------------- detection
@dataclass(frozen=True)
class PedalSpan:
    """A sustained pitch class held under several chords."""
    pitch_class: PitchClass
    start: int   # index of first chord
    end: int     # index of last chord (inclusive)


def detect_pedal(
    bass_line: Sequence[Pitch],
    chords: Sequence[Chord],
    min_length: int = 3,
) -> list[PedalSpan]:
    """Find sustained bass pitches that are non-chord against ≥1 of the chords.

    A pedal point is a single pitch held in the bass while harmonies change
    above it. We require the pitch class to remain constant for at least
    ``min_length`` chords, and to be non-chord against at least one of them.
    """
    n = min(len(bass_line), len(chords))
    out: list[PedalSpan] = []
    i = 0
    while i < n:
        j = i
        pc = bass_line[i].pitch_class
        while j + 1 < n and bass_line[j + 1].pitch_class.value == pc.value:
            j += 1
        if j - i + 1 >= min_length:
            # is it ever non-chord?
            non_chord_at_least_once = any(
                pc not in chords[k].pitch_classes for k in range(i, j + 1)
            )
            if non_chord_at_least_once:
                out.append(PedalSpan(pc, i, j))
        i = j + 1
    return out


# ---------------------------------------------------------------- enhancement
@dataclass
class TimedNote:
    """A note paired with the chord active when it sounds."""
    pitch: Pitch
    duration: float
    chord: Chord


def add_passing_tones(
    melody: Sequence[Pitch],
    chords: Sequence[Chord],
    scale: Scale,
) -> list[Pitch]:
    """Insert passing tones between adjacent melody notes that are a third apart.

    Between two chord tones a 3rd apart we insert the scale tone in between.
    The output melody has length up to 2N-1 where N = len(melody).
    """
    if len(melody) < 2:
        return list(melody)
    out: list[Pitch] = [melody[0]]
    for i in range(1, len(melody)):
        a, b = melody[i - 1], melody[i]
        diff = b.midi_number() - a.midi_number()
        if abs(diff) == 3 or abs(diff) == 4:
            # find a scale tone strictly between a and b
            mid_midi = (a.midi_number() + b.midi_number()) // 2
            mid_pc = PitchClass(mid_midi % 12)
            if scale.contains(mid_pc):
                out.append(Pitch(mid_pc, mid_midi // 12 - 1))
            else:
                # snap to closest scale tone
                offsets = scale.intervals
                tonic = scale.tonic.value
                best_pc_value = min(
                    ((tonic + o) % 12 for o in offsets),
                    key=lambda v: min((v - mid_pc.value) % 12, (mid_pc.value - v) % 12),
                )
                out.append(Pitch(PitchClass(best_pc_value), mid_midi // 12 - 1))
        out.append(b)
    return out


def add_neighbor_tones(
    melody: Sequence[Pitch],
    scale: Scale,
    density: float = 0.5,
) -> list[Pitch]:
    """Decorate held notes with upper-neighbor figures.

    For each note, with probability ``density`` we insert a single upper
    neighbor (next scale tone above) between this note and itself. Density is
    deterministic here — we just insert at positions matching ``round(i*density)``
    so the function is testable without RNG.
    """
    if not melody:
        return []
    out: list[Pitch] = []
    threshold = max(1, int(round(1 / max(density, 1e-9))))
    for i, n in enumerate(melody):
        out.append(n)
        if i % threshold == 0 and i < len(melody) - 1:
            # insert upper neighbor + return to same pitch
            offsets = list(scale.intervals)
            cur_off = (n.pitch_class.value - scale.tonic.value) % 12
            if cur_off in offsets:
                idx = offsets.index(cur_off)
                upper_idx = (idx + 1) % len(offsets)
                upper_pc = scale.tonic.transpose(offsets[upper_idx])
                upper = Pitch(upper_pc, n.octave)
                if upper.midi_number() < n.midi_number():
                    upper = Pitch(upper_pc, n.octave + 1)
                out.append(upper)
                out.append(n)
    return out


def add_suspensions(voicings: Sequence[Voicing], voice_index: int = -1) -> list[Voicing]:
    """Hold the soprano (or any specified voice) of voicing N over into N+1.

    We replace ``voicings[i+1].pitches[voice_index]`` with the held pitch
    from voicings[i]. This produces a 4-3 / 7-6 / 9-8 suspension depending on
    the voice's relation to the new chord. The original voicings list is not
    mutated; new Voicing objects are returned.
    """
    if not voicings:
        return []
    out: list[Voicing] = [voicings[0]]
    for i in range(1, len(voicings)):
        prev = out[-1]
        cur = voicings[i]
        if voice_index < 0:
            vi = len(cur.pitches) + voice_index
        else:
            vi = voice_index
        if 0 <= vi < len(cur.pitches):
            held = prev.pitches[vi]
            new_pitches = list(cur.pitches)
            new_pitches[vi] = held
            out.append(Voicing(tuple(new_pitches)))
        else:
            out.append(cur)
    return out
