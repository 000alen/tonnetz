"""Figuration Engine - generates rhythmic/melodic patterns over chord progressions.

All patterns output correct rhythms that sum to the bar duration.
"""

from __future__ import annotations
from typing import List, Optional, Sequence
import math

from ..core.pitch import Pitch, PitchClass, Chord, Voicing
from ..core.score import Note, Key
from .rhythm import euclidean, to_durations


class FigurationEngine:
    """Generates rhythmic/melodic patterns over chord progressions."""

    def tremolo(self, voicing: Voicing, voice_idx: int, subdivisions: int = 4, beats: float = 1.0) -> List[Note]:
        """Repeated notes at specified subdivision rate.

        Args:
            voicing: The chord voicing to tremolo
            voice_idx: Which voice in the voicing to tremolo (0 = lowest)
            subdivisions: Number of notes per beat
            beats: Duration in beats

        Returns:
            List of repeated notes that sum to `beats` duration
        """
        if voice_idx >= len(voicing.pitches):
            raise ValueError(f"Voice index {voice_idx} out of range for voicing with {len(voicing.pitches)} voices")

        pitch = voicing.pitches[voice_idx]
        total_notes = round(beats * subdivisions)  # Round instead of truncate
        note_duration = beats / total_notes if total_notes > 0 else 0.0

        return [Note(pitch=pitch, duration=note_duration) for _ in range(total_notes)]

    def shiver(
        self,
        voicing: Voicing,
        voice_idx: int,
        key: Key,
        subdivisions: int = 8,
        beats: float = 1.0,
    ) -> List[Note]:
        """Vivaldi-ish "cold shiver" tremolo with contour.

        Instead of hammering one pitch, alternate between the target chord tone
        and a nearby chord/diatonic neighbor, creating a biting, unstable
        texture.
        """
        if voice_idx >= len(voicing.pitches):
            raise ValueError(f"Voice index {voice_idx} out of range for voicing with {len(voicing.pitches)} voices")

        base = voicing.pitches[voice_idx]

        # Prefer a neighboring chord tone (next voice above). Otherwise, a small diatonic step.
        sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())
        try:
            base_pos = sorted_pitches.index(base)
        except ValueError:
            base_pos = 0

        if base_pos + 1 < len(sorted_pitches):
            neighbor = sorted_pitches[base_pos + 1]
        else:
            # crude diatonic-ish step: 1 or 2 semitones depending on mode
            step = 1 if key.mode == "minor" else 2
            neighbor = base + step

        total_notes = max(1, round(beats * subdivisions))
        note_duration = beats / total_notes

        # Pattern: base-neighbor-base-base (gives a tiny accent on the return)
        pattern = [base, neighbor, base, base]
        return [Note(pitch=pattern[i % len(pattern)], duration=note_duration) for i in range(total_notes)]

    def alberti(self, voicing: Voicing, beats: float = 1.0) -> List[Note]:
        """Classic Alberti bass pattern: bottom-top-middle-top.

        Requires at least 3 voices in the voicing.
        """
        if len(voicing.pitches) < 3:
            raise ValueError("Alberti bass requires at least 3 voices")

        # Sort pitches by height for clear bottom-middle-top pattern
        sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())
        bottom = sorted_pitches[0]
        top = sorted_pitches[-1]
        middle = sorted_pitches[1] if len(sorted_pitches) > 2 else sorted_pitches[0]

        # Pattern: bottom-top-middle-top
        pattern = [bottom, top, middle, top]

        # Calculate duration per note to fill the beats
        notes_per_beat = 4  # Standard alberti is 16th notes
        note_duration = 1.0 / notes_per_beat
        total_notes = int(beats * notes_per_beat)

        notes = []
        for i in range(total_notes):
            pitch = pattern[i % len(pattern)]
            notes.append(Note(pitch=pitch, duration=note_duration))

        return notes

    def arpeggiation(self, voicing: Voicing, direction: str = "up", subdivisions: int = 4, beats: float = 1.0) -> List[Note]:
        """Rolled chord in specified direction.

        Args:
            direction: "up", "down", or "alternating"
        """
        if not voicing.pitches:
            return []

        sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())

        if direction == "down":
            sorted_pitches = list(reversed(sorted_pitches))

        # Calculate number of notes and adjust duration to exactly match beats
        total_notes = round(beats * subdivisions)  # Round instead of truncate
        note_duration = beats / total_notes if total_notes > 0 else 0.0

        notes = []
        for i in range(total_notes):
            if direction == "alternating":
                # Alternate between up and down on each repetition
                cycle_pos = i // len(sorted_pitches)
                if cycle_pos % 2 == 0:
                    pitch = sorted_pitches[i % len(sorted_pitches)]
                else:
                    pitch = sorted_pitches[-(i % len(sorted_pitches)) - 1]
            else:
                pitch = sorted_pitches[i % len(sorted_pitches)]

            notes.append(Note(pitch=pitch, duration=note_duration))

        return notes

    def scale_run(self, from_pitch: Pitch, to_pitch: Pitch, key: Key, beats: float) -> List[Note]:
        """Scale passage connecting two pitches.

        Fills the duration with a scale run from from_pitch to to_pitch.
        """
        # Build scale based on key
        scale_intervals = self._get_scale_intervals(key.mode)
        scale_pitches = self._build_scale(key.root, scale_intervals, from_pitch, to_pitch)

        # Find starting and ending positions in scale
        start_idx = self._find_closest_scale_pitch_index(from_pitch, scale_pitches)
        end_idx = self._find_closest_scale_pitch_index(to_pitch, scale_pitches)

        # Create ascending or descending run
        if start_idx <= end_idx:
            run_pitches = scale_pitches[start_idx:end_idx + 1]
        else:
            run_pitches = scale_pitches[end_idx:start_idx + 1]
            run_pitches.reverse()

        if not run_pitches:
            run_pitches = [from_pitch]

        # Distribute duration across the run
        note_duration = beats / len(run_pitches)

        return [Note(pitch=pitch, duration=note_duration) for pitch in run_pitches]

    def sequence(self, motif: List[Note], progression: List[Chord], key: Key) -> List[List[Note]]:
        """Transpose motif through chord progression.

        Returns a list of transposed motifs, one for each chord.
        """
        sequences = []

        for chord in progression:
            # Calculate transposition needed to fit chord
            # Simple approach: transpose to chord root
            if motif and motif[0].pitch:
                chord_root = chord.root()
                motif_root = motif[0].pitch.pitch_class
                transposition = motif_root.interval_to(chord_root)

                # Transpose each note in motif
                transposed_motif = []
                for note in motif:
                    if note.pitch:
                        new_pitch = note.pitch + transposition
                        transposed_motif.append(Note(
                            pitch=new_pitch,
                            duration=note.duration,
                            tie=note.tie,
                            ornament=note.ornament
                        ))
                    else:
                        # Keep rests as-is
                        transposed_motif.append(Note(
                            pitch=None,
                            duration=note.duration
                        ))

                sequences.append(transposed_motif)
            else:
                # If motif is empty or starts with rest, just copy it
                sequences.append(list(motif))

        return sequences

    def walking_bass(self, progression: List[Chord], key: Key, beats_per_chord: float = 1.0) -> List[Note]:
        """Stepwise bass line connecting chord roots via passing tones."""
        if not progression:
            return []

        # Get chord roots as bass notes
        roots = [chord.root() for chord in progression]

        # Convert to bass register pitches (octave 2-3)
        bass_pitches = [Pitch(root, 2) for root in roots]

        notes = []

        for i, bass_pitch in enumerate(bass_pitches):
            if i == len(bass_pitches) - 1:
                # Last chord - just the root
                notes.append(Note(pitch=bass_pitch, duration=beats_per_chord))
            else:
                # Add root + passing tones to next chord
                next_bass = bass_pitches[i + 1]
                interval = bass_pitch.semitones_to(next_bass)

                if abs(interval) <= 2:
                    # Small interval - just play the root
                    notes.append(Note(pitch=bass_pitch, duration=beats_per_chord))
                else:
                    # Large interval - add passing tones
                    note_duration = beats_per_chord / 2  # Root gets half, passing tone gets half
                    notes.append(Note(pitch=bass_pitch, duration=note_duration))

                    # Add a passing tone halfway to next chord
                    passing_pitch = bass_pitch + (interval // 2)
                    notes.append(Note(pitch=passing_pitch, duration=note_duration))

        return notes

    def broken_chord(self, voicing: Voicing, rhythm: List[float]) -> List[Note]:
        """Chord tones in specified rhythmic pattern.

        Args:
            rhythm: List of durations in beats
        """
        if not voicing.pitches or not rhythm:
            return []

        sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())
        notes = []

        for i, duration in enumerate(rhythm):
            pitch = sorted_pitches[i % len(sorted_pitches)]
            notes.append(Note(pitch=pitch, duration=duration))

        return notes

    def ostinato(self, pattern: List[Note], n_bars: int, beats_per_bar: float = 4.0) -> List[Note]:
        """Repeat pattern for n bars.

        The pattern will be repeated/truncated to fit exactly n_bars worth of beats.
        """
        if not pattern:
            return []

        total_beats_needed = n_bars * beats_per_bar
        pattern_duration = sum(note.duration for note in pattern)

        if pattern_duration == 0:
            return []

        notes = []
        current_beats = 0.0

        while current_beats < total_beats_needed:
            for note in pattern:
                remaining_beats = total_beats_needed - current_beats
                if remaining_beats <= 0:
                    break

                # Adjust note duration if it would exceed the bar limit
                duration = min(note.duration, remaining_beats)
                notes.append(Note(
                    pitch=note.pitch,
                    duration=duration,
                    tie=note.tie,
                    ornament=note.ornament
                ))
                current_beats += duration

                if current_beats >= total_beats_needed:
                    break

        return notes

    # ------------------------------------------------------------------ new APIs

    def tremolo_contour(
        self,
        voicing: Voicing,
        voice_idx: int,
        key: Key,
        beats: float = 1.0,
        density: float = 8.0,
    ) -> List[Note]:
        """Tremolo that alternates a chord tone with its diatonic upper neighbor.

        Args:
            density: notes per beat
        """
        if not voicing.pitches:
            return []
        if voice_idx >= len(voicing.pitches):
            raise ValueError(
                f"Voice index {voice_idx} out of range for {len(voicing.pitches)}"
            )
        base = voicing.pitches[voice_idx]
        neighbor = self._diatonic_upper_neighbor(base, key)

        total = max(1, round(beats * density))
        dur = beats / total
        return [
            Note(pitch=(base if i % 2 == 0 else neighbor), duration=dur)
            for i in range(total)
        ]

    def vivaldi_shiver(
        self,
        voicing: Voicing,
        key: Key,
        beats: float = 1.0,
        density: float = 16.0,
        voice_idx: int | None = None,
    ) -> List[Note]:
        """Tight semitone neighbor alternation across a chord tone.

        Voice index defaults to the highest voice (a violinist's "shiver").
        """
        if not voicing.pitches:
            return []
        if voice_idx is None:
            voice_idx = len(voicing.pitches) - 1
        base = voicing.pitches[voice_idx]
        # Semitone above (chromatic neighbor) — Vivaldi-style biting friction.
        neighbor = base + 1
        total = max(1, round(beats * density))
        dur = beats / total
        return [
            Note(pitch=(base if i % 2 == 0 else neighbor), duration=dur)
            for i in range(total)
        ]

    def accomp_pattern(
        self,
        voicing: Voicing,
        rhythm_pattern: Sequence[bool] | tuple[int, int],
        beats: float = 1.0,
        density: float = 4.0,
    ) -> List[Note]:
        """Broken-chord accompaniment driven by a Euclidean rhythm.

        Args:
            rhythm_pattern: either a boolean pattern OR a (pulses, slots) tuple
                            interpreted via euclidean().
            beats: total bar duration in beats.
            density: slots-per-beat resolution (used only when rhythm_pattern
                     is a (pulses, slots) tuple-less plain bool seq).
        """
        if not voicing.pitches:
            return []

        if (
            isinstance(rhythm_pattern, tuple)
            and len(rhythm_pattern) == 2
            and all(isinstance(x, int) for x in rhythm_pattern)
        ):
            pulses, slots = rhythm_pattern
            pattern = euclidean(pulses, slots)
        else:
            pattern = list(rhythm_pattern)

        if not pattern:
            return []

        # Convert boolean pattern → durations spanning `beats` exactly.
        slot_dur = beats / len(pattern)
        durations = to_durations(pattern, slot_duration=slot_dur)
        if not durations:
            return []

        sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())
        notes: List[Note] = []
        for i, dur in enumerate(durations):
            pitch = sorted_pitches[i % len(sorted_pitches)]
            notes.append(Note(pitch=pitch, duration=dur))
        return notes

    def _diatonic_upper_neighbor(self, pitch: Pitch, key: Key) -> Pitch:
        """Find the next scale step above `pitch` in `key`."""
        scale = self._get_scale_intervals(key.mode)
        # All pitch-class members of the key.
        scale_pcs = {key.root.transpose(s).value for s in scale}
        candidate_midi = pitch.midi_number() + 1
        for _ in range(4):  # search up to a major third away
            if candidate_midi % 12 in scale_pcs:
                return Pitch(PitchClass(candidate_midi % 12), candidate_midi // 12 - 1)
            candidate_midi += 1
        return pitch + 2  # fallback: whole step

    def _get_scale_intervals(self, mode: str) -> List[int]:
        """Get semitone intervals for a mode."""
        scales = {
            "major": [0, 2, 4, 5, 7, 9, 11],
            "minor": [0, 2, 3, 5, 7, 8, 10],
            "dorian": [0, 2, 3, 5, 7, 9, 10],
            "phrygian": [0, 1, 3, 5, 7, 8, 10],
            "lydian": [0, 2, 4, 6, 7, 9, 11],
            "mixolydian": [0, 2, 4, 5, 7, 9, 10],
            "locrian": [0, 1, 3, 5, 6, 8, 10],
        }
        return scales.get(mode.lower(), scales["major"])

    def _build_scale(self, root: PitchClass, intervals: List[int],
                     start_pitch: Pitch, end_pitch: Pitch) -> List[Pitch]:
        """Build scale pitches covering the range from start to end pitch."""
        # Determine octave range needed
        start_octave = start_pitch.octave - 1
        end_octave = end_pitch.octave + 1

        scale_pitches = []
        for octave in range(start_octave, end_octave + 1):
            for interval in intervals:
                pc = root.transpose(interval)
                pitch = Pitch(pc, octave)
                if start_pitch.midi_number() - 12 <= pitch.midi_number() <= end_pitch.midi_number() + 12:
                    scale_pitches.append(pitch)

        return sorted(scale_pitches, key=lambda p: p.midi_number())

    def _find_closest_scale_pitch_index(self, target: Pitch, scale_pitches: List[Pitch]) -> int:
        """Find index of closest pitch in scale."""
        if not scale_pitches:
            return 0

        closest_idx = 0
        closest_distance = abs(target.semitones_to(scale_pitches[0]))

        for i, scale_pitch in enumerate(scale_pitches):
            distance = abs(target.semitones_to(scale_pitch))
            if distance < closest_distance:
                closest_distance = distance
                closest_idx = i

        return closest_idx
