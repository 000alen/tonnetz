"""Tests for SymphonyComposer + ScoreExporter integration."""

import pytest

from tonnetz.composers.symphony import SymphonyComposer
from tonnetz.engine import CompositionEngine


@pytest.fixture(scope="module")
def composed_score():
    sc = SymphonyComposer(key_root="F", mode="minor", seed_motif=(0, 3, 7, 5, 3))
    return sc.compose("Math Symphony in F minor")


class TestSymphonyStructure:
    def test_four_movements(self, composed_score):
        # We expect 15 sections total (3 sonata + 4 variations + 3 scherzo + 5 rondo).
        names = [s.name for s in composed_score.sections]
        assert any(n.startswith("I-Allegro") for n in names)
        assert any(n.startswith("II-Adagio") for n in names)
        assert any(n.startswith("III-Scherzo") for n in names)
        assert any(n.startswith("IV-Presto") for n in names)

    def test_instruments_complete(self, composed_score):
        names = composed_score.get_instrument_names()
        assert "Solo Violin" in names
        assert "Violin I" in names
        assert "Violin II" in names
        assert "Viola" in names
        assert "Cello" in names

    def test_every_bar_has_voices(self, composed_score):
        for section in composed_score.sections:
            for bar in section.bars:
                # Solo + 4 quartet voices = 5
                assert len(bar.voices) >= 5

    def test_per_bar_durations(self, composed_score):
        # Each instrument's bar should sum to ~4 beats (4/4 time)
        for section in composed_score.sections[:4]:  # sample
            for bar in section.bars:
                for instr, voice in bar.voices.items():
                    total = sum(n.duration for n in voice.notes)
                    assert total == pytest.approx(4.0, abs=0.05), (
                        f"{instr} in {section.name} bar {bar.number}: {total}"
                    )


class TestExporter:
    def test_lilypond_emits_midi_instruments(self, composed_score):
        eng = CompositionEngine(title=composed_score.title, key_root="F",
                                key_mode="minor", tempo=132)
        eng.score = composed_score
        ly = eng.score_to_lilypond()
        assert "midiInstrument" in ly
        assert "violin" in ly
        assert "viola" in ly
        assert "cello" in ly

    def test_lilypond_handles_section_changes(self, composed_score):
        eng = CompositionEngine(title=composed_score.title, key_root="F",
                                key_mode="minor", tempo=132)
        eng.score = composed_score
        ly = eng.score_to_lilypond()
        # tempo + key change markers must appear inside parts
        assert "\\tempo 4 = 60" in ly        # adagio
        assert "\\tempo 4 = 168" in ly       # scherzo
        assert "\\tempo 4 = 192" in ly       # presto
        assert "\\key" in ly

    def test_lilypond_well_formed(self, composed_score):
        eng = CompositionEngine(title=composed_score.title, key_root="F",
                                key_mode="minor", tempo=132)
        eng.score = composed_score
        ly = eng.score_to_lilypond()
        assert ly.startswith("\\version")
        assert "\\score {" in ly
        # balanced braces
        assert ly.count("{") == ly.count("}")
