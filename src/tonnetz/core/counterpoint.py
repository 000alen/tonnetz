"""Counterpoint rules and species generators.

Implements the classical species counterpoint framework (Fux). Voices are
sequences of ``Pitch`` objects (one per beat for 1st species; multiple per
beat for 2nd-5th). All rules are stated as predicates over adjacent voicing
pairs and reported as named violations.

Reference: Fux, *Gradus ad Parnassum*, 1725.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Iterable, Sequence

from .pitch import Pitch, PitchClass, Voicing
from .scales import Scale


# ---------------------------------------------------------------- motion types
class Motion(Enum):
    PARALLEL = "parallel"   # both move same direction by same interval
    SIMILAR = "similar"     # both move same direction by different intervals
    CONTRARY = "contrary"   # voices move in opposite directions
    OBLIQUE = "oblique"     # one voice moves, the other holds
    NONE = "none"           # neither voice moves


def classify_motion(
    a1: Pitch, a2: Pitch,
    b1: Pitch, b2: Pitch,
) -> Motion:
    """Classify motion between two voices A (a1->a2) and B (b1->b2)."""
    da = a2.midi_number() - a1.midi_number()
    db = b2.midi_number() - b1.midi_number()
    if da == 0 and db == 0:
        return Motion.NONE
    if da == 0 or db == 0:
        return Motion.OBLIQUE
    # signs differ -> contrary
    if (da > 0) != (db > 0):
        return Motion.CONTRARY
    # same direction
    if da == db:
        return Motion.PARALLEL
    return Motion.SIMILAR


# ---------------------------------------------------------------- violations
@dataclass(frozen=True)
class Violation:
    """A counterpoint rule violation at a given location."""
    rule: str
    voices: tuple[int, int]   # voice indices involved (lower, upper)
    position: int             # bar/beat index of the SECOND chord (where it shows up)
    detail: str = ""

    def __str__(self) -> str:
        return f"[bar {self.position}] {self.rule} between voices {self.voices}: {self.detail}"


# ---------------------------------------------------------------- rules
PERFECT_INTERVALS = frozenset({0, 7})  # mod 12 — unison/octave (0) and P5 (7)


def _interval_mod12(low: Pitch, high: Pitch) -> int:
    return (high.midi_number() - low.midi_number()) % 12


def check_voicing_pair(prev: Voicing, cur: Voicing) -> list[Violation]:
    """Check counterpoint between two successive voicings.

    Detects:
      - parallel fifths
      - parallel octaves/unisons
      - hidden (direct) fifths/octaves: similar motion into a perfect interval
        with a leap in the upper voice
      - voice crossing: voice i ends up above voice i+1
      - voice overlap: voice i moves above where voice i+1 was, or voice i+1
        moves below where voice i was
    """
    if len(prev.pitches) != len(cur.pitches):
        raise ValueError("Voicings must have the same number of voices")
    n = len(prev.pitches)
    out: list[Violation] = []

    # crossings/overlaps within `cur`
    for i in range(n - 1):
        if cur.pitches[i].midi_number() > cur.pitches[i + 1].midi_number():
            out.append(Violation(
                rule="voice_crossing",
                voices=(i, i + 1),
                position=1,
                detail="lower voice ended above upper voice",
            ))
        # overlap: lower voice now sits above where upper voice WAS, or vice versa
        if cur.pitches[i].midi_number() > prev.pitches[i + 1].midi_number():
            out.append(Violation(
                rule="voice_overlap",
                voices=(i, i + 1),
                position=1,
                detail="lower voice moved above upper voice's previous note",
            ))
        if cur.pitches[i + 1].midi_number() < prev.pitches[i].midi_number():
            out.append(Violation(
                rule="voice_overlap",
                voices=(i, i + 1),
                position=1,
                detail="upper voice moved below lower voice's previous note",
            ))

    # parallels and hidden parallels: each pair of voices
    for i in range(n):
        for j in range(i + 1, n):
            i1 = _interval_mod12(prev.pitches[i], prev.pitches[j])
            i2 = _interval_mod12(cur.pitches[i], cur.pitches[j])
            motion = classify_motion(
                prev.pitches[i], cur.pitches[i],
                prev.pitches[j], cur.pitches[j],
            )
            # parallel fifths/octaves: same perfect interval reached by parallel motion
            if motion == Motion.PARALLEL and i1 == i2 and i1 in PERFECT_INTERVALS:
                # ignore static (no movement at all) — caught above
                if prev.pitches[i].midi_number() != cur.pitches[i].midi_number():
                    rule = "parallel_octaves" if i1 == 0 else "parallel_fifths"
                    out.append(Violation(
                        rule=rule, voices=(i, j), position=1,
                        detail=f"interval={i1} preserved by parallel motion",
                    ))
            # hidden 5ths/8ves: similar motion into a perfect interval, where
            # the upper voice (j) leaps (move > 2 semitones).
            if motion == Motion.SIMILAR and i2 in PERFECT_INTERVALS:
                upper_move = abs(cur.pitches[j].midi_number() - prev.pitches[j].midi_number())
                if upper_move > 2:
                    rule = "hidden_octaves" if i2 == 0 else "hidden_fifths"
                    out.append(Violation(
                        rule=rule, voices=(i, j), position=1,
                        detail=f"similar motion into perfect interval={i2}",
                    ))
    return out


def check_progression(voicings: Sequence[Voicing]) -> list[Violation]:
    """Run pairwise counterpoint checks across the whole progression."""
    out: list[Violation] = []
    for k in range(1, len(voicings)):
        for v in check_voicing_pair(voicings[k - 1], voicings[k]):
            # rebase positions to the index of the second voicing
            out.append(Violation(
                rule=v.rule, voices=v.voices, position=k, detail=v.detail,
            ))
    return out


# ---------------------------------------------------------------- resolutions
def resolve_leading_tone(scale: Scale, pitch: Pitch) -> Pitch | None:
    """Return the resolution of ``pitch`` if it is the leading tone.

    The leading tone is scale degree 7 in major and harmonic/melodic minor; it
    resolves up by half-step to the tonic.
    """
    leading_tone = scale.degree(7)
    if pitch.pitch_class.value != leading_tone.value:
        return None
    # resolve up by 1 semitone
    return pitch + 1


def resolve_chord_seventh(
    root: PitchClass,
    pitch: Pitch,
    scale: Scale | None = None,
) -> Pitch | None:
    """The chord 7th resolves down by step.

    Given a chord root and the pitch acting as its 7th, return the pitch
    one step below. If a scale is given, the resolution is the nearest scale
    tone below; otherwise we default to a half-step (the dominant-7th case).
    """
    seventh_minor = root.transpose(10).value
    seventh_major = root.transpose(11).value
    if pitch.pitch_class.value not in (seventh_minor, seventh_major):
        return None
    if scale is not None:
        return _scale_step(pitch, scale, direction=-1)
    # default: half-step down (covers the dominant-7th -> 3rd-of-tonic case)
    return pitch + (-1)


def resolve_tritone(low: Pitch, high: Pitch) -> tuple[Pitch, Pitch] | None:
    """Resolve a tritone outward (A4) or inward (d5).

    The two pitches are assumed a tritone apart. An augmented fourth (A4)
    resolves outward by step; a diminished fifth (d5) resolves inward.
    The distinction is made by whether the lower voice is the leading tone
    (A4 == LT under V7 root motion -> tonic) — but absent that context we
    use the convention that "spacing > 6 semitones in original interval"
    means d5 (resolves inward).
    """
    diff = high.midi_number() - low.midi_number()
    if diff % 12 != 6:
        return None
    if diff == 6:
        # A4 -> outward (m6)
        return low + (-1), high + 1
    # d5 -> inward (M3)
    return low + 1, high + (-1)


# ---------------------------------------------------------------- species 1-5
@dataclass(frozen=True)
class Species:
    """A counterpoint exercise: cantus firmus + counterpoint line."""

    cantus_firmus: tuple[Pitch, ...]
    counterpoint: tuple[Pitch, ...]
    species: int   # 1..5

    def voicings(self) -> list[Voicing]:
        """Pair (cf, cp) at each beat into a 2-voice voicing.

        For higher species this collapses subdivisions to one voicing per
        cantus firmus beat (the ``counterpoint`` array is expected to be
        densified — the caller can downsample).
        """
        n = min(len(self.cantus_firmus), len(self.counterpoint))
        out: list[Voicing] = []
        for i in range(n):
            lo, hi = sorted(
                (self.cantus_firmus[i], self.counterpoint[i]),
                key=lambda p: p.midi_number(),
            )
            out.append(Voicing((lo, hi)))
        return out


def first_species(
    cantus_firmus: Sequence[Pitch],
    scale: Scale,
    above: bool = True,
) -> Species:
    """Generate a 1st-species (note-against-note) counterpoint line.

    Strategy: greedy choice of consonant scale tone close to the cf, avoiding
    parallel 5ths/8ves and crossings with the previous step.

    A consonance is one of {3, 4, 7, 8, 9} semitones (m3, M3, P4*, P5, m6, M6)
    — note P4 is treated as consonant in two-voice writing as Fux allows it
    when it is supported, but for simplicity we accept it here.
    """
    consonances = {0, 3, 4, 7, 8, 9}  # mod 12

    cp: list[Pitch] = []
    cf = list(cantus_firmus)
    if not cf:
        return Species(tuple(), tuple(), 1)

    for i, cf_note in enumerate(cf):
        # candidates: scale tones within ±1 octave of cf, on the right side
        cands: list[Pitch] = []
        for octave_shift in range(-1, 3):
            target_octave = cf_note.octave + (1 if above else -1) + octave_shift
            for offset in scale.intervals:
                pc = scale.tonic.transpose(offset)
                cand = Pitch(pc, target_octave)
                vert = cand.midi_number() - cf_note.midi_number()
                if above and vert <= 0:
                    continue
                if not above and vert >= 0:
                    continue
                if abs(vert) > 19:  # > a 12th apart -> drop
                    continue
                if abs(vert) % 12 not in consonances:
                    continue
                cands.append(cand)

        if not cands:
            # fall back: octave above/below
            cp.append(cf_note + (12 if above else -12))
            continue

        # choose closest to previous cp (smooth motion); break ties by
        # avoiding parallel perfects with the cf step
        if cp:
            prev_cp = cp[-1]
            prev_cf = cf[i - 1]
            def score(c: Pitch) -> tuple[int, int]:
                step = abs(c.midi_number() - prev_cp.midi_number())
                # penalise parallel perfects
                penalty = 0
                v_prev = (prev_cp.midi_number() - prev_cf.midi_number()) % 12
                v_now = (c.midi_number() - cf_note.midi_number()) % 12
                if v_prev in PERFECT_INTERVALS and v_now == v_prev:
                    # same perfect interval -> parallel if both moved same way
                    if (c.midi_number() - prev_cp.midi_number()) * (cf_note.midi_number() - prev_cf.midi_number()) > 0:
                        penalty = 100
                return (penalty, step)
            cands.sort(key=score)
        else:
            cands.sort(key=lambda c: abs(c.midi_number() - cf_note.midi_number()))
        cp.append(cands[0])

    return Species(tuple(cf), tuple(cp), 1)


def second_species(
    cantus_firmus: Sequence[Pitch],
    scale: Scale,
    above: bool = True,
) -> Species:
    """Two notes against one. Half-note pulse vs whole-note cf.

    Each cf note is met with two cp pitches: a downbeat (consonant, like 1st
    species) and an upbeat (passing tone or consonance).
    """
    base = first_species(cantus_firmus, scale, above=above)
    cp_dense: list[Pitch] = []
    for i, cf_note in enumerate(cantus_firmus):
        downbeat = base.counterpoint[i]
        cp_dense.append(downbeat)
        # upbeat: step toward next downbeat
        if i + 1 < len(base.counterpoint):
            nxt = base.counterpoint[i + 1]
            mid_midi = (downbeat.midi_number() + nxt.midi_number()) // 2
            # snap mid to nearest scale tone
            mid_pc = PitchClass(mid_midi % 12)
            # find closest scale member
            offsets = scale.intervals
            best = min(
                offsets,
                key=lambda o: abs(((scale.tonic.transpose(o).value - mid_pc.value) % 12)),
            )
            mid_pitch = Pitch(scale.tonic.transpose(best), mid_midi // 12 - 1)
            cp_dense.append(mid_pitch)
        else:
            cp_dense.append(downbeat)
    return Species(tuple(cantus_firmus), tuple(cp_dense), 2)


def third_species(
    cantus_firmus: Sequence[Pitch],
    scale: Scale,
    above: bool = True,
) -> Species:
    """Four notes against one (quarter notes vs whole). Walking line."""
    base = first_species(cantus_firmus, scale, above=above)
    cp_dense: list[Pitch] = []
    cp_targets = list(base.counterpoint)
    for i, cf_note in enumerate(cantus_firmus):
        anchor = cp_targets[i]
        nxt = cp_targets[i + 1] if i + 1 < len(cp_targets) else anchor
        # generate 4 pitches that walk from anchor toward nxt by scale steps
        steps = _walk_steps(anchor, nxt, scale, count=4)
        cp_dense.extend(steps)
    return Species(tuple(cantus_firmus), tuple(cp_dense), 3)


def fourth_species(
    cantus_firmus: Sequence[Pitch],
    scale: Scale,
    above: bool = True,
) -> Species:
    """Suspensions: hold over the bar, resolve down by step."""
    base = first_species(cantus_firmus, scale, above=above)
    cp_dense: list[Pitch] = []
    cp_targets = list(base.counterpoint)
    for i, cf_note in enumerate(cantus_firmus):
        if i == 0:
            cp_dense.append(cp_targets[0])
            cp_dense.append(cp_targets[0])
            continue
        # tied note from previous downbeat
        held = cp_dense[-1]
        cp_dense.append(held)            # held over the barline
        # resolve down by a scale step on the off-beat
        resolved = _scale_step(held, scale, direction=-1)
        cp_dense.append(resolved)
    return Species(tuple(cantus_firmus), tuple(cp_dense), 4)


def fifth_species(
    cantus_firmus: Sequence[Pitch],
    scale: Scale,
    above: bool = True,
) -> Species:
    """Florid: a mix of 1st-4th. Here we alternate 2nd and 4th species."""
    base2 = second_species(cantus_firmus, scale, above=above)
    base4 = fourth_species(cantus_firmus, scale, above=above)
    cp_dense: list[Pitch] = []
    for i in range(len(cantus_firmus)):
        if i % 2 == 0:
            cp_dense.extend(base2.counterpoint[2 * i:2 * i + 2])
        else:
            cp_dense.extend(base4.counterpoint[2 * i:2 * i + 2])
    return Species(tuple(cantus_firmus), tuple(cp_dense), 5)


# ---------------------------------------------------------------- helpers
def _scale_step(pitch: Pitch, scale: Scale, direction: int) -> Pitch:
    """Move ``pitch`` to the nearest scale tone in ``direction`` (+1 or -1)."""
    pc = pitch.pitch_class
    # find current degree (or nearest)
    offsets = list(scale.intervals)
    cur_off = (pc.value - scale.tonic.value) % 12
    if cur_off in offsets:
        idx = offsets.index(cur_off)
    else:
        # snap
        idx = min(range(len(offsets)), key=lambda k: abs(offsets[k] - cur_off))
    new_idx = idx + direction
    octave_shift = 0
    if new_idx < 0:
        new_idx += len(offsets)
        octave_shift -= 1
    if new_idx >= len(offsets):
        new_idx -= len(offsets)
        octave_shift += 1
    new_off = offsets[new_idx]
    new_pc = scale.tonic.transpose(new_off)
    # keep octave near original
    base_midi = pitch.midi_number() + (12 * octave_shift)
    target = (base_midi // 12) * 12 + new_pc.value
    # snap target to nearest octave of pitch
    while target - pitch.midi_number() > 12:
        target -= 12
    while pitch.midi_number() - target > 12:
        target += 12
    return Pitch(new_pc, target // 12 - 1)


def _walk_steps(start: Pitch, end: Pitch, scale: Scale, count: int) -> list[Pitch]:
    """Produce ``count`` pitches walking from start toward end in scale steps."""
    if count <= 0:
        return []
    out = [start]
    cur = start
    direction = 1 if end.midi_number() > start.midi_number() else -1
    for _ in range(count - 1):
        cur = _scale_step(cur, scale, direction)
        out.append(cur)
    return out
