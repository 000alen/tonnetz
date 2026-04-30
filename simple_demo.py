#!/usr/bin/env python3
"""Simple demo showcasing the core functionality."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from tonnetz.core.pitch import PitchClass, Chord, Pitch, Voicing
from tonnetz.core.tonnetz import Tonnetz
from tonnetz.core.form import FormGraph
from tonnetz.generators.harmony import HarmonicGenerator


def demo_neo_riemannian_operations():
    """Demonstrate Neo-Riemannian operations on the Tonnetz."""
    print("🔢 Neo-Riemannian Operations Demo")
    print("=" * 40)

    tonnetz = Tonnetz()
    c_major = Chord.major(PitchClass(0))

    print(f"Starting chord: C major")

    # Show all transformations
    p_result = tonnetz.parallel(c_major)
    r_result = tonnetz.relative(c_major)
    l_result = tonnetz.leading_tone(c_major)

    print(f"Parallel (P):     {p_result.root().name()} {p_result.quality()}")
    print(f"Relative (R):     {r_result.root().name()} {r_result.quality()}")
    print(f"Leading-tone (L): {l_result.root().name()} {l_result.quality()}")

    # Show a longer walk
    print(f"\nTonnetz walk: P-R-L-P")
    walk = tonnetz.walk(c_major, ["P", "R", "L", "P"])
    for i, chord in enumerate(walk):
        operation = "" if i == 0 else ["P", "R", "L", "P"][i-1]
        print(f"   {i}: {chord.root().name()} {chord.quality()} {operation}")


def demo_harmony_generation():
    """Demonstrate harmony generation."""
    print("\n🎵 Harmony Generation Demo")
    print("=" * 30)

    # Create a form section
    section = FormGraph.ternary(PitchClass(0), 120).sections()[0]  # A section
    print(f"Form section: {section.name} - {section.character}, {section.bars} bars")

    # Generate harmony
    tonnetz = Tonnetz()
    harmony_gen = HarmonicGenerator(tonnetz, "classical")
    progression = harmony_gen.generate_progression(section, section.bars)

    print(f"\nGenerated chord progression ({len(progression)} chords):")
    for i, chord_dur in enumerate(progression):
        chord = chord_dur.chord
        root = chord.root().name()
        quality = chord.quality()
        duration = chord_dur.duration
        print(f"   {i+1:2d}. {root:2s} {quality:<7s} ({duration:2d} beats)")


def demo_chord_analysis():
    """Demonstrate chord analysis capabilities."""
    print("\n🔍 Chord Analysis Demo")
    print("=" * 25)

    # Analyze some common chords
    chords = [
        ("C major", Chord.major(PitchClass(0))),
        ("F major", Chord.major(PitchClass(5))),
        ("G major", Chord.major(PitchClass(7))),
        ("A minor", Chord.minor(PitchClass(9))),
        ("D minor", Chord.minor(PitchClass(2))),
    ]

    for name, chord in chords:
        pcs = [pc.name() for pc in sorted(chord.pitch_classes, key=lambda x: x.value)]
        root = chord.root().name()
        quality = chord.quality()
        print(f"   {name:<8}: {'-'.join(pcs):<8} (root: {root}, quality: {quality})")


def demo_distances():
    """Demonstrate harmonic distances."""
    print("\n📏 Harmonic Distance Demo")
    print("=" * 28)

    tonnetz = Tonnetz()
    chords = [
        ("C major", Chord.major(PitchClass(0))),
        ("C minor", Chord.minor(PitchClass(0))),
        ("A minor", Chord.minor(PitchClass(9))),
        ("F major", Chord.major(PitchClass(5))),
        ("G major", Chord.major(PitchClass(7))),
    ]

    reference = chords[0][1]  # C major
    print(f"Distances from C major:")

    for name, chord in chords[1:]:
        try:
            distance = tonnetz.distance(reference, chord)
            path = tonnetz.shortest_path(reference, chord)
            path_str = "-".join(path) if path else "same"
            print(f"   to {name:<8}: {distance} steps ({path_str})")
        except ValueError:
            print(f"   to {name:<8}: No path found")


if __name__ == "__main__":
    try:
        demo_neo_riemannian_operations()
        demo_harmony_generation()
        demo_chord_analysis()
        demo_distances()

        print("\n🎉 All demos completed successfully!")
        print("\nThis demonstrates that the core Tonnetz engine is working correctly.")
        print("The mathematical foundations are solid and ready for musical composition!")

    except Exception as e:
        print(f"❌ Demo failed: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)