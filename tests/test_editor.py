"""Tests for the LLMEditor — focused on parsing + dispatch, not the LLM call."""

from __future__ import annotations
from tonnetz.composers.art_composer import ArtComposer
from tonnetz.composers.editor import (
    LLMEditor,
    _split_critique_and_json,
    _try_parse_array,
)


def test_split_extracts_json_block():
    body = (
        "Bar 7 lacks tension and bar 14 needs space.\n\n"
        "```json\n"
        "[\n"
        "  {\"name\": \"add_silence\", \"params\": {\"bar\": 14, \"voice\": \"Solo Violin\"}},\n"
        "  {\"name\": \"intensify_climax\", \"params\": {\"bar\": 22, \"voice\": \"Solo Violin\"}}\n"
        "]\n"
        "```\n"
    )
    critique, calls = _split_critique_and_json(body)
    assert "Bar 7 lacks tension" in critique
    assert len(calls) == 2
    assert calls[0]["name"] == "add_silence"
    assert calls[1]["params"]["bar"] == 22


def test_try_parse_array_handles_unfenced_json():
    body = '[{"name": "add_silence", "params": {"bar": 5, "voice": "Solo Violin"}}]'
    calls = _try_parse_array(body)
    assert len(calls) == 1
    assert calls[0]["name"] == "add_silence"


def test_try_parse_array_returns_empty_on_garbage():
    assert _try_parse_array("this is not json") == []
    assert _try_parse_array("") == []


def test_editor_noop_backend_returns_unchanged_score():
    """When neither OpenClaw nor Anthropic is configured, the editor
    must not raise and must leave the score untouched."""
    score = ArtComposer(section_bars=(4, 6, 4)).compose()
    bars_before = score.total_bars()
    editor = LLMEditor(iterations=1, verbose=False)
    if editor.backend != "noop":
        # We're in an environment where a backend is reachable; skip.
        return
    out, logs = editor.edit(score)
    assert out is score
    assert score.total_bars() == bars_before
    assert logs == []


def test_editor_applies_canned_moves(monkeypatch):
    """Patch the LLM call to return a fixed set of moves and verify
    that they are applied through the dispatch pipeline."""
    score = ArtComposer(section_bars=(8, 10, 8)).compose()
    editor = LLMEditor(iterations=2, verbose=False)
    # Force backend on so the loop runs even without creds.
    editor.backend = "openclaw"

    canned = iter([
        ("Bar 5 too even.", [
            {"name": "add_silence", "params": {"bar": 3, "voice": "Solo Violin"}},
            {"name": "intensify_climax", "params": {"bar": 5, "voice": "Solo Violin"}},
        ]),
        ("Better. Now widen the climax.", [
            {"name": "widen_leap", "params": {"bar": 6, "voice": "Solo Violin",
                                              "beat": 0.0, "semitones": 2}},
        ]),
    ])

    def fake_call(self, text):
        try:
            return next(canned)
        except StopIteration:
            return "", []

    monkeypatch.setattr(LLMEditor, "_call_llm", fake_call)
    out, logs = editor.edit(score)
    assert len(logs) == 2
    total_applied = sum(len(log.applied) for log in logs)
    assert total_applied >= 1   # at least one move went through
