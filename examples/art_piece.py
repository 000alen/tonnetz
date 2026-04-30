"""Art piece — short intimate ABA' work (Dedicatoria-style love piece).

Composes a 30-60-bar string-quartet miniature in Db major from the seed
motif [0, 2, 4, 5] using the full theory stack:
  * ArtComposer (cadences, NCTs, modulation, counterpoint)
  * Mode-aware scales (melodic minor up, natural minor down)
  * Tension curve peaking at φ⁻¹ in the B section
  * Texture variety (solo → duet → trio → tutti) with entries/exits
  * Figuration variety (sustained, alberti, arpeggio)

Then renders LilyPond → PDF + MIDI → WAV (timidity) → M4A (afconvert).

Usage:
    python examples/art_piece.py [output_basename]
"""

from __future__ import annotations
import subprocess
import sys
from pathlib import Path

# Ensure src/ is on the path when run from repo root.
ROOT = Path(__file__).resolve().parents[1]
SRC = ROOT / "src"
if str(SRC) not in sys.path:
    sys.path.insert(0, str(SRC))

from tonnetz.composers.art_composer import ArtComposer
from tonnetz.composers.editor import LLMEditor
from tonnetz.core.score_text import score_to_text
from tonnetz.engine import CompositionEngine, midi_humanize


VIOLIN_MAX_MIDI = 96   # C7
CELLO_MIN_MIDI = 36    # C2


def main(basename: str = "art-piece") -> None:
    print("=" * 72)
    print("  Dedicatoria — a love piece in Db major")
    print("  Seed motif: [0, 2, 4, 5]   |   Form: A B A'")
    print("  Solo Violin + Violin I, Violin II, Viola, Cello")
    print("=" * 72)

    # 1) Compose with the ArtComposer.
    composer = ArtComposer(
        key_root="Db",
        mode="major",
        seed_motif=(0, 2, 4, 5),
        emotional_arc="tender, longing, reconciled",
        tempo=66,
        time_signature=(3, 4),
        section_bars=(12, 16, 12),  # A (12) + B (16) + A' (12) = 40 bars
    )
    score = composer.compose(title="Dedicatoria")
    print(score.summary())

    # 2) Range invariants required by the brief: cello ≥ C2, violin ≤ C7.
    _verify_ranges(score)

    # 2b) LLM edit loop — three iterations of "demanding teacher" review.
    editor = LLMEditor(iterations=3, verbose=True)
    print(f"\n[editor] backend={editor.backend} | starting 3-iteration review")
    score, edit_logs = editor.edit(score)
    total_applied = sum(len(log.applied) for log in edit_logs)
    print(f"\n[editor] applied {total_applied} moves across "
          f"{len(edit_logs)} iterations")

    # Re-verify after edits — moves should have stayed within range.
    _verify_ranges(score)

    # 3) Wire into engine for export & rendering.
    engine = CompositionEngine(
        title=score.title,
        key_root="Db",
        key_mode="major",
        tempo=score.tempo,
    )
    engine.score = score
    engine.conductor.score = score

    out_dir = Path.cwd()
    ly_path = out_dir / f"{basename}.ly"
    txt_path = out_dir / f"{basename}.txt"

    engine.export_lilypond(str(ly_path))
    print(f"\n[lilypond] wrote {ly_path}")

    # Also dump the compact text representation so the post-edit piece
    # can be inspected by a human or another LLM.
    txt_path.write_text(score_to_text(score))
    print(f"[score-text] wrote {txt_path} ({txt_path.stat().st_size:,} bytes)")

    # 4) The engine emits midiInstrument blocks already; sanity check.
    text = ly_path.read_text()
    for kw in ("midiInstrument", "violin", "viola", "cello"):
        assert kw in text, f"missing {kw!r} in {ly_path}"
    print("[lilypond] midiInstrument tags present")

    # 4b) New-feature checklist: every advertised marking must appear.
    feature_checks = [
        ("phrasing slur open",  r"\("),
        ("phrasing slur close", r"\)"),
        ("ritardando",          "rit."),
        ("accelerando",         "accel."),
        ("a tempo / tempo set", r"\tempo 4 ="),
        ("fermata",             r"\fermata"),
        ("breath mark",         r"\breathe"),
        ("con sordino",         "con sordino"),
        ("pizzicato",           "pizz."),
        ("arco",                "arco"),
        ("morendo",             "morendo"),
    ]
    missing = [n for n, t in feature_checks if t not in text]
    if missing:
        print(f"[features] MISSING markings: {missing}")
    else:
        print("[features] every advertised marking present ✓")

    # 5) lilypond → PDF + MIDI
    if _has("lilypond"):
        print("[lilypond] rendering PDF + MIDI ...")
        result = subprocess.run(
            ["lilypond", str(ly_path)],
            capture_output=True, text=True, cwd=str(out_dir),
        )
        if result.returncode != 0:
            print("  lilypond stderr (tail):")
            print(result.stderr[-1500:])
        else:
            print("  ok.")
    else:
        print("[lilypond] not installed — skipping render")

    midi_path = out_dir / f"{basename}.midi"
    wav_path = out_dir / f"{basename}.wav"
    m4a_path = out_dir / f"{basename}.m4a"

    # 6a) Humanize MIDI: ±5-tick timing, ±5 velocity, soft pitch bend.
    if midi_path.exists():
        try:
            midi_humanize(str(midi_path),
                          timing_jitter_ticks=5,
                          velocity_jitter=5,
                          pitch_bend_cents=5)
            print(f"[humanize] post-processed {midi_path.name}")
        except Exception as e:
            print(f"[humanize] skipped: {e}")

    # 6b) MIDI → WAV via timidity
    if midi_path.exists() and _has("timidity"):
        print("[timidity] rendering audio ...")
        subprocess.run(
            ["timidity", str(midi_path), "-Ow", "-o", str(wav_path)],
            check=False,
        )
    else:
        print("[timidity] skipping (need MIDI + timidity)")

    # 7) WAV → M4A via afconvert (macOS)
    if wav_path.exists() and _has("afconvert"):
        print("[afconvert] encoding m4a ...")
        subprocess.run(
            ["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000",
             str(wav_path), str(m4a_path)],
            check=False,
        )

    print("\nArtefacts:")
    for p in (ly_path, txt_path, midi_path, wav_path, m4a_path):
        marker = "✓" if p.exists() else "·"
        size = f" ({p.stat().st_size:,} bytes)" if p.exists() else ""
        print(f"  {marker} {p}{size}")


def _verify_ranges(score) -> None:
    """Hard-check the range invariants from the brief."""
    cello_low = []
    violin_high = []
    for sec in score.sections:
        for bar in sec.bars:
            for instr_name, voice in bar.voices.items():
                for n in voice.notes:
                    if n.pitch is None:
                        continue
                    m = n.pitch.midi_number()
                    if instr_name == "Cello" and m < CELLO_MIN_MIDI:
                        cello_low.append((sec.name, bar.number, n.pitch.name(), m))
                    if "Violin" in instr_name and m > VIOLIN_MAX_MIDI:
                        violin_high.append((sec.name, bar.number, instr_name, n.pitch.name(), m))
    if cello_low:
        raise AssertionError(f"Cello below C2: {cello_low[:5]}")
    if violin_high:
        raise AssertionError(f"Violin above C7: {violin_high[:5]}")
    print("[range-check] cello ≥ C2 ✓   violin ≤ C7 ✓")


def _has(cmd: str) -> bool:
    return subprocess.call(
        ["which", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL,
    ) == 0


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "art-piece"
    main(name)
