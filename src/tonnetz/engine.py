"""Composition Engine - main entry point that coordinates everything.

Wraps Conductor + Score + generators + LilyPond export + audio rendering.
"""

from __future__ import annotations
import os
import subprocess
import tempfile
from pathlib import Path
from typing import Optional, Tuple

from .core.score import Score, Key, Instrument
from .core.pitch import PitchClass
from .llm.conductor import Conductor
from .exporters.lilypond import LilyPondExporter


class CompositionEngine:
    """Single entry point for the Tonnetz composition system."""

    def __init__(self, title: str = "Untitled Composition", key_root: str = "F",
                 key_mode: str = "minor", tempo: int = 132):
        """Initialize a new composition.

        Args:
            title: Composition title
            key_root: Root note of the key (default F for Winter)
            key_mode: Mode (major/minor, default minor for Winter)
            tempo: BPM (default 132 for Winter allegro)
        """
        # Create the score
        self.score = Score(
            title=title,
            key=Key(PitchClass.from_name(key_root), key_mode),
            tempo=tempo
        )

        # Initialize the conductor
        self.conductor = Conductor(self.score)

        # Initialize the exporter
        self.exporter = LilyPondExporter()

        # Setup default instruments for chamber/concerto ensemble
        self._setup_default_instruments()

    def _setup_default_instruments(self):
        """Setup string ensemble typical of Baroque concerto."""
        self.score.add_instrument("Solo Violin", "strings", "treble")
        self.score.add_instrument("Violin I", "strings", "treble")
        self.score.add_instrument("Violin II", "strings", "treble")
        self.score.add_instrument("Viola", "strings", "alto")
        self.score.add_instrument("Cello", "strings", "bass")

    def guidance(self, instruction: str) -> str:
        """Process natural language guidance via the Conductor.

        Args:
            instruction: Natural language description of what to do

        Returns:
            Description of what was accomplished
        """
        return self.conductor.guidance(instruction)

    def get_summary(self) -> str:
        """Get current score summary."""
        return self.score.summary()

    def export_lilypond(self, output_path: Optional[str] = None) -> str:
        """Export score to LilyPond file.

        Args:
            output_path: Where to save the .ly file (auto-generated if None)

        Returns:
            Path to the created .ly file
        """
        if output_path is None:
            # Generate path based on score title
            safe_title = "".join(c for c in self.score.title if c.isalnum() or c in (' ', '-', '_')).rstrip()
            safe_title = safe_title.replace(' ', '-').lower()
            output_path = f"{safe_title}.ly"

        return self.exporter.export(self.score, output_path)

    def render_audio(self, ly_path: str, format: str = "m4a") -> Optional[str]:
        """Render LilyPond file to audio.

        Args:
            ly_path: Path to .ly file
            format: Output format ("wav", "m4a", "mp3")

        Returns:
            Path to audio file or None if rendering failed
        """
        try:
            # First render to MIDI
            midi_path = self._render_midi(ly_path)
            if not midi_path:
                return None

            # Then convert MIDI to audio
            return self._midi_to_audio(midi_path, format)

        except Exception as e:
            print(f"Error rendering audio: {e}")
            return None

    def render_and_play(self, auto_play: bool = True) -> Tuple[Optional[str], Optional[str]]:
        """Export, render, and optionally play the composition.

        Args:
            auto_play: Whether to automatically play the rendered audio

        Returns:
            Tuple of (lilypond_path, audio_path)
        """
        # Export to LilyPond
        ly_path = self.export_lilypond()
        print(f"Exported to {ly_path}")

        # Render to audio
        audio_path = self.render_audio(ly_path)
        if audio_path:
            print(f"Rendered audio: {audio_path}")

            if auto_play:
                self.play_audio(audio_path)
        else:
            print("Failed to render audio")

        return ly_path, audio_path

    def play_audio(self, audio_path: str):
        """Play an audio file using system default player."""
        try:
            # Try different system commands
            if os.system(f"which afplay > /dev/null 2>&1") == 0:  # macOS
                subprocess.run(["afplay", audio_path], check=True)
            elif os.system(f"which aplay > /dev/null 2>&1") == 0:  # Linux
                subprocess.run(["aplay", audio_path], check=True)
            elif os.system(f"which mpg123 > /dev/null 2>&1") == 0:  # Linux/Unix
                subprocess.run(["mpg123", audio_path], check=True)
            else:
                print(f"Please play the audio file manually: {audio_path}")

        except subprocess.CalledProcessError as e:
            print(f"Error playing audio: {e}")

    def _render_midi(self, ly_path: str) -> Optional[str]:
        """Render LilyPond to MIDI."""
        try:
            midi_path = ly_path.replace('.ly', '.midi')

            # Run lilypond to generate MIDI
            result = subprocess.run(
                ["lilypond", "--midi", ly_path],
                capture_output=True,
                text=True,
                cwd=os.path.dirname(ly_path) or "."
            )

            if result.returncode == 0 and os.path.exists(midi_path):
                return midi_path
            else:
                print(f"LilyPond error: {result.stderr}")
                return None

        except FileNotFoundError:
            print("LilyPond not found. Please install LilyPond to render MIDI.")
            return None
        except Exception as e:
            print(f"Error rendering MIDI: {e}")
            return None

    def _midi_to_audio(self, midi_path: str, format: str) -> Optional[str]:
        """Convert MIDI to audio using available tools."""
        audio_path = midi_path.replace('.midi', f'.{format}')

        try:
            # Try FluidSynth first (best quality)
            if os.system("which fluidsynth > /dev/null 2>&1") == 0:
                return self._fluidsynth_render(midi_path, audio_path)

            # Try timidity (common on Linux)
            elif os.system("which timidity > /dev/null 2>&1") == 0:
                return self._timidity_render(midi_path, audio_path)

            # Try system MIDI player as fallback
            else:
                print(f"No audio renderer available. MIDI file created: {midi_path}")
                return midi_path

        except Exception as e:
            print(f"Error converting MIDI to audio: {e}")
            return None

    def _fluidsynth_render(self, midi_path: str, audio_path: str) -> Optional[str]:
        """Render using FluidSynth."""
        try:
            # Look for a soundfont
            soundfont = self._find_soundfont()
            if not soundfont:
                print("No soundfont found for FluidSynth")
                return None

            if audio_path.endswith('.wav'):
                # Render directly to WAV
                result = subprocess.run([
                    "fluidsynth", "-ni", soundfont, midi_path,
                    "-F", audio_path, "-r", "44100"
                ], capture_output=True)
            else:
                # Render to WAV first, then convert
                wav_path = audio_path.replace(f'.{audio_path.split(".")[-1]}', '.wav')
                result = subprocess.run([
                    "fluidsynth", "-ni", soundfont, midi_path,
                    "-F", wav_path, "-r", "44100"
                ], capture_output=True)

                if result.returncode == 0 and audio_path.endswith('.m4a'):
                    # Convert to M4A using FFmpeg if available
                    if os.system("which ffmpeg > /dev/null 2>&1") == 0:
                        subprocess.run([
                            "ffmpeg", "-i", wav_path, "-acodec", "aac",
                            "-b:a", "128k", audio_path, "-y"
                        ], capture_output=True)
                        os.remove(wav_path)  # Clean up WAV
                    else:
                        return wav_path  # Return WAV if no ffmpeg

            return audio_path if os.path.exists(audio_path) else None

        except Exception as e:
            print(f"FluidSynth error: {e}")
            return None

    def _timidity_render(self, midi_path: str, audio_path: str) -> Optional[str]:
        """Render using TiMidity."""
        try:
            result = subprocess.run([
                "timidity", midi_path, "-Ow", "-o", audio_path
            ], capture_output=True)

            return audio_path if result.returncode == 0 and os.path.exists(audio_path) else None

        except Exception as e:
            print(f"TiMidity error: {e}")
            return None

    def _find_soundfont(self) -> Optional[str]:
        """Find a usable soundfont file."""
        # Common soundfont locations
        common_paths = [
            "/usr/share/soundfonts/FluidR3_GM.sf2",
            "/usr/share/soundfonts/default.sf2",
            "/opt/local/share/sounds/sf2/FluidR3_GM.sf2",
            "C:\\soundfonts\\FluidR3_GM.sf2",  # Windows
        ]

        for path in common_paths:
            if os.path.exists(path):
                return path

        # Look for any .sf2 file in common directories
        search_dirs = ["/usr/share/soundfonts", "/usr/local/share/soundfonts"]
        for search_dir in search_dirs:
            if os.path.exists(search_dir):
                for file in os.listdir(search_dir):
                    if file.endswith('.sf2'):
                        return os.path.join(search_dir, file)

        return None

    def reset(self):
        """Reset the composition to start fresh."""
        self.score = Score(
            title=self.score.title,
            key=self.score.key,
            tempo=self.score.tempo
        )
        self.conductor = Conductor(self.score)
        self._setup_default_instruments()

    def save_session(self, path: str):
        """Save current score state to JSON file."""
        with open(path, 'w') as f:
            f.write(self.score.to_json())

    def load_session(self, path: str):
        """Load score state from JSON file."""
        # This would require implementing Score.from_json()
        # For now, just a placeholder
        print(f"Session loading not yet implemented: {path}")

    def get_available_sections(self) -> list[str]:
        """Get list of section names in the score."""
        return [section.name for section in self.score.sections]

    def get_available_instruments(self) -> list[str]:
        """Get list of instrument names in the score."""
        return self.score.get_instrument_names()