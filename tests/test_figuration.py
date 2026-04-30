"""Tests for figuration patterns."""

import pytest
from tonnetz.generators.figuration import FigurationEngine
from tonnetz.core.pitch import Pitch, PitchClass, Chord, Voicing
from tonnetz.core.score import Key, Note


class TestFigurationEngine:
    """Test all figuration patterns."""

    def setup_method(self):
        """Set up test fixtures."""
        self.engine = FigurationEngine()

        # Create test voicing - C major triad
        self.c_major_voicing = Voicing((
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
        ))

        # Create test key
        self.c_major_key = Key(PitchClass(0), "major")

    def test_tremolo(self):
        """Test tremolo figuration."""
        # Test basic tremolo on first voice
        notes = self.engine.tremolo(self.c_major_voicing, voice_idx=0, subdivisions=4, beats=1.0)

        # Should have 4 notes (4 subdivisions per beat)
        assert len(notes) == 4

        # All notes should be the same pitch (C4)
        expected_pitch = Pitch(PitchClass(0), 4)
        for note in notes:
            assert note.pitch == expected_pitch
            assert note.duration == 0.25  # 1 beat / 4 subdivisions

        # Test different subdivisions
        notes = self.engine.tremolo(self.c_major_voicing, voice_idx=1, subdivisions=8, beats=2.0)
        assert len(notes) == 16  # 8 subdivisions * 2 beats
        assert all(note.duration == 0.125 for note in notes)  # 1/8 beat each

    def test_tremolo_invalid_voice(self):
        """Test tremolo with invalid voice index."""
        with pytest.raises(ValueError, match="Voice index .* out of range"):
            self.engine.tremolo(self.c_major_voicing, voice_idx=5)

    def test_alberti(self):
        """Test Alberti bass pattern."""
        notes = self.engine.alberti(self.c_major_voicing, beats=1.0)

        # Should have 4 notes (standard 16th note pattern)
        assert len(notes) == 4

        # Pattern should be bottom-top-middle-top (C-G-E-G for C major)
        expected_pitches = [
            Pitch(PitchClass(0), 4),  # C (bottom)
            Pitch(PitchClass(7), 4),  # G (top)
            Pitch(PitchClass(4), 4),  # E (middle)
            Pitch(PitchClass(7), 4),  # G (top)
        ]

        for i, note in enumerate(notes):
            assert note.pitch == expected_pitches[i]
            assert note.duration == 0.25

        # Test with longer duration
        notes = self.engine.alberti(self.c_major_voicing, beats=2.0)
        assert len(notes) == 8  # 2 full cycles

    def test_alberti_insufficient_voices(self):
        """Test Alberti with insufficient voices."""
        # Create voicing with only 2 voices
        small_voicing = Voicing((
            Pitch(PitchClass(0), 4),
            Pitch(PitchClass(4), 4),
        ))

        with pytest.raises(ValueError, match="Alberti bass requires at least 3 voices"):
            self.engine.alberti(small_voicing)

    def test_arpeggiation_up(self):
        """Test upward arpeggiation."""
        notes = self.engine.arpeggiation(self.c_major_voicing, direction="up", subdivisions=4, beats=1.0)

        assert len(notes) == 4
        assert all(note.duration == 0.25 for note in notes)

        # Should cycle through pitches in ascending order
        expected_cycle = [
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
            Pitch(PitchClass(0), 4),  # C4 again
        ]

        for i, note in enumerate(notes):
            assert note.pitch == expected_cycle[i]

    def test_arpeggiation_down(self):
        """Test downward arpeggiation."""
        notes = self.engine.arpeggiation(self.c_major_voicing, direction="down", subdivisions=3, beats=1.0)

        assert len(notes) == 3

        # Should cycle through pitches in descending order
        expected_cycle = [
            Pitch(PitchClass(7), 4),  # G4 (highest)
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(0), 4),  # C4 (lowest)
        ]

        for i, note in enumerate(notes):
            assert note.pitch == expected_cycle[i]

    def test_arpeggiation_alternating(self):
        """Test alternating arpeggiation."""
        notes = self.engine.arpeggiation(self.c_major_voicing, direction="alternating", subdivisions=3, beats=2.0)

        assert len(notes) == 6

        # First cycle up, second cycle down
        expected_cycle = [
            Pitch(PitchClass(0), 4),  # C4 (up)
            Pitch(PitchClass(4), 4),  # E4 (up)
            Pitch(PitchClass(7), 4),  # G4 (up)
            Pitch(PitchClass(7), 4),  # G4 (down, starting from top)
            Pitch(PitchClass(4), 4),  # E4 (down)
            Pitch(PitchClass(0), 4),  # C4 (down)
        ]

        for i, note in enumerate(notes):
            assert note.pitch == expected_cycle[i]

    def test_scale_run(self):
        """Test scale run generation."""
        from_pitch = Pitch(PitchClass(0), 4)  # C4
        to_pitch = Pitch(PitchClass(0), 5)    # C5

        notes = self.engine.scale_run(from_pitch, to_pitch, self.c_major_key, beats=1.0)

        # Should have notes ascending from C4 to C5
        assert len(notes) > 1
        assert notes[0].pitch == from_pitch
        assert notes[-1].pitch == to_pitch

        # All notes should have equal duration
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - 1.0) < 0.01  # Allow small floating point error

        # Should be ascending
        for i in range(len(notes) - 1):
            assert notes[i].pitch.midi_number() <= notes[i + 1].pitch.midi_number()

    def test_sequence(self):
        """Test motif sequencing."""
        # Create a simple motif (two quarter notes)
        motif = [
            Note(pitch=Pitch(PitchClass(0), 4), duration=0.5),  # C4
            Note(pitch=Pitch(PitchClass(4), 4), duration=0.5),  # E4
        ]

        # Create chord progression
        progression = [
            Chord.major(PitchClass(0)),  # C major
            Chord.major(PitchClass(7)),  # G major
        ]

        sequences = self.engine.sequence(motif, progression, self.c_major_key)

        assert len(sequences) == 2  # One sequence per chord

        # Each sequence should have same number of notes as motif
        for seq in sequences:
            assert len(seq) == 2

        # First sequence should be transposed to C (no change)
        assert sequences[0][0].pitch == Pitch(PitchClass(0), 4)
        assert sequences[0][1].pitch == Pitch(PitchClass(4), 4)

        # Second sequence should be transposed to G (up 7 semitones)
        assert sequences[1][0].pitch == Pitch(PitchClass(7), 4)
        assert sequences[1][1].pitch == Pitch(PitchClass(11), 4)  # B4

    def test_walking_bass(self):
        """Test walking bass line."""
        progression = [
            Chord.major(PitchClass(0)),  # C major
            Chord.major(PitchClass(5)),  # F major
            Chord.major(PitchClass(7)),  # G major
            Chord.major(PitchClass(0)),  # C major
        ]

        notes = self.engine.walking_bass(progression, self.c_major_key, beats_per_chord=1.0)

        assert len(notes) > len(progression)  # Should have passing tones

        # First note should be low C (chord root in bass register)
        assert notes[0].pitch.pitch_class == PitchClass(0)
        assert notes[0].pitch.octave == 2

        # Total duration should equal progression length * beats_per_chord
        total_duration = sum(note.duration for note in notes)
        expected_duration = len(progression) * 1.0
        assert abs(total_duration - expected_duration) < 0.01

    def test_broken_chord(self):
        """Test broken chord figuration."""
        rhythm = [0.25, 0.25, 0.5]  # 16th, 16th, quarter

        notes = self.engine.broken_chord(self.c_major_voicing, rhythm)

        assert len(notes) == 3

        # Should cycle through chord tones with specified rhythm
        assert notes[0].duration == 0.25
        assert notes[1].duration == 0.25
        assert notes[2].duration == 0.5

        # Should use chord tones in order (C, E, G)
        expected_pitches = [
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
        ]

        for i, note in enumerate(notes):
            assert note.pitch == expected_pitches[i]

    def test_ostinato(self):
        """Test ostinato pattern repetition."""
        # Create pattern that lasts 1 beat
        pattern = [
            Note(pitch=Pitch(PitchClass(0), 4), duration=0.5),  # C4 half beat
            Note(pitch=Pitch(PitchClass(4), 4), duration=0.5),  # E4 half beat
        ]

        # Repeat for 2 bars (8 beats)
        notes = self.engine.ostinato(pattern, n_bars=2, beats_per_bar=4.0)

        # Should repeat pattern 8 times
        assert len(notes) == 16  # 8 repetitions * 2 notes per repetition

        # Check pattern repetition
        for i in range(0, len(notes), 2):
            assert notes[i].pitch == Pitch(PitchClass(0), 4)
            assert notes[i + 1].pitch == Pitch(PitchClass(4), 4)

        # Total duration should be exactly 8 beats
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - 8.0) < 0.01

    def test_ostinato_truncation(self):
        """Test ostinato pattern truncation when it doesn't fit exactly."""
        # Create pattern that lasts 1.5 beats
        pattern = [
            Note(pitch=Pitch(PitchClass(0), 4), duration=1.0),   # C4 whole beat
            Note(pitch=Pitch(PitchClass(4), 4), duration=0.5),   # E4 half beat
        ]

        # Try to fit in 1 bar (4 beats) - should be truncated
        notes = self.engine.ostinato(pattern, n_bars=1, beats_per_bar=4.0)

        # Total duration should be exactly 4 beats
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - 4.0) < 0.01

        # Last note should be truncated to fit
        assert len(notes) == 5  # 2 full patterns + 1 truncated note

    def test_empty_inputs(self):
        """Test handling of empty inputs."""
        empty_voicing = Voicing(())

        # Empty voicing should return empty list
        assert self.engine.arpeggiation(empty_voicing) == []

        # Empty pattern should return empty list
        assert self.engine.ostinato([], n_bars=1) == []

        # Empty chord progression should return empty list
        assert self.engine.walking_bass([], self.c_major_key) == []

    def test_duration_accuracy(self):
        """Test that all patterns produce accurate total durations."""
        beats = 2.5

        # Test tremolo duration accuracy
        notes = self.engine.tremolo(self.c_major_voicing, voice_idx=0, subdivisions=4, beats=beats)
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - beats) < 0.01

        # Test alberti duration accuracy
        notes = self.engine.alberti(self.c_major_voicing, beats=beats)
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - beats) < 0.01

        # Test arpeggiation duration accuracy
        notes = self.engine.arpeggiation(self.c_major_voicing, subdivisions=3, beats=beats)
        total_duration = sum(note.duration for note in notes)
        assert abs(total_duration - beats) < 0.01