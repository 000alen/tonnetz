#!/usr/bin/env python3
"""Example: Generate and export a string quartet composition."""

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', 'src'))

from tonnetz import quick_compose
from tonnetz.compose import CompositionEngine, CompositionRequest
from tonnetz.core.pitch import PitchClass


def main():
    """Generate a string quartet composition."""
    print("🎻 Tonnetz String Quartet Generator")
    print("=" * 40)

    # Method 1: Quick compose with defaults
    print("\n1. Quick composition (simple):")
    composition = quick_compose(
        title="Tonnetz Miniature No. 1",
        style="classical",
        form="ternary",
        key="D",
        instrumentation="string_quartet",
        tempo=100,
        seed=42
    )

    print(f"✅ Generated: {composition.title}")
    print(f"   Duration: {composition.total_duration():.1f} beats")
    print(f"   Sections: {len(composition.sections)}")

    # Export to LilyPond
    engine = CompositionEngine()
    ly_path = engine.export_to_lilypond(composition, "examples/quartet_simple.ly")
    print(f"📄 Exported to: {ly_path}")

    # Method 2: Detailed composition request
    print("\n2. Detailed composition:")
    request = CompositionRequest(
        title="Tonnetz String Quartet Op. 1",
        composer="AI Composer",
        key=PitchClass.from_name("G"),
        style="romantic",
        mood="lyrical",
        form="sonata",
        instrumentation="string_quartet",
        length_bars=128,
        tempo=120,
        seed=123,
        use_llm=False,  # Set to True if you have an Anthropic API key
    )

    composition2 = engine.compose(request)

    print(f"✅ Generated: {composition2.title}")
    print(f"   Duration: {composition2.total_duration():.1f} beats")
    print(f"   Sections: {len(composition2.sections)}")

    # Export with analysis
    ly_path2 = engine.export_to_lilypond(composition2, "examples/quartet_detailed.ly")
    analysis_path = engine.save_analysis(composition2, "examples/quartet_analysis.json")

    print(f"📄 Exported to: {ly_path2}")
    print(f"📊 Analysis saved to: {analysis_path}")

    # Print form analysis
    print("\n📋 Form Analysis:")
    for i, section in enumerate(composition2.sections):
        fs = section.form_section
        print(f"   {i+1}. {fs.name}: {fs.bars} bars, {fs.key.name()} major, {fs.character}")

    # Print harmonic analysis for first section
    if composition2.sections:
        print("\n🎵 Harmonic Analysis (first section):")
        first_section = composition2.sections[0]
        for i, chord_dur in enumerate(first_section.harmony[:8]):  # First 8 chords
            chord = chord_dur.chord
            root = chord.root().name()
            quality = chord.quality()
            duration = chord_dur.duration
            print(f"   {i+1}. {root} {quality} ({duration} beats)")

    print("\n🎼 Composition complete!")
    print("\nTo render the LilyPond files to PDF:")
    print("   lilypond examples/quartet_simple.ly")
    print("   lilypond examples/quartet_detailed.ly")


def demonstrate_tonnetz_operations():
    """Demonstrate Tonnetz operations."""
    print("\n🔢 Tonnetz Operations Demo:")
    print("-" * 30)

    from tonnetz.core.tonnetz import Tonnetz
    from tonnetz.core.pitch import Chord

    tonnetz = Tonnetz()
    c_major = Chord.major(PitchClass(0))

    print(f"Starting chord: C major")
    print(f"Parallel (P): {tonnetz.parallel(c_major).root().name()} {tonnetz.parallel(c_major).quality()}")
    print(f"Relative (R): {tonnetz.relative(c_major).root().name()} {tonnetz.relative(c_major).quality()}")
    print(f"Leading-tone (L): {tonnetz.leading_tone(c_major).root().name()} {tonnetz.leading_tone(c_major).quality()}")

    # Demonstrate a walk
    print(f"\nTonnetz walk [P, R, L]:")
    walk = tonnetz.walk(c_major, ["P", "R", "L"])
    for i, chord in enumerate(walk):
        operation = "" if i == 0 else ["P", "R", "L"][i-1]
        root = chord.root().name()
        quality = chord.quality()
        print(f"   {i}: {root} {quality} {operation}")


def demonstrate_voice_leading():
    """Demonstrate voice leading optimization."""
    print("\n🎵 Voice Leading Demo:")
    print("-" * 25)

    from tonnetz.core.voice_leading import VoiceLeadingOptimizer
    from tonnetz.core.pitch import Chord, PitchClass

    optimizer = VoiceLeadingOptimizer(4)

    # Simple progression: I - IV - V - I
    chords = [
        Chord.major(PitchClass(0)),   # C
        Chord.major(PitchClass(5)),   # F
        Chord.major(PitchClass(7)),   # G
        Chord.major(PitchClass(0)),   # C
    ]

    voicings = optimizer.realize_progression(chords)

    print("Optimal voice leading for I-IV-V-I:")
    for i, (chord, voicing) in enumerate(zip(chords, voicings)):
        roman = ["I", "IV", "V", "I"][i]
        pitches = [p.name() for p in voicing.pitches]
        print(f"   {roman}: {' '.join(pitches)}")

        if i > 0:
            movement = voicings[i-1].total_movement_to(voicing)
            print(f"        (movement: {movement} semitones)")


if __name__ == "__main__":
    # Create examples directory if it doesn't exist
    os.makedirs("examples", exist_ok=True)

    try:
        main()
        demonstrate_tonnetz_operations()
        demonstrate_voice_leading()

    except Exception as e:
        print(f"❌ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)