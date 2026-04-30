"""Tests for pitch module."""

import pytest
from tonnetz.core.pitch import PitchClass, Pitch, Interval, Chord, Voicing


class TestPitchClass:
    """Test PitchClass functionality."""

    def test_creation(self):
        """Test basic pitch class creation."""
        pc = PitchClass(0)
        assert pc.value == 0

        pc = PitchClass(13)  # Should wrap to 1
        assert pc.value == 1

        pc = PitchClass(-1)  # Should wrap to 11
        assert pc.value == 11

    def test_transpose(self):
        """Test transposition."""
        pc = PitchClass(0)  # C
        assert pc.transpose(7).value == 7  # G
        assert pc.transpose(12).value == 0  # C (octave)

    def test_invert(self):
        """Test inversion."""
        pc = PitchClass(0)  # C
        assert pc.invert().value == 0  # C

        pc = PitchClass(7)  # G
        assert pc.invert().value == 5  # F

    def test_interval_to(self):
        """Test interval calculation."""
        c = PitchClass(0)
        g = PitchClass(7)
        assert c.interval_to(g) == 7
        assert g.interval_to(c) == 5  # G to C ascending

    def test_name(self):
        """Test note names."""
        assert PitchClass(0).name() == "C"
        assert PitchClass(1).name() == "C#"
        assert PitchClass(1).name(prefer_flat=True) == "Db"

    def test_from_name(self):
        """Test creation from name."""
        assert PitchClass.from_name("C").value == 0
        assert PitchClass.from_name("C#").value == 1
        assert PitchClass.from_name("Db").value == 1


class TestPitch:
    """Test Pitch functionality."""

    def test_creation(self):
        """Test pitch creation."""
        pitch = Pitch(PitchClass(0), 4)  # C4
        assert pitch.pitch_class.value == 0
        assert pitch.octave == 4

    def test_midi_number(self):
        """Test MIDI number calculation."""
        c4 = Pitch(PitchClass(0), 4)
        assert c4.midi_number() == 60

        a4 = Pitch(PitchClass(9), 4)
        assert a4.midi_number() == 69

    def test_frequency(self):
        """Test frequency calculation."""
        a4 = Pitch(PitchClass(9), 4)
        assert abs(a4.frequency() - 440.0) < 0.01

    def test_arithmetic(self):
        """Test pitch arithmetic."""
        c4 = Pitch(PitchClass(0), 4)
        c5 = c4 + 12  # Add octave
        assert c5.octave == 5
        assert c5.pitch_class.value == 0


class TestChord:
    """Test Chord functionality."""

    def test_major_chord(self):
        """Test major chord creation."""
        c_major = Chord.major(PitchClass(0))
        expected = {PitchClass(0), PitchClass(4), PitchClass(7)}
        assert c_major.pitch_classes == expected

    def test_minor_chord(self):
        """Test minor chord creation."""
        a_minor = Chord.minor(PitchClass(9))
        expected = {PitchClass(9), PitchClass(0), PitchClass(4)}
        assert a_minor.pitch_classes == expected

    def test_chord_quality(self):
        """Test chord quality detection."""
        c_major = Chord.major(PitchClass(0))
        assert c_major.quality() == "major"

        a_minor = Chord.minor(PitchClass(9))
        assert a_minor.quality() == "minor"

    def test_chord_root(self):
        """Test chord root detection."""
        c_major = Chord.major(PitchClass(0))
        assert c_major.root().value == 0

    def test_chord_inversion(self):
        """Test chord inversions."""
        c_major = Chord.major(PitchClass(0))
        first_inversion = c_major.inversion(1)
        assert first_inversion[0].value == 4  # E in bass


class TestVoicing:
    """Test Voicing functionality."""

    def test_creation(self):
        """Test voicing creation."""
        pitches = [
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
        ]
        voicing = Voicing(pitches)
        assert len(voicing.pitches) == 3

    def test_movement_calculation(self):
        """Test voice movement calculation."""
        voicing1 = Voicing([
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
        ])

        voicing2 = Voicing([
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(9), 4),  # A4
        ])

        # G to A = 2 semitones
        assert voicing1.total_movement_to(voicing2) == 2
        assert voicing1.smooth_movement_to(voicing2) == 2

    def test_chord_extraction(self):
        """Test extracting chord from voicing."""
        voicing = Voicing([
            Pitch(PitchClass(0), 4),  # C4
            Pitch(PitchClass(4), 4),  # E4
            Pitch(PitchClass(7), 4),  # G4
        ])

        chord = voicing.chord()
        expected_pcs = {PitchClass(0), PitchClass(4), PitchClass(7)}
        assert chord.pitch_classes == expected_pcs