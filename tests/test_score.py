"""Tests for score data structures."""

import pytest
import json
from tonnetz.core.score import Score, Section, Bar, Voice, Note, DynamicMark, Key, Instrument
from tonnetz.core.pitch import Pitch, PitchClass


class TestKey:
    """Test Key class."""

    def test_creation(self):
        """Test key creation."""
        key = Key(PitchClass(0), "major")
        assert key.root == PitchClass(0)
        assert key.mode == "major"
        assert str(key) == "C major"

    def test_to_dict(self):
        """Test key serialization."""
        key = Key(PitchClass(7), "minor")
        data = key.to_dict()
        assert data == {"root": "G", "mode": "minor"}


class TestDynamicMark:
    """Test DynamicMark class."""

    def test_creation(self):
        """Test dynamic mark creation."""
        mark = DynamicMark(1.5, "ff")
        assert mark.beat_offset == 1.5
        assert mark.marking == "ff"

    def test_to_dict(self):
        """Test dynamic mark serialization."""
        mark = DynamicMark(2.0, "crescendo")
        data = mark.to_dict()
        assert data == {"beat": 2.0, "marking": "crescendo"}


class TestNote:
    """Test Note class."""

    def test_creation(self):
        """Test note creation."""
        pitch = Pitch(PitchClass(0), 4)
        note = Note(pitch=pitch, duration=0.5, tie=True, ornament="trill")
        assert note.pitch == pitch
        assert note.duration == 0.5
        assert note.tie is True
        assert note.ornament == "trill"
        assert not note.is_rest

    def test_rest(self):
        """Test rest creation."""
        rest = Note(pitch=None, duration=1.0)
        assert rest.pitch is None
        assert rest.duration == 1.0
        assert rest.is_rest

    def test_to_dict(self):
        """Test note serialization."""
        pitch = Pitch(PitchClass(4), 5)
        note = Note(pitch=pitch, duration=0.25, ornament="mordent")
        data = note.to_dict()

        assert data["duration"] == 0.25
        assert data["ornament"] == "mordent"
        assert data["pitch"]["name"] == "E5"


class TestVoice:
    """Test Voice class."""

    def test_creation(self):
        """Test voice creation."""
        voice = Voice()
        assert voice.notes == []
        assert voice.dynamics == []
        assert voice.articulations == []

    def test_add_note(self):
        """Test adding notes to voice."""
        voice = Voice()
        pitch = Pitch(PitchClass(0), 4)

        voice.add_note(pitch, 0.5)
        assert len(voice.notes) == 1
        assert voice.notes[0].pitch == pitch
        assert voice.notes[0].duration == 0.5

    def test_add_rest(self):
        """Test adding rests to voice."""
        voice = Voice()
        voice.add_rest(1.0)

        assert len(voice.notes) == 1
        assert voice.notes[0].is_rest
        assert voice.notes[0].duration == 1.0

    def test_total_duration(self):
        """Test total duration calculation."""
        voice = Voice()
        pitch = Pitch(PitchClass(0), 4)

        voice.add_note(pitch, 0.5)
        voice.add_rest(0.25)
        voice.add_note(pitch, 1.0)

        assert voice.total_duration() == 1.75

    def test_clear(self):
        """Test clearing voice."""
        voice = Voice()
        pitch = Pitch(PitchClass(0), 4)

        voice.add_note(pitch, 0.5)
        voice.dynamics.append(DynamicMark(0, "p"))
        voice.articulations.append("staccato")

        voice.clear()

        assert voice.notes == []
        assert voice.dynamics == []
        assert voice.articulations == []

    def test_to_dict(self):
        """Test voice serialization."""
        voice = Voice()
        pitch = Pitch(PitchClass(0), 4)

        voice.add_note(pitch, 0.5)
        voice.dynamics.append(DynamicMark(0, "p"))
        voice.articulations.append("legato")

        data = voice.to_dict()
        assert len(data["notes"]) == 1
        assert len(data["dynamics"]) == 1
        assert data["articulations"] == ["legato"]


class TestBar:
    """Test Bar class."""

    def test_creation(self):
        """Test bar creation."""
        bar = Bar(number=1)
        assert bar.number == 1
        assert bar.voices == {}

    def test_add_voice(self):
        """Test adding voice to bar."""
        bar = Bar(number=1)
        voice = bar.add_voice("violin")

        assert "violin" in bar.voices
        assert isinstance(bar.voices["violin"], Voice)
        assert bar.get_voice("violin") is voice

    def test_get_voice(self):
        """Test getting voice from bar."""
        bar = Bar(number=1)
        bar.add_voice("violin")

        voice = bar.get_voice("violin")
        assert voice is not None

        missing_voice = bar.get_voice("cello")
        assert missing_voice is None

    def test_remove_voice(self):
        """Test removing voice from bar."""
        bar = Bar(number=1)
        bar.add_voice("violin")

        assert "violin" in bar.voices

        bar.remove_voice("violin")
        assert "violin" not in bar.voices

        # Removing non-existent voice should not raise error
        bar.remove_voice("cello")

    def test_to_dict(self):
        """Test bar serialization."""
        bar = Bar(number=5)
        voice = bar.add_voice("violin")
        voice.add_note(Pitch(PitchClass(0), 4), 1.0)

        data = bar.to_dict()
        assert data["number"] == 5
        assert "violin" in data["voices"]


