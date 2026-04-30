"""Optimal voice leading with per-voice register constraints + DP minimisation."""

from __future__ import annotations
from typing import ClassVar, Sequence
import itertools
from dataclasses import dataclass

from .pitch import Pitch, PitchClass, Chord, Voicing


@dataclass
class VoiceRange:
    """Allowed register for a single voice (inclusive)."""
    low: Pitch
    high: Pitch

    def contains(self, pitch: Pitch) -> bool:
        return self.low.midi_number() <= pitch.midi_number() <= self.high.midi_number()

    def midi_low(self) -> int:
        return self.low.midi_number()

    def midi_high(self) -> int:
        return self.high.midi_number()


class VoiceLeadingOptimizer:
    """Per-voice register-constrained voice leading.

    Voicings are ordered tuples: pitches[0] is the lowest voice, pitches[-1]
    the highest. Each index has its own VoiceRange. The DP minimises total
    semitone movement between successive chords with strict per-voice
    register containment, no voice crossing, and full chord coverage.
    """

    # New defaults: bass → tenor → alto → soprano (index 0 is bass).
    BASS: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(0), 2), Pitch(PitchClass(0), 4))    # C2-C4
    TENOR: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(0), 3), Pitch(PitchClass(0), 5))   # C3-C5
    ALTO: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(7), 3), Pitch(PitchClass(7), 5))    # G3-G5
    SOPRANO: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(0), 4), Pitch(PitchClass(0), 6)) # C4-C6

    SATB_RANGES: ClassVar[list[VoiceRange]] = [BASS, TENOR, ALTO, SOPRANO]

    def __init__(self, n_voices: int = 4):
        self.n_voices = n_voices

    # ------------------------------------------------------------------ helpers
    def _default_ranges(self, n: int) -> list[VoiceRange]:
        """Return n register slots (defaults = SATB for n=4)."""
        if n == 4:
            return list(self.SATB_RANGES)
        if n == 3:
            return [self.BASS, self.ALTO, self.SOPRANO]
        if n == 2:
            return [self.BASS, self.SOPRANO]
        if n == 1:
            return [self.SOPRANO]
        # generic: stack overlapping octaves between C2 and C7
        slots = []
        bottom = 36  # C2
        per = max(1, (84 - 36) // n)
        for i in range(n):
            lo_midi = bottom + i * per
            hi_midi = min(96, lo_midi + 24)
            lo_pc = PitchClass(lo_midi % 12)
            hi_pc = PitchClass(hi_midi % 12)
            slots.append(VoiceRange(
                Pitch(lo_pc, lo_midi // 12 - 1),
                Pitch(hi_pc, hi_midi // 12 - 1),
            ))
        return slots

    def _candidates_for_voice(self, chord: Chord, vr: VoiceRange) -> list[Pitch]:
        cands = set()
        for octave in range(vr.low.octave - 1, vr.high.octave + 2):
            for pc in chord.pitch_classes:
                p = Pitch(pc, octave)
                if vr.contains(p):
                    cands.add(p)
        return sorted(cands, key=lambda p: p.midi_number())

    # --------------------------------------------------------- voicing generation
    def _enumerate_voicings(
        self,
        chord: Chord,
        ranges: Sequence[VoiceRange],
        max_gap: int = 16,
        max_voicings: int = 400,
    ) -> list[Voicing]:
        """All ordered voicings respecting per-voice registers + coverage."""
        cands = [self._candidates_for_voice(chord, r) for r in ranges]
        if any(not c for c in cands):
            return []

        n = len(ranges)
        chord_pcs = chord.pitch_classes
        n_required = len(chord_pcs)

        results: list[Voicing] = []

        # Branch-and-bound: pick voice 0..n-1 in order, prune crossing early.
        def recurse(idx: int, picked: list[Pitch]):
            if len(results) >= max_voicings:
                return
            if idx == n:
                # Coverage check
                if not chord_pcs.issubset({p.pitch_class for p in picked}):
                    return
                results.append(Voicing(tuple(picked)))
                return

            prev_midi = picked[-1].midi_number() if picked else -10_000
            for p in cands[idx]:
                m = p.midi_number()
                if m < prev_midi:
                    continue  # voice crossing
                if picked and (m - prev_midi) > max_gap:
                    continue  # too wide a gap
                picked.append(p)
                recurse(idx + 1, picked)
                picked.pop()
                if len(results) >= max_voicings:
                    return

        recurse(0, [])
        return results

    # --------------------------------------------------------------- public API
    def realize(
        self,
        chord: Chord,
        n_voices: int,
        range_low: Pitch,
        range_high: Pitch,
        max_voicings: int = 200,
    ) -> list[Voicing]:
        """Generate ordered voicings for a single chord across a global range.

        Used by external callers that don't care about per-voice slots.
        Voices are split into n_voices equal sub-bands inside [range_low, range_high].
        """
        lo_midi = range_low.midi_number()
        hi_midi = range_high.midi_number()
        if hi_midi <= lo_midi or n_voices < 1:
            return []

        # Build n overlapping sub-bands so any chord tone in the global range
        # remains reachable, but each voice still has positional bias.
        span = hi_midi - lo_midi
        slot = max(12, span // n_voices)
        ranges: list[VoiceRange] = []
        for i in range(n_voices):
            sub_lo = lo_midi + (i * (span - slot)) // max(1, n_voices - 1) if n_voices > 1 else lo_midi
            sub_hi = sub_lo + slot
            sub_lo = max(lo_midi, sub_lo)
            sub_hi = min(hi_midi, sub_hi)
            ranges.append(VoiceRange(
                Pitch(PitchClass(sub_lo % 12), sub_lo // 12 - 1),
                Pitch(PitchClass(sub_hi % 12), sub_hi // 12 - 1),
            ))

        return self._enumerate_voicings(chord, ranges, max_voicings=max_voicings)

    def optimal_path(
        self,
        voicings_a: list[Voicing],
        voicings_b: list[Voicing],
    ) -> tuple[Voicing, Voicing, int]:
        """Pick (va, vb) minimising positional voice-by-voice movement."""
        if not voicings_a or not voicings_b:
            raise ValueError("Cannot find path between empty voicing lists")

        best_a, best_b = voicings_a[0], voicings_b[0]
        best_cost = float("inf")
        for va in voicings_a:
            for vb in voicings_b:
                if len(va.pitches) != len(vb.pitches):
                    continue
                cost = self._positional_movement(va, vb)
                if cost < best_cost:
                    best_cost = cost
                    best_a, best_b = va, vb
        return best_a, best_b, int(best_cost)

    def _positional_movement(self, va: Voicing, vb: Voicing) -> int:
        return sum(
            abs(p1.midi_number() - p2.midi_number())
            for p1, p2 in zip(va.pitches, vb.pitches)
        )

    def _voicing_spread_score(self, voicing: Voicing) -> float:
        pitches = voicing.pitches
        if len(pitches) < 2:
            return 0.0
        span = pitches[-1].midi_number() - pitches[0].midi_number()
        ideal = 7 * (len(pitches) - 1)  # ~ a fifth between adjacent voices
        return abs(span - ideal) * 0.25

    def realize_progression(
        self,
        chords: list[Chord],
        ranges: list[VoiceRange] | None = None,
    ) -> list[Voicing]:
        """Optimal per-voice-registered voice leading via DP.

        Each voice has its own range. Voices are positional: pitches[i] is the
        pitch played by voice i. Movement cost = sum of |delta| per voice.
        """
        if not chords:
            return []

        if ranges is None:
            ranges = self._default_ranges(self.n_voices)
        n = len(ranges)

        # Per-chord enumerate voicings.
        all_voicings: list[list[Voicing]] = []
        for chord in chords:
            voicings = self._enumerate_voicings(chord, ranges)
            if not voicings:
                # Relax coverage as a last resort so the pipeline keeps moving.
                voicings = self._enumerate_voicings(chord, ranges, max_gap=24)
            if not voicings:
                raise ValueError(f"No valid voicings found for chord {chord}")
            # Cap voicings: keep best-spread to bound DP.
            voicings.sort(key=self._voicing_spread_score)
            all_voicings.append(voicings[:120])

        if len(chords) == 1:
            return [all_voicings[0][0]]

        # DP minimising total positional movement.
        # dp[i][j] = (cost, prev_index)
        dp: list[dict[int, tuple[float, int]]] = [{} for _ in chords]
        for j, v in enumerate(all_voicings[0]):
            dp[0][j] = (self._voicing_spread_score(v), -1)

        for i in range(1, len(chords)):
            for j, cur in enumerate(all_voicings[i]):
                best_cost = float("inf")
                best_prev = -1
                spread = self._voicing_spread_score(cur)
                for k, prev_v in enumerate(all_voicings[i - 1]):
                    prev_cost, _ = dp[i - 1][k]
                    move = self._positional_movement(prev_v, cur)
                    total = prev_cost + move + spread
                    if total < best_cost:
                        best_cost = total
                        best_prev = k
                dp[i][j] = (best_cost, best_prev)

        final = len(chords) - 1
        best_j = min(dp[final].keys(), key=lambda jj: dp[final][jj][0])
        path: list[Voicing] = []
        j = best_j
        for i in range(final, -1, -1):
            path.append(all_voicings[i][j])
            if i > 0:
                _, j = dp[i][j]
        path.reverse()
        return path

    # ------------------------------------------------------------- diagnostics
    def check_parallels(self, v1: Voicing, v2: Voicing) -> list[str]:
        """Detect parallel fifths and octaves between two voicings."""
        if len(v1.pitches) != len(v2.pitches):
            return []
        parallels: list[str] = []
        for i in range(len(v1.pitches)):
            for j in range(i + 1, len(v1.pitches)):
                interval1 = (v1.pitches[j].midi_number() - v1.pitches[i].midi_number()) % 12
                interval2 = (v2.pitches[j].midi_number() - v2.pitches[i].midi_number()) % 12
                motion1 = v2.pitches[i].midi_number() - v1.pitches[i].midi_number()
                motion2 = v2.pitches[j].midi_number() - v1.pitches[j].midi_number()
                if motion1 == motion2 and motion1 != 0 and interval1 == interval2:
                    if interval1 == 0:
                        parallels.append(f"Parallel octaves: voices {i+1}-{j+1}")
                    elif interval1 == 7:
                        parallels.append(f"Parallel fifths: voices {i+1}-{j+1}")
        return parallels
