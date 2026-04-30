"""Tests for the compact score-text round trip."""

from __future__ import annotations
from tonnetz.composers.art_composer import ArtComposer
from tonnetz.core.pitch import Pitch, PitchClass
from tonnetz.core.score import Note, Score, Section, Bar, Voice, Key, Instrument
from tonnetz.core.score_text import (
    score_to_text,
    text_to_edits,
    apply_edits,
    find_bar,
    resolve_voice_name,
    VOICE_ALIASES,
)


def _make_minimal_score() -> Score:
    """Build a 2-bar 3/4 score with one note per inner voice."""
    score = Score(
        title="Test",
        key=Key(PitchClass.from_name("Db"), "major"),
        tempo=66,
        time_signature=(3, 4),
    )
    score.instruments = [
        Instrument(name="Solo Violin", family="strings", clef="treble"),
        Instrument(name="Violin I",    family="strings", clef="treble"),
        Instrument(name="Violin II",   family="strings", clef="treble"),
        Instrument(name="Viola",       family="strings", clef="alto"),
        Instrument(name="Cello",       family="strings", clef="bass"),
    ]
    section = score.add_section("A", bars=2, key=score.key, tempo=66, character="lyrical")
    for bar in section.bars:
        bar.add_voice("Solo Violin").notes = [
            Note(Pitch(PitchClass.from_name("Db"), 5), 1.5),
            Note(Pitch(PitchClass.from_name("F"),  5), 0.5),
            Note(Pitch(PitchClass.from_name("Gb"), 5), 1.0),
        ]
        bar.add_voice("Cello").notes = [
            Note(Pitch(PitchClass.from_name("Db"), 2), 2.0),
            Note(Pitch(PitchClass.from_name("Ab"), 2), 1.0),
        ]
    return score


def test_score_to_text_includes_section_header():
    score = _make_minimal_score()
    text = score_to_text(score)
    assert "[Section A | Db major | q=66" in text
    assert "bar 1:" in text
    assert "bar 2:" in text


def test_voice_aliases_present():
    score = _make_minimal_score()
    text = score_to_text(score)
    for short in ("solo", "vl1", "vl2", "vla", "vc"):
        assert f"{short}=" in text


def test_text_to_edits_round_trip():
    score = _make_minimal_score()
    text = score_to_text(score)
    edits = text_to_edits(text)
    # 2 bars × 5 voices = 10 edits.
    assert len(edits) == 10
    bar1_solo = next(e for e in edits if e.bar_number == 1 and e.voice == "Solo Violin")
    assert len(bar1_solo.notes) == 3
    assert bar1_solo.notes[0].pitch is not None
    assert bar1_solo.notes[0].pitch.midi_number() == Pitch(PitchClass.from_name("Db"), 5).midi_number()
    assert abs(bar1_solo.notes[0].duration - 1.5) < 1e-3


def test_apply_edits_replaces_voices():
    score = _make_minimal_score()
    text = score_to_text(score)
    edits = text_to_edits(text)
    # Mutate the parsed solo line in bar 1 to a single half note.
    target = next(e for e in edits if e.bar_number == 1 and e.voice == "Solo Violin")
    target.notes = [Note(Pitch(PitchClass.from_name("F"), 5), 3.0)]
    n_applied = apply_edits(score, [target])
    assert n_applied == 1
    bar1 = find_bar(score, 1)[1]
    solo = bar1.get_voice("Solo Violin")
    assert len(solo.notes) == 1
    assert solo.notes[0].pitch.midi_number() == Pitch(PitchClass.from_name("F"), 5).midi_number()


def test_resolve_voice_name_aliases_and_full_names():
    assert resolve_voice_name("solo") == "Solo Violin"
    assert resolve_voice_name("Solo Violin") == "Solo Violin"
    assert resolve_voice_name("vc") == "Cello"


def test_full_artpiece_text_under_8kb():
    """The 40-bar Dedicatoria should fit in well under 8 KB so the LLM
    loop has room for both the score and the system prompt."""
    composer = ArtComposer(
        key_root="Db", mode="major", seed_motif=(0, 2, 4, 5),
        emotional_arc="tender, longing, reconciled",
        tempo=66, time_signature=(3, 4), section_bars=(12, 16, 12),
    )
    score = composer.compose(title="Dedicatoria")
    text = score_to_text(score)
    assert len(text) < 8000, f"text too large: {len(text)} bytes"
    # Round-trips without raising.
    edits = text_to_edits(text)
    assert len(edits) > 0


def test_find_bar_global_numbering():
    composer = ArtComposer(section_bars=(4, 6, 4))
    score = composer.compose()
    # Bar 1 lives in section 0, bar 5 lives in section 1, bar 11 in section 2.
    s, b = find_bar(score, 1)
    assert s.name == "A"
    s, b = find_bar(score, 5)
    assert s.name == "B"
    s, b = find_bar(score, 11)
    assert s.name == "A_prime"
    assert find_bar(score, 1000) is None
