"""End-to-end symphony composition example.

Generates a 4-movement symphony in F minor for solo violin + string quartet
from a seed motif using only mathematical operations:
  * MotifTransformer (group ops on pitch sequences)
  * Tonnetz / FormGraph (harmonic plans)
  * VoiceLeadingOptimizer (register-constrained DP)
  * EuclideanRhythm (Bjorklund)
  * FigurationEngine (textures)

Then exports LilyPond, renders MIDI via lilypond, converts to .m4a via
timidity + afconvert.

Usage:
    python examples/symphony.py [output_basename]
"""

from __future__ import annotations
import os
import subprocess
import sys
from pathlib import Path

from tonnetz.engine import CompositionEngine
from tonnetz.composers.symphony import SymphonyComposer


def main(basename: str = "math-symphony") -> None:
    print("=" * 72)
    print("  Math Symphony in F minor")
    print("  Solo Violin + Violin I, Violin II, Viola, Cello")
    print("  Seed motif: [0, 3, 7, 5, 3]")
    print("=" * 72)

    # 1) Compose the symphony (pure math, no LLM).
    composer = SymphonyComposer(
        key_root="F",
        mode="minor",
        seed_motif=(0, 3, 7, 5, 3),
    )
    score = composer.compose(title="Math Symphony in F minor")
    print(score.summary())

    # 2) Wire the score into the CompositionEngine for export + rendering.
    engine = CompositionEngine(
        title=score.title,
        key_root="F",
        key_mode="minor",
        tempo=score.tempo,
    )
    engine.score = score
    # Replace conductor's score reference too (in case it cached).
    engine.conductor.score = score

    out_dir = Path.cwd()
    ly_path = out_dir / f"{basename}.ly"

    # 3) Export LilyPond.
    engine.export_lilypond(str(ly_path))
    print(f"\n[lilypond] wrote {ly_path}")

    # 4) Render MIDI + PDF via lilypond.
    if _has("lilypond"):
        print("[lilypond] rendering PDF + MIDI ...")
        result = subprocess.run(
            ["lilypond", str(ly_path)],
            capture_output=True, text=True, cwd=str(out_dir),
        )
        if result.returncode != 0:
            print("  lilypond stderr:")
            print(result.stderr[-1500:])
        else:
            print("  ok.")
    else:
        print("[lilypond] not installed — skipping render")

    midi_path = out_dir / f"{basename}.midi"
    wav_path = out_dir / f"{basename}.wav"
    m4a_path = out_dir / f"{basename}.m4a"

    # 5) MIDI → WAV via timidity.
    if midi_path.exists() and _has("timidity"):
        print("[timidity] rendering audio ...")
        subprocess.run(
            ["timidity", str(midi_path), "-Ow", "-o", str(wav_path)],
            check=False,
        )
    else:
        print("[timidity] skipping (need MIDI + timidity)")

    # 6) WAV → M4A via afconvert (macOS).
    if wav_path.exists() and _has("afconvert"):
        print("[afconvert] encoding m4a ...")
        subprocess.run(
            ["afconvert", "-f", "m4af", "-d", "aac", "-b", "192000",
             str(wav_path), str(m4a_path)],
            check=False,
        )

    print("\nArtefacts:")
    for p in (ly_path, midi_path, wav_path, m4a_path):
        marker = "✓" if p.exists() else "·"
        print(f"  {marker} {p}")


def _has(cmd: str) -> bool:
    return subprocess.call(
        ["which", cmd], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL
    ) == 0


if __name__ == "__main__":
    name = sys.argv[1] if len(sys.argv) > 1 else "math-symphony"
    main(name)
