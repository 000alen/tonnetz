#!/usr/bin/env python3
"""Basic functionality test."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), 'src'))

from tonnetz.core.pitch import PitchClass, Chord
from tonnetz.core.tonnetz import Tonnetz
from tonnetz.generators.harmony import HarmonicGenerator


def test_basic_functionality():
    """Test core functionality without the full pipeline."""
    print("🧪 Testing basic Tonnetz functionality...")

    # Test basic pitch operations
    print("1. Testing pitch classes...")
    c = PitchClass(0)
    print(f"   C major chord: {[pc.name() for pc in Chord.major(c).pitch_classes]}")

    # Test Tonnetz operations
    print("2. Testing Tonnetz operations...")
    tonnetz = Tonnetz()
    c_major = Chord.major(c)
    c_minor = tonnetz.parallel(c_major)
    a_minor = tonnetz.relative(c_major)

    print(f"   C major -> P: {c_minor.root().name()} {c_minor.quality()}")
    print(f"   C major -> R: {a_minor.root().name()} {a_minor.quality()}")

    # Test walk
    walk = tonnetz.walk(c_major, ["P", "R", "L"])
    print(f"   Walk P-R-L: {' -> '.join([f'{c.root().name()}{c.quality()[0]}' for c in walk])}")

    # Test harmony generation
    print("3. Testing harmony generation...")
    from tonnetz.core.form import FormSection

    section = FormSection(
        name="Test",
        bars=8,
        key=PitchClass(0),
        tempo=120,
        dynamic_range=("mp", "mf"),
        harmonic_density=0.5,
        character="lyrical"
    )

    harmony_gen = HarmonicGenerator(tonnetz, "classical")
    progression = harmony_gen.generate_progression(section, 8)

    print(f"   Generated {len(progression)} chords:")
    for i, chord_dur in enumerate(progression[:4]):  # Show first 4
        chord = chord_dur.chord
        print(f"     {i+1}. {chord.root().name()}{chord.quality()[0]} ({chord_dur.duration} beats)")

    print("✅ Basic functionality working!")


if __name__ == "__main__":
    test_basic_functionality()