"""Optimal voice leading via orbifold geometry."""

from __future__ import annotations
from typing import ClassVar
import itertools
from dataclasses import dataclass

from .pitch import Pitch, PitchClass, Chord, Voicing


@dataclass
class VoiceRange:
    """Range for a single voice."""
    low: Pitch
    high: Pitch

    def contains(self, pitch: Pitch) -> bool:
        """Check if pitch is within range."""
        return self.low.midi_number() <= pitch.midi_number() <= self.high.midi_number()


class VoiceLeadingOptimizer:
    """Finds optimal voice leading between chord sequences.

    Based on Tymoczko's orbifold model and dynamic programming
    over the voicing graph.
    """

    # Standard voice ranges
    SOPRANO: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(0), 4), Pitch(PitchClass(7), 6))  # C4-G6
    ALTO: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(7), 3), Pitch(PitchClass(2), 5))    # G3-D5
    TENOR: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(0), 3), Pitch(PitchClass(7), 4))   # C3-G4
    BASS: ClassVar[VoiceRange] = VoiceRange(Pitch(PitchClass(4), 2), Pitch(PitchClass(0), 4))    # E2-C4

    SATB_RANGES: ClassVar[list[VoiceRange]] = [SOPRANO, ALTO, TENOR, BASS]

    def __init__(self, n_voices: int = 4):
        """Initialize optimizer."""
        self.n_voices = n_voices

    def _generate_chord_tones(self, chord: Chord, octave_range: tuple[int, int]) -> list[Pitch]:
        """Generate all chord tones within octave range."""
        tones = []
        for octave in range(octave_range[0], octave_range[1] + 1):
            for pc in chord.pitch_classes:
                tones.append(Pitch(pc, octave))
        return sorted(tones, key=lambda p: p.midi_number())

    def realize(
        self,
        chord: Chord,
        n_voices: int,
        range_low: Pitch,
        range_high: Pitch,
        max_voicings: int = 200
    ) -> list[Voicing]:
        """All possible voicings of chord within range.

        Ensures every chord tone appears at least once (coverage constraint).
        Extra voices double chord tones at different octaves.
        """
        octave_low = range_low.octave - 1
        octave_high = range_high.octave + 1
        chord_tones = self._generate_chord_tones(chord, (octave_low, octave_high))

        # Filter to actual range
        chord_tones = [
            tone for tone in chord_tones
            if range_low.midi_number() <= tone.midi_number() <= range_high.midi_number()
        ]

        if not chord_tones:
            return []

        chord_pcs = chord.pitch_classes
        n_chord_tones = len(chord_pcs)

        # Group available pitches by pitch class
        by_pc: dict[int, list[Pitch]] = {}
        for tone in chord_tones:
            pc_val = tone.pitch_class.value
            by_pc.setdefault(pc_val, []).append(tone)

        # Ensure we have at least one pitch per chord tone
        if len(by_pc) < n_chord_tones:
            return []

        voicings = []
        pc_list = sorted(by_pc.keys())  # deterministic order

        # For each chord tone, pick one pitch (mandatory coverage)
        # Then fill remaining voices with any chord tone (doublings)
        mandatory_options = [by_pc[pc] for pc in pc_list]
        n_extra = n_voices - n_chord_tones

        if n_extra < 0:
            # More chord tones than voices — pick subsets
            for combo in itertools.combinations(pc_list, n_voices):
                options = [by_pc[pc] for pc in combo]
                for pitches in itertools.product(*options):
                    sorted_pitches = tuple(sorted(pitches, key=lambda p: p.midi_number()))
                    if self._is_valid_voicing(sorted_pitches, range_low, range_high):
                        voicings.append(Voicing(sorted_pitches))
                        if len(voicings) >= max_voicings:
                            return voicings
            return voicings

        # Generate mandatory coverage + doubling combinations
        for mandatory in itertools.product(*mandatory_options):
            if n_extra == 0:
                sorted_pitches = tuple(sorted(mandatory, key=lambda p: p.midi_number()))
                if self._is_valid_voicing(sorted_pitches, range_low, range_high):
                    voicings.append(Voicing(sorted_pitches))
                    if len(voicings) >= max_voicings:
                        return voicings
            else:
                # Fill extra voices with any chord tone (doublings)
                for extras in itertools.combinations_with_replacement(chord_tones, n_extra):
                    all_pitches = list(mandatory) + list(extras)
                    sorted_pitches = tuple(sorted(all_pitches, key=lambda p: p.midi_number()))
                    if self._is_valid_voicing(sorted_pitches, range_low, range_high):
                        voicings.append(Voicing(sorted_pitches))
                        if len(voicings) >= max_voicings:
                            return voicings

        return voicings[:max_voicings]

    def _is_valid_voicing(self, pitches: tuple[Pitch, ...], range_low: Pitch, range_high: Pitch) -> bool:
        """Check if a voicing is valid."""
        if not pitches:
            return False

        # Check range
        if pitches[0].midi_number() < range_low.midi_number():
            return False
        if pitches[-1].midi_number() > range_high.midi_number():
            return False

        # Check maximum span (no more than 3 octaves for orchestral spread)
        span = pitches[-1].midi_number() - pitches[0].midi_number()
        if span > 36:
            return False

        # Minimum spread: voices must span at least an octave for 4+ voices
        if len(pitches) >= 4 and span < 12:
            return False

        # Check for reasonable voice spacing (no more than octave between adjacent voices)
        for i in range(len(pitches) - 1):
            interval = pitches[i + 1].midi_number() - pitches[i].midi_number()
            if interval > 14:  # ~augmented 9th max gap
                return False

        return True

    def _voicing_spread_score(self, voicing: Voicing) -> float:
        """Score a voicing by how well-spread the voices are. Lower = better."""
        pitches = voicing.pitches
        if len(pitches) < 2:
            return 0.0
        span = pitches[-1].midi_number() - pitches[0].midi_number()
        # Ideal span for 4 voices is ~18-24 semitones (1.5-2 octaves)
        ideal_span = 20
        return abs(span - ideal_span) * 0.5

    def optimal_path(self, voicings_a: list[Voicing], voicings_b: list[Voicing]) -> tuple[Voicing, Voicing, int]:
        """Find pair of voicings minimizing total voice movement."""
        if not voicings_a or not voicings_b:
            raise ValueError("Cannot find path between empty voicing lists")

        best_a, best_b = voicings_a[0], voicings_b[0]
        best_movement = float('inf')

        for voicing_a in voicings_a:
            for voicing_b in voicings_b:
                if len(voicing_a.pitches) != len(voicing_b.pitches):
                    continue

                # Calculate optimal permutation of voices
                movement = self._optimal_voice_permutation(voicing_a, voicing_b)

                if movement < best_movement:
                    best_movement = movement
                    best_a, best_b = voicing_a, voicing_b

        return best_a, best_b, int(best_movement)

    def _optimal_voice_permutation(self, voicing_a: Voicing, voicing_b: Voicing) -> int:
        """Find optimal permutation of voices to minimize movement."""
        if len(voicing_a.pitches) != len(voicing_b.pitches):
            return float('inf')

        n_voices = len(voicing_a.pitches)

        # For small numbers of voices, try all permutations
        if n_voices <= 6:
            min_movement = float('inf')
            for perm in itertools.permutations(voicing_b.pitches):
                movement = sum(
                    abs(p1.midi_number() - p2.midi_number())
                    for p1, p2 in zip(voicing_a.pitches, perm)
                )
                min_movement = min(min_movement, movement)
            return min_movement

        # For larger numbers, use greedy assignment
        return self._greedy_voice_assignment(voicing_a, voicing_b)

    def _greedy_voice_assignment(self, voicing_a: Voicing, voicing_b: Voicing) -> int:
        """Greedy voice assignment for large voice counts."""
        a_pitches = list(voicing_a.pitches)
        b_pitches = list(voicing_b.pitches)
        total_movement = 0

        while a_pitches and b_pitches:
            # Find the pair with minimum movement
            min_movement = float('inf')
            best_a_idx, best_b_idx = 0, 0

            for i, pitch_a in enumerate(a_pitches):
                for j, pitch_b in enumerate(b_pitches):
                    movement = abs(pitch_a.midi_number() - pitch_b.midi_number())
                    if movement < min_movement:
                        min_movement = movement
                        best_a_idx, best_b_idx = i, j

            total_movement += min_movement
            a_pitches.pop(best_a_idx)
            b_pitches.pop(best_b_idx)

        return int(total_movement)

    def realize_progression(
        self,
        chords: list[Chord],
        ranges: list[VoiceRange] | None = None
    ) -> list[Voicing]:
        """Optimally voice a full chord progression using dynamic programming."""
        if not chords:
            return []

        if ranges is None:
            if self.n_voices == 4:
                ranges = self.SATB_RANGES
            else:
                # Create default ranges
                total_range = Pitch(PitchClass(0), 2), Pitch(PitchClass(0), 6)  # C2-C6
                ranges = [VoiceRange(total_range[0], total_range[1])] * self.n_voices

        # Generate all possible voicings for each chord
        all_voicings = []
        for chord in chords:
            # Use combined range for simplicity
            low = min(r.low for r in ranges)
            high = max(r.high for r in ranges)
            voicings = self.realize(chord, self.n_voices, low, high)
            if not voicings:
                raise ValueError(f"No valid voicings found for chord {chord}")
            all_voicings.append(voicings)

        if len(chords) == 1:
            return [all_voicings[0][0]]

        # Dynamic programming
        # dp[i][j] = (best_cost_to_reach_voicing_j_at_chord_i, previous_voicing_index)
        dp = [{} for _ in range(len(chords))]

        # Initialize first chord — prefer well-spread voicings
        for j, voicing in enumerate(all_voicings[0]):
            dp[0][j] = (self._voicing_spread_score(voicing), -1)

        # Fill DP table
        for i in range(1, len(chords)):
            for j, current_voicing in enumerate(all_voicings[i]):
                best_cost = float('inf')
                best_prev = -1

                for k, prev_voicing in enumerate(all_voicings[i - 1]):
                    if k not in dp[i - 1]:
                        continue

                    prev_cost, _ = dp[i - 1][k]
                    movement_cost = self._optimal_voice_permutation(prev_voicing, current_voicing)
                    spread_cost = self._voicing_spread_score(current_voicing)
                    total_cost = prev_cost + movement_cost + spread_cost

                    if total_cost < best_cost:
                        best_cost = total_cost
                        best_prev = k

                if best_prev != -1:
                    dp[i][j] = (best_cost, best_prev)

        # Find best final voicing
        final_chord_idx = len(chords) - 1
        best_final_cost = float('inf')
        best_final_voicing = -1

        for j in dp[final_chord_idx]:
            cost, _ = dp[final_chord_idx][j]
            if cost < best_final_cost:
                best_final_cost = cost
                best_final_voicing = j

        if best_final_voicing == -1:
            raise ValueError("No valid voice leading path found")

        # Reconstruct path
        path = []
        current_voicing = best_final_voicing
        for i in range(len(chords) - 1, -1, -1):
            path.append(all_voicings[i][current_voicing])
            if i > 0:
                _, prev_voicing = dp[i][current_voicing]
                current_voicing = prev_voicing

        path.reverse()
        return path

    def check_parallels(self, v1: Voicing, v2: Voicing) -> list[str]:
        """Detect parallel fifths and octaves."""
        if len(v1.pitches) != len(v2.pitches):
            return []

        parallels = []

        for i in range(len(v1.pitches)):
            for j in range(i + 1, len(v1.pitches)):
                # Calculate intervals in both voicings
                interval1 = (v1.pitches[j].midi_number() - v1.pitches[i].midi_number()) % 12
                interval2 = (v2.pitches[j].midi_number() - v2.pitches[i].midi_number()) % 12

                # Check for parallel motion
                motion1 = v2.pitches[i].midi_number() - v1.pitches[i].midi_number()
                motion2 = v2.pitches[j].midi_number() - v1.pitches[j].midi_number()

                if motion1 == motion2 and motion1 != 0:  # Parallel motion
                    if interval1 == interval2:
                        if interval1 == 0:  # Unison/octave
                            parallels.append(f"Parallel octaves: voices {i+1}-{j+1}")
                        elif interval1 == 7:  # Perfect fifth
                            parallels.append(f"Parallel fifths: voices {i+1}-{j+1}")

        return parallels