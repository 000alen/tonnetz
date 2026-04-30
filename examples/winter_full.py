"""Compose full Winter in one shot — all 5 phases, single Score object, single export."""
import sys, os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
os.environ.setdefault('PYTHONUNBUFFERED', '1')

from src.tonnetz.engine import CompositionEngine

def main():
    engine = CompositionEngine(
        title="Winter (after Vivaldi)",
        key_root="F",
        key_mode="minor",
        tempo=132
    )

    phases = [
        ("🌨️ Phase 1: Shivering", """
        Create section 'shivering' with 8 bars in F minor at 132 BPM.
        Character: cold, exposed, trembling.
        Set a harmonic progression using a Tonnetz walk from Fm with operations P, R, L, P, R, L, P, R.
        Set all strings (Violin I, Violin II, Viola, Cello) to tremolo figuration with 8 subdivisions per beat.
        Set Solo Violin to tremolo as well.
        Add pp dynamics to all voices at beat 0.
        """),
        ("🎻 Phase 2: Solo entry", """
        Create section 'solo_entry' with 8 bars in F minor at 132 BPM.
        Character: hesitant, descending, cold.
        Set harmonic progression: i, VI, iv, V, i, III, V, i using Roman numerals.
        Generate a descending melody for Solo Violin in range C5 to C7 with tentative character.
        Set accompaniment strings (Violin I, Violin II, Viola, Cello) to tremolo with 8 subdivisions.
        Add ppp dynamics to accompaniment, p to Solo Violin.
        """),
        ("❄️ Phase 3: Wind runs", """
        Create section 'wind_runs' with 8 bars in F minor at 132 BPM.
        Character: virtuosic, icy wind.
        Set a circle of fifths progression starting from F going down 8 steps.
        Set Solo Violin to arpeggiation figuration with 8 subdivisions ascending direction.
        Set Violin I and Violin II to tremolo with 8 subdivisions.
        Set Viola and Cello to arpeggiation with 4 subdivisions.
        Add crescendo dynamics: p at beat 0, f at beat 24, ff at beat 28.
        """),
        ("🌫️ Phase 4: Chromatic drift", """
        Create section 'chromatic_drift' with 6 bars at 120 BPM.
        Character: mysterious, floating.
        Apply a Tonnetz walk starting from Fm using operations P, L, R, P.
        Set all accompaniment strings to broken_chord figuration.
        Set Solo Violin to arpeggiation with 4 subdivisions alternating direction.
        Add legato articulation to all voices.
        Add pp dynamics to all voices.
        """),
        ("⚡ Phase 5: Storm", """
        Create section 'storm' with 6 bars at 144 BPM.
        Character: aggressive, dramatic.
        Set harmonic progression: i, VI, iv, II, V, i using Roman numerals.
        Generate an aggressive melody for Solo Violin in range C5 to C7 with dramatic wide leaps.
        Set Violin I and Violin II to tremolo with 8 subdivisions.
        Set Viola to arpeggiation with 8 subdivisions up direction.
        Set Cello to arpeggiation with 8 subdivisions up direction.
        Add ff dynamics to all voices at beat 0.
        Add marcato articulation to all voices.
        """),
    ]

    for label, instruction in phases:
        print(label, flush=True)
        result = engine.guidance(instruction)
        # Print first 200 chars of result
        short = result[:200].replace('\n', ' ')
        print(f"  ✓ {short}...", flush=True)

    print(f"\n📊 {engine.get_summary()}", flush=True)

    # Export and render
    print("\n🎵 Rendering...", flush=True)
    try:
        ly_path = engine.export_lilypond("winter-v3.ly")
        print(f"  LilyPond: {ly_path}", flush=True)
        
        # Render with lilypond + timidity + afconvert
        import subprocess
        r = subprocess.run(["lilypond", "-o", "winter-v3", "winter-v3.ly"],
                          capture_output=True, text=True, timeout=60)
        if r.returncode == 0:
            print("  PDF + MIDI generated", flush=True)
        else:
            print(f"  LilyPond warnings: {r.stderr[-200:]}", flush=True)
        
        r = subprocess.run(["timidity", "winter-v3.midi", "-Ow", "-o", "winter-v3.wav"],
                          capture_output=True, text=True, timeout=60)
        print(f"  WAV: {r.stderr.strip()[-100:]}", flush=True)
        
        r = subprocess.run(["afconvert", "winter-v3.wav", "winter-v3.m4a", 
                           "-d", "aac", "-f", "m4af", "-b", "192000"],
                          capture_output=True, text=True, timeout=60)
        print("  M4A: done", flush=True)
        
        # Verify
        for f in ["winter-v3.ly", "winter-v3.pdf", "winter-v3.midi", "winter-v3.m4a"]:
            sz = os.path.getsize(f) if os.path.exists(f) else 0
            print(f"  {f}: {sz} bytes", flush=True)
            
    except Exception as e:
        print(f"  Error: {e}", flush=True)

    print("\n✅ DONE", flush=True)

if __name__ == "__main__":
    main()
