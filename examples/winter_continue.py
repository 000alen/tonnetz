"""Continue Winter composition from phase 4 (chromatic drift + storm).

Loads existing score state and adds remaining sections.
"""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.tonnetz.engine import CompositionEngine

def continue_winter():
    print("🌫️  Phase 4: Chromatic color shift using Tonnetz operations", flush=True)
    
    # Reload engine with existing score
    engine = CompositionEngine(
        title="Winter (after Vivaldi)",
        key_root="F",
        key_mode="minor",
        tempo=132
    )
    
    # We need to rebuild state — add existing sections as placeholders
    # The LilyPond file has the actual notes, but the Score object needs sections
    # Actually, we just need new sections. The engine will append to the LY file.
    # Let's re-compose phase 4 and 5 only.
    
    result = engine.guidance("""
    Create a section called 'chromatic_drift' with 6 bars at a slower tempo of 120 BPM.
    Apply a Tonnetz walk starting from F minor using the operations: P, L, R, P.
    This will create interesting chromatic harmony shifts.
    Set broken chord figuration for the accompaniment strings.
    Add mysterious, floating character with legato articulation.
    """)
    print(f"✓ {result}", flush=True)
    print(flush=True)

    print("⚡ Phase 5: Dramatic storm conclusion", flush=True)
    result = engine.guidance("""
    Create a final section called 'storm' with 6 bars at 144 BPM.
    Generate aggressive, confident melody for Solo Violin with wide leaps.
    Set all strings to play forte (ff) with marcato articulation.
    Use rapid arpeggiation patterns in the lower strings.
    Build to a dramatic conclusion that resolves back to F minor.
    """)
    print(f"✓ {result}", flush=True)
    print(flush=True)

    print("📊 Summary:", flush=True)
    print(engine.get_summary(), flush=True)
    
    # Export just the new sections
    ly_path = engine.export_lilypond("tonnetz-phases45.ly")
    print(f"Exported phases 4-5 to {ly_path}", flush=True)
    
    # Also try full render
    try:
        ly_path, audio_path = engine.render_and_play(auto_play=False)
        print(f"Full render: {ly_path}, {audio_path}", flush=True)
    except Exception as e:
        print(f"Render error: {e}", flush=True)

if __name__ == "__main__":
    continue_winter()
