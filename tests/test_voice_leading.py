"""Tests for voice leading module."""

import pytest
from tonnetz.core.pitch import PitchClass, Pitch, Chord, Voicing
from tonnetz.core.voice_leading import VoiceLeadingOptimizer, VoiceRange


class TestVoiceRange:
    """Test VoiceRange functionality."""

    def test_creation(self):
        """Test voice range creation."""
        low = Pitch(PitchClass(0), 3)   # C3
        high = Pitch(PitchClass(0), 5)  # C5
        voice_range = VoiceRange(low, high)

        assert voice_range.low == low
        assert voice_range.high == high

    def test_contains(self):
        """Test range containment."""
        low = Pitch(PitchClass(0), 3)   # C3
        high = Pitch(PitchClass(0), 5)  # C5
        voice_range = VoiceRange(low, high)

        # Test pitch within range
        middle = Pitch(PitchClass(7), 4)  # G4
        assert voice_range.contains(middle)

        # Test pitch below range
        too_low = Pitch(PitchClass(0), 2)  # C2
        assert not voice_range.contains(too_low)

        # Test pitch above range
        too_high = Pitch(PitchClass(0), 6)  # C6
        assert not voice_range.contains(too_high)

        # Test boundary cases
        assert voice_range.contains(low)
        assert voice_range.contains(high)


class TestVoiceLeadingOptimizer:
    """Test VoiceLeadingOptimizer functionality."""

    def setup_method(self):
        """Set up test fixtures."""
        self.optimizer = VoiceLeadingOptimizer(4)

    def test_creation(self):
        """Test optimizer creation."""
        assert self.optimizer.n_voices == 4

    def test_realize_chord(self):
        """Test chord realization."""
        c_major = Chord.major(PitchClass(0))
        range_low = Pitch(PitchClass(0), 3)   # C3
        range_high = Pitch(PitchClass(0), 6)  # C6

        voicings = self.optimizer.realize(c_major, 3, range_low, range_high, max_voicings=10)

        assert len(voicings) > 0
        assert all(len(v.pitches) == 3 for v in voicings)

        # Check that all voicings contain only chord tones
        for voicing in voicings:
            chord_from_voicing = voicing.chord()
            assert chord_from_voicing.is_subset_of(c_major)

    def test_optimal_path(self):
        """Test optimal path finding between voicings."""
        c_major = Chord.major(PitchClass(0))
        f_major = Chord.major(PitchClass(5))

        range_low = Pitch(PitchClass(0), 3)   # C3
        range_high = Pitch(PitchClass(0), 6)  # C6

        c_voicings = self.optimizer.realize(c_major, 3, range_low, range_high, max_voicings=5)
        f_voicings = self.optimizer.realize(f_major, 3, range_low, range_high, max_voicings=5)

        if c_voicings and f_voicings:
            best_c, best_f, movement = self.optimizer.optimal_path(c_voicings, f_voicings)

            assert best_c in c_voicings
            assert best_f in f_voicings
            assert movement >= 0  # Movement should be non-negative

    def test_realize_progression(self):
        """Test realizing a chord progression."""
        chords = [
            Chord.major(PitchClass(0)),   # C major
            Chord.major(PitchClass(5)),   # F major
            Chord.major(PitchClass(7)),   # G major
            Chord.major(PitchClass(0)),   # C major
        ]

        voicings = self.optimizer.realize_progression(chords)

        assert len(voicings) == len(chords)

        # Check that each voicing corresponds to the right chord
        for voicing, expected_chord in zip(voicings, chords):
            voicing_chord = voicing.chord()
            # The voicing should contain the chord tones (might have doublings)
            assert voicing_chord.is_subset_of(expected_chord) or expected_chord.pitch_classes.issubset(voicing_chord.pitch_classes)

    def test_check_parallels(self):
        """Test parallel motion detection."""
        # Create two voicings with parallel fifths
        voicing1 = Voicing([
            Pitch(PitchClass(0), 4),   # C4
            Pitch(PitchClass(7), 4),   # G4
        ])

        voicing2 = Voicing([
            Pitch(PitchClass(2), 4),   # D4  (up 2 semitones)
            Pitch(PitchClass(9), 4),   # A4  (up 2 semitones)
        ])

        parallels = self.optimizer.check_parallels(voicing1, voicing2)

        # Should detect parallel fifths
        assert len(parallels) > 0
        assert any("fifth" in parallel.lower() for parallel in parallels)

    def test_satb_ranges(self):
        """Test SATB voice ranges (index 0 = bass → index 3 = soprano)."""
        ranges = self.optimizer.SATB_RANGES

        assert len(ranges) == 4

        # Index 0 is bass (lowest), index 3 is soprano (highest)
        bass_low = ranges[0].low.midi_number()
        soprano_high = ranges[3].high.midi_number()

        assert soprano_high > bass_low

        # Each successive voice should sit higher than the previous
        for i in range(len(ranges) - 1):
            assert ranges[i].low.midi_number() <= ranges[i + 1].low.midi_number()
            assert ranges[i].high.midi_number() <= ranges[i + 1].high.midi_number()

    def test_voice_crossing_detection(self):
        """Test detection of voice crossing issues."""
        # This is a simplified test - real implementation would be more complex
        c_major = Chord.major(PitchClass(0))
        range_low = Pitch(PitchClass(0), 3)
        range_high = Pitch(PitchClass(0), 6)

        voicings = self.optimizer.realize(c_major, 4, range_low, range_high, max_voicings=5)

        # All generated voicings should have proper voice ordering
        for voicing in voicings:
            for i in range(len(voicing.pitches) - 1):
                # Each voice should be lower than or equal to the next
                assert (voicing.pitches[i].midi_number() <=
                       voicing.pitches[i + 1].midi_number())

    def test_empty_input(self):
        """Test handling of empty input."""
        empty_progression = self.optimizer.realize_progression([])
        assert empty_progression == []

    def test_single_chord_progression(self):
        """Test progression with single chord."""
        c_major = Chord.major(PitchClass(0))
        progression = self.optimizer.realize_progression([c_major])

        assert len(progression) == 1
        voicing_chord = progression[0].chord()
        assert c_major.pitch_classes.issubset(voicing_chord.pitch_classes)

    def test_large_intervals(self):
        """Test handling of large intervals in voice leading."""
        # Create chords that are far apart
        c_major = Chord.major(PitchClass(0))    # C major
        fs_major = Chord.major(PitchClass(6))   # F# major (tritone away)

        progression = self.optimizer.realize_progression([c_major, fs_major])

        assert len(progression) == 2

        # Calculate movement
        movement = progression[0].total_movement_to(progression[1])

        # Should find a reasonable voice leading even for distant chords
        assert movement < 100  # Arbitrary reasonable upper bound

    def test_repeated_chords(self):
        """Test handling of repeated chords."""
        c_major = Chord.major(PitchClass(0))
        progression = self.optimizer.realize_progression([c_major, c_major, c_major])

        assert len(progression) == 3

        # Movement between identical chords should be minimal
        movement1 = progression[0].total_movement_to(progression[1])
        movement2 = progression[1].total_movement_to(progression[2])

        assert movement1 == 0 or movement1 < 5  # Minimal movement
        assert movement2 == 0 or movement2 < 5