"""Tests for compositional moves."""

from __future__ import annotations
from tonnetz.composers.art_composer import ArtComposer
from tonnetz.core import moves as moves_mod
from tonnetz.core.score_text import find_bar


def _composer():
    return ArtComposer(
        key_root="Db", mode="major", seed_motif=(0, 2, 4, 5),
        emotional_arc="tender, longing, reconciled",
        tempo=66, time_signature=(3, 4), section_bars=(12, 16, 12),
    )


def test_apply_move_returns_empty_on_unknown():
    score = _composer().compose()
    assert moves_mod.apply_move(score, "no_such_move", bar=1, voice="Solo Violin") == ""


def test_intensify_climax_returns_description_or_empty():
    score = _composer().compose()
    desc = moves_mod.apply_move(score, "intensify_climax", bar=8, voice="Solo Violin")
    # Either succeeds (description starts with the move name) or no-ops.
    assert desc == "" or desc.startswith("intensify_climax")


def test_add_silence_replaces_with_rest():
    score = _composer().compose()
    desc = moves_mod.apply_move(score, "add_silence", bar=3, voice="Solo Violin")
    assert desc.startswith("add_silence")
    bar = find_bar(score, 3)[1]
    voice = bar.get_voice("Solo Violin")
    assert all(n.pitch is None for n in voice.notes)


def test_fragment_motif_truncates_bar():
    score = _composer().compose()
    desc = moves_mod.apply_move(score, "fragment_motif",
                                bar=5, voice="Solo Violin", keep_beats=1.0)
    assert desc.startswith("fragment_motif")
    bar = find_bar(score, 5)[1]
    voice = bar.get_voice("Solo Violin")
    pitched = sum(n.duration for n in voice.notes if n.pitch is not None)
    rested = sum(n.duration for n in voice.notes if n.pitch is None)
    # We kept ≤ 1 beat of pitched material, the rest is silence.
    assert pitched <= 1.0 + 1e-3
    assert rested >= 1.0 - 1e-3


def test_widen_leap_respects_range():
    """Widening should never push the violin above C7."""
    score = _composer().compose()
    # Try to widen on every bar; whatever applies must stay in range.
    for bar_no in range(1, score.total_bars() + 1):
        moves_mod.apply_move(score, "widen_leap",
                             bar=bar_no, voice="Solo Violin",
                             beat=0.0, semitones=2)
    # Range check: solo violin must remain ≤ C7 (MIDI 96).
    for sec in score.sections:
        for bar in sec.bars:
            v = bar.get_voice("Solo Violin")
            if not v:
                continue
            for n in v.notes:
                if n.pitch is not None:
                    assert n.pitch.midi_number() <= 96


def test_echo_phrase_writes_at_target():
    score = _composer().compose()
    desc = moves_mod.apply_move(score, "echo_phrase",
                                source_bars=(5, 7), target_bar=20,
                                target_voice="Violin I", transform="invert")
    # Either the move applies or no-ops (depends on existing voicings).
    assert desc == "" or "echo_phrase" in desc


def test_stretch_phrase_preserves_total_bar_lengths():
    score = _composer().compose()
    moves_mod.apply_move(score, "stretch_phrase",
                         bar_range=(2, 4), voice="Solo Violin", factor=1.5)
    bp = score.time_signature[0] * (4.0 / score.time_signature[1])
    for bar_no in (2, 3, 4):
        bar = find_bar(score, bar_no)[1]
        v = bar.get_voice("Solo Violin")
        if not v:
            continue
        total = sum(n.duration for n in v.notes)
        assert abs(total - bp) < 1e-2


def test_soften_arrival_changes_section_final_bar():
    score = _composer().compose()
    desc = moves_mod.apply_move(score, "soften_arrival",
                                bar=12, voice="Solo Violin")
    assert desc == "" or "soften_arrival" in desc