class TestSection:
    """Test Section class."""

    def test_creation(self):
        """Test section creation."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key, tempo=120, character="lyrical")

        assert section.name == "A"
        assert section.key == key
        assert section.tempo == 120
        assert section.character == "lyrical"
        assert section.time_signature == (4, 4)
        assert section.bars == []

    def test_add_bars(self):
        """Test adding bars to section."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key)

        section.add_bars(4)
        assert len(section.bars) == 4

        # Bar numbers should start at 1
        for i, bar in enumerate(section.bars):
            assert bar.number == i + 1

    def test_get_bar(self):
        """Test getting bar by number."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key)
        section.add_bars(3)

        # Valid bar numbers (1-indexed)
        bar1 = section.get_bar(1)
        assert bar1 is not None
        assert bar1.number == 1

        bar3 = section.get_bar(3)
        assert bar3 is not None
        assert bar3.number == 3

        # Invalid bar numbers
        assert section.get_bar(0) is None
        assert section.get_bar(4) is None

    def test_total_bars(self):
        """Test total bar count."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key)

        assert section.total_bars() == 0

        section.add_bars(8)
        assert section.total_bars() == 8

    def test_total_beats(self):
        """Test total beat calculation."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key, time_signature=(4, 4))
        section.add_bars(2)

        # 2 bars * 4 beats per bar = 8 beats
        assert section.total_beats() == 8.0

        # Test different time signature
        section.time_signature = (3, 8)
        # 3/8 = 3 eighth notes = 1.5 quarter note beats per bar
        # 2 bars * 1.5 beats = 3 beats
        assert section.total_beats() == 3.0

    def test_get_voice_range(self):
        """Test getting voice notes across bar range."""
        key = Key(PitchClass(0), "major")
        section = Section(name="A", key=key)
        section.add_bars(3)

        # Add notes to violin voice in bars 1 and 3
        pitch1 = Pitch(PitchClass(0), 4)
        pitch2 = Pitch(PitchClass(4), 4)

        section.bars[0].add_voice("violin").add_note(pitch1, 1.0)
        section.bars[2].add_voice("violin").add_note(pitch2, 0.5)

        # Get notes from bars 1-3
        notes = section.get_voice_range("violin", 1, 3)
        assert len(notes) == 2
        assert notes[0].pitch == pitch1
        assert notes[1].pitch == pitch2

        # Get notes from non-existent voice
        empty_notes = section.get_voice_range("cello", 1, 3)
        assert empty_notes == []

    def test_to_dict(self):
        """Test section serialization."""
        key = Key(PitchClass(7), "minor")
        section = Section(name="B", key=key, tempo=140, character="dramatic")
        section.add_bars(2)

        data = section.to_dict()
        assert data["name"] == "B"
        assert data["key"]["root"] == "G"
        assert data["tempo"] == 140
        assert data["character"] == "dramatic"
        assert data["total_bars"] == 2


class TestInstrument:
    """Test Instrument class."""

    def test_creation(self):
        """Test instrument creation."""
        instr = Instrument(name="Violin I", family="strings", clef="treble")
        assert instr.name == "Violin I"
        assert instr.family == "strings"
        assert instr.clef == "treble"

    def test_to_dict(self):
        """Test instrument serialization."""
        instr = Instrument(name="Cello", family="strings", clef="bass")
        data = instr.to_dict()
        assert data == {"name": "Cello", "family": "strings", "clef": "bass"}


class TestScore:
    """Test Score class."""

    def test_creation(self):
        """Test score creation."""
        score = Score(title="Test Piece")
        assert score.title == "Test Piece"
        assert score.key == Key(PitchClass(0), "major")
        assert score.tempo == 120
        assert score.time_signature == (4, 4)
        assert score.instruments == []
        assert score.sections == []

    def test_add_section(self):
        """Test adding sections."""
        score = Score()

        # Add section with default key/tempo
        section1 = score.add_section("A", bars=8)
        assert section1.name == "A"
        assert section1.total_bars() == 8
        assert section1.key == score.key
        assert section1.tempo == score.tempo

        # Add section with custom key/tempo
        custom_key = Key(PitchClass(7), "minor")
        section2 = score.add_section("B", bars=4, key=custom_key, tempo=140, character="stormy")
        assert section2.name == "B"
        assert section2.key == custom_key
        assert section2.tempo == 140
        assert section2.character == "stormy"

        assert len(score.sections) == 2

    def test_get_section(self):
        """Test getting section by name."""
        score = Score()
        score.add_section("A", bars=4)

        section = score.get_section("A")
        assert section is not None
        assert section.name == "A"

        missing_section = score.get_section("Z")
        assert missing_section is None

    def test_remove_section(self):
        """Test removing section."""
        score = Score()
        score.add_section("A", bars=4)
        score.add_section("B", bars=4)

        assert len(score.sections) == 2

        # Remove existing section
        result = score.remove_section("A")
        assert result is True
        assert len(score.sections) == 1
        assert score.sections[0].name == "B"

        # Remove non-existent section
        result = score.remove_section("Z")
        assert result is False

    def test_reorder_sections(self):
        """Test reordering sections."""
        score = Score()
        score.add_section("A", bars=4)
        score.add_section("B", bars=4)
        score.add_section("C", bars=4)

        # Reorder
        score.reorder_sections(["C", "A", "B"])

        names = [s.name for s in score.sections]
        assert names == ["C", "A", "B"]

        # Reorder with missing section (should be ignored)
        score.reorder_sections(["B", "Z", "A", "C"])
        names = [s.name for s in score.sections]
        assert names == ["B", "A", "C"]

    def test_total_bars(self):
        """Test total bar count across sections."""
        score = Score()
        assert score.total_bars() == 0

        score.add_section("A", bars=8)
        score.add_section("B", bars=4)
        assert score.total_bars() == 12

    def test_add_instrument(self):
        """Test adding instruments."""
        score = Score()

        violin = score.add_instrument("Violin", "strings", "treble")
        assert violin.name == "Violin"
        assert len(score.instruments) == 1

        cello = score.add_instrument("Cello", "strings", "bass")
        assert len(score.instruments) == 2

    def test_get_instrument_names(self):
        """Test getting instrument names."""
        score = Score()
        assert score.get_instrument_names() == []

        score.add_instrument("Violin", "strings")
        score.add_instrument("Cello", "strings")

        names = score.get_instrument_names()
        assert names == ["Violin", "Cello"]

    def test_to_dict(self):
        """Test score serialization."""
        score = Score(title="Test Piece", tempo=140)
        score.add_section("A", bars=4)
        score.add_instrument("Violin", "strings")

        data = score.to_dict()
        assert data["title"] == "Test Piece"
        assert data["tempo"] == 140
        assert len(data["sections"]) == 1
        assert len(data["instruments"]) == 1
        assert data["total_bars"] == 4

    def test_to_json(self):
        """Test JSON serialization."""
        score = Score(title="JSON Test")
        score.add_section("A", bars=2)

        json_str = score.to_json()
        # Should be valid JSON
        data = json.loads(json_str)
        assert data["title"] == "JSON Test"

    def test_summary(self):
        """Test human-readable summary."""
        score = Score(title="Summary Test", tempo=132)
        key = Key(PitchClass(5), "minor")
        score.key = key
        score.add_section("Intro", bars=4, tempo=120)
        score.add_section("Main", bars=8)
        score.add_instrument("Violin", "strings")

        summary = score.summary()
        assert "Summary Test" in summary
        assert "F minor" in summary
        assert "132 BPM" in summary
        assert "Violin" in summary
        assert "Intro (4 bars" in summary
        assert "Main (8 bars" in summary
        assert "Total bars: 12" in summary


class TestScoreIntegration:
    """Integration tests for score components working together."""

    def test_full_score_workflow(self):
        """Test a complete score creation workflow."""
        # Create score
        score = Score(title="Integration Test", tempo=120)
        key = Key(PitchClass(0), "major")
        score.key = key

        # Add instruments
        violin = score.add_instrument("Violin", "strings", "treble")
        cello = score.add_instrument("Cello", "strings", "bass")

        # Add section
        section = score.add_section("A", bars=2, character="lyrical")

        # Add musical content
        for bar_num in range(1, 3):
            bar = section.get_bar(bar_num)

            # Add violin melody
            violin_voice = bar.add_voice("Violin")
            violin_voice.add_note(Pitch(PitchClass(0), 5), 0.5)  # C5
            violin_voice.add_note(Pitch(PitchClass(4), 5), 0.5)  # E5
            violin_voice.dynamics.append(DynamicMark(0, "p"))

            # Add cello bass
            cello_voice = bar.add_voice("Cello")
            cello_voice.add_note(Pitch(PitchClass(0), 3), 1.0)  # C3

        # Verify structure
        assert len(score.sections) == 1
        assert len(score.instruments) == 2
        assert score.total_bars() == 2

        # Verify content
        violin_notes = section.get_voice_range("Violin", 1, 2)
        assert len(violin_notes) == 4  # 2 notes per bar * 2 bars

        # Test serialization
        data = score.to_dict()
        assert data["title"] == "Integration Test"
        assert len(data["sections"]) == 1
        assert len(data["instruments"]) == 2