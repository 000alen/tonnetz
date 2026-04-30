"""Compose Vivaldi's Winter Movement 1 via the Conductor.

Demonstrates programmatic composition using natural language guidance.
"""

import sys
import os

# Add parent directory to path so we can import tonnetz
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.tonnetz.engine import CompositionEngine


def compose_winter():
    """Compose a piece inspired by Vivaldi's Winter using natural language guidance."""
    print("🎵 Composing Winter (inspired by Vivaldi's Four Seasons)")
    print("═" * 60)

    # Check for API key
    if not (os.getenv("ANTHROPIC_API_KEY") or os.getenv("OPENAI_API_KEY") or os.getenv("OPENCLAW_GATEWAY_TOKEN")):
        print("Error: No API key found")
        print("Set ANTHROPIC_API_KEY, OPENAI_API_KEY, or OPENCLAW_GATEWAY_TOKEN")
        return

    # Initialize composition engine
    engine = CompositionEngine(
        title="Winter (after Vivaldi)",
        key_root="F",
        key_mode="minor",
        tempo=132
    )

    print(f"Starting composition: {engine.get_summary()}")
    print()

    # Phase 1: Opening - Shivering Cold
    print("🌨️  Phase 1: Opening - Shivering tremolo to evoke the cold")
    result = engine.guidance("""
    Create an opening section called 'shivering' with 8 bars in F minor at 132 BPM.
    The character should be cold, exposed, and trembling.
    Set all strings to play tremolo figuration to create a shivering effect.
    Add soft dynamics (pp) to evoke the quiet, icy atmosphere.
    """)
    print(f"✓ {result}")
    print()

    # Phase 2: Solo Violin Entry
    print("🎻 Phase 2: Solo violin enters with hesitant melody")
    result = engine.guidance("""
    Create a section called 'solo_entry' with 8 bars following the shivering section.
    Generate a hesitant, descending melody for the Solo Violin in the range C5 to C7.
    The melody should have a tentative, cold character with some rhythmic hesitation.
    Keep the tremolo accompaniment in the background strings but softer.
    Add some staccato articulation to suggest the biting cold.
    """)
    print(f"✓ {result}")
    print()

    # Phase 3: Virtuosic Passage
    print("❄️  Phase 3: Virtuosic 16th note runs - icy wind passages")
    result = engine.guidance("""
    Create a section called 'wind_runs' with 8 bars.
    Generate fast scale runs for the Solo Violin using 16th note subdivisions.
    Use an ascending and descending arch contour to simulate gusting wind.
    Set a circle of fifths progression starting from F minor going down 4 steps.
    Add crescendo dynamics to build intensity like a growing storm.
    """)
    print(f"✓ {result}")
    print()

    # Phase 4: Harmonic Color Shift
    print("🌫️  Phase 4: Chromatic color shift using Tonnetz operations")
    result = engine.guidance("""
    Create a section called 'chromatic_drift' with 6 bars at a slower tempo of 120 BPM.
    Apply a Tonnetz walk starting from F minor using the operations: P, L, R, P.
    This will create interesting chromatic harmony shifts.
    Set broken chord figuration for the accompaniment strings.
    Add mysterious, floating character with legato articulation.
    """)
    print(f"✓ {result}")
    print()

    # Phase 5: Storm Climax
    print("⚡ Phase 5: Dramatic storm conclusion")
    result = engine.guidance("""
    Create a final section called 'storm' with 6 bars at 144 BPM.
    Generate aggressive, confident melody for Solo Violin with wide leaps.
    Set all strings to play forte (ff) with marcato articulation.
    Use rapid arpeggiation patterns in the lower strings.
    Build to a dramatic conclusion that resolves back to F minor.
    """)
    print(f"✓ {result}")
    print()

    # Show final composition summary
    print("📊 Final Composition Summary:")
    print("=" * 40)
    print(engine.get_summary())
    print()

    # Render to files
    print("🎵 Rendering to LilyPond and audio...")
    try:
        ly_path, audio_path = engine.render_and_play(auto_play=False)

        print()
        print("✅ Composition completed!")
        print(f"📄 LilyPond score: {ly_path}")
        if audio_path:
            print(f"🎧 Audio file: {audio_path}")
        else:
            print("⚠️  Audio rendering failed - check that LilyPond and audio tools are installed")

        print()
        print("To play the audio:")
        if audio_path:
            print(f"  afplay {audio_path}  # macOS")
            print(f"  aplay {audio_path}   # Linux")
            print(f"  # Or use any audio player")
        print()

        # Copy files to project root for convenience
        import shutil
        project_root = os.path.dirname(os.path.dirname(__file__))

        if ly_path and os.path.exists(ly_path):
            target_ly = os.path.join(project_root, "winter-homage.ly")
            shutil.copy2(ly_path, target_ly)
            print(f"📋 Copied to project root: {target_ly}")

        if audio_path and os.path.exists(audio_path):
            target_audio = os.path.join(project_root, f"winter-homage.{audio_path.split('.')[-1]}")
            shutil.copy2(audio_path, target_audio)
            print(f"🎵 Copied to project root: {target_audio}")

    except Exception as e:
        print(f"❌ Rendering error: {e}")
        print("The composition structure was created successfully, but rendering failed.")
        print("This might be due to missing LilyPond or audio synthesis tools.")


if __name__ == "__main__":
    compose_winter()