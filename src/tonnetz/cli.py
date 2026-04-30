"""Interactive CLI for Tonnetz composition.

Loop: input → conductor.guidance() → render → play
"""

import sys
import os
from typing import Optional
import argparse

from .engine import CompositionEngine


class TonnetzCLI:
    """Interactive CLI for music composition."""

    def __init__(self):
        self.engine: Optional[CompositionEngine] = None
        self.auto_render = True
        self.auto_play = True

    def run(self):
        """Main CLI loop."""
        parser = argparse.ArgumentParser(description="Tonnetz Interactive Composition Engine")
        parser.add_argument("--title", default="Untitled Composition", help="Composition title")
        parser.add_argument("--key", default="F", help="Key root note")
        parser.add_argument("--mode", default="minor", help="Key mode (major/minor)")
        parser.add_argument("--tempo", type=int, default=132, help="Tempo in BPM")
        parser.add_argument("--no-render", action="store_true", help="Don't auto-render after changes")
        parser.add_argument("--no-play", action="store_true", help="Don't auto-play rendered audio")

        args = parser.parse_args()

        # Check for API key
        if not os.getenv("ANTHROPIC_API_KEY"):
            print("Error: ANTHROPIC_API_KEY environment variable not set")
            print("Please set your Anthropic API key to use the Conductor agent.")
            sys.exit(1)

        # Initialize engine
        self.engine = CompositionEngine(
            title=args.title,
            key_root=args.key,
            key_mode=args.mode,
            tempo=args.tempo
        )

        self.auto_render = not args.no_render
        self.auto_play = not args.no_play

        print(f"🎵 Tonnetz Interactive Composition Engine")
        print(f"Starting composition: {args.title} in {args.key} {args.mode}, {args.tempo} BPM")
        print()
        self.print_help()
        print()

        # Main interaction loop
        try:
            while True:
                user_input = input("tonnetz> ").strip()

                if not user_input:
                    continue

                if user_input.lower() in ['quit', 'exit', 'q']:
                    print("Goodbye!")
                    break
                elif user_input.lower() in ['help', 'h', '?']:
                    self.print_help()
                elif user_input.lower() in ['summary', 'status']:
                    print(self.engine.get_summary())
                elif user_input.lower() == 'render':
                    self.render_composition()
                elif user_input.lower() == 'reset':
                    self.reset_composition()
                elif user_input.lower().startswith('save '):
                    path = user_input[5:].strip()
                    self.save_composition(path)
                elif user_input.lower().startswith('load '):
                    path = user_input[5:].strip()
                    self.load_composition(path)
                elif user_input.lower() == 'settings':
                    self.show_settings()
                elif user_input.lower() == 'toggle-render':
                    self.auto_render = not self.auto_render
                    print(f"Auto-render: {'ON' if self.auto_render else 'OFF'}")
                elif user_input.lower() == 'toggle-play':
                    self.auto_play = not self.auto_play
                    print(f"Auto-play: {'ON' if self.auto_play else 'OFF'}")
                else:
                    # Process as musical guidance
                    self.process_guidance(user_input)

        except KeyboardInterrupt:
            print("\nGoodbye!")
        except Exception as e:
            print(f"Error: {e}")

    def process_guidance(self, guidance: str):
        """Process natural language musical guidance."""
        print(f"🎼 Processing: {guidance}")
        print()

        try:
            # Send to conductor
            result = self.engine.guidance(guidance)
            print(f"✓ {result}")

            # Auto-render if enabled and composition has content
            if self.auto_render and self.engine.score.sections:
                print()
                print("🔄 Auto-rendering...")
                self.render_composition(show_summary=False)

        except Exception as e:
            print(f"❌ Error processing guidance: {e}")

    def render_composition(self, show_summary: bool = True):
        """Render the current composition to LilyPond and audio."""
        try:
            if not self.engine.score.sections:
                print("No sections to render yet. Try adding content first.")
                return

            if show_summary:
                print("Current composition:")
                print(self.engine.get_summary())
                print()

            print("🎵 Rendering...")

            ly_path, audio_path = self.engine.render_and_play(auto_play=self.auto_play)

            if ly_path:
                print(f"✓ LilyPond: {ly_path}")
            if audio_path:
                print(f"✓ Audio: {audio_path}")
                if not self.auto_play:
                    print("  (Use your system's audio player to listen)")

        except Exception as e:
            print(f"❌ Rendering error: {e}")

    def reset_composition(self):
        """Reset the composition."""
        confirm = input("Reset the entire composition? [y/N]: ").strip().lower()
        if confirm in ['y', 'yes']:
            self.engine.reset()
            print("✓ Composition reset")
        else:
            print("Reset cancelled")

    def save_composition(self, path: str):
        """Save composition to file."""
        try:
            self.engine.save_session(path)
            print(f"✓ Saved to {path}")
        except Exception as e:
            print(f"❌ Save error: {e}")

    def load_composition(self, path: str):
        """Load composition from file."""
        try:
            self.engine.load_session(path)
            print(f"✓ Loaded from {path}")
        except Exception as e:
            print(f"❌ Load error: {e}")

    def show_settings(self):
        """Show current settings."""
        print("Current Settings:")
        print(f"  Title: {self.engine.score.title}")
        print(f"  Key: {self.engine.score.key}")
        print(f"  Tempo: {self.engine.score.tempo} BPM")
        print(f"  Time Signature: {self.engine.score.time_signature[0]}/{self.engine.score.time_signature[1]}")
        print(f"  Auto-render: {'ON' if self.auto_render else 'OFF'}")
        print(f"  Auto-play: {'ON' if self.auto_play else 'OFF'}")
        print(f"  Sections: {len(self.engine.score.sections)}")
        print(f"  Instruments: {', '.join(self.engine.get_available_instruments())}")

    def print_help(self):
        """Print help information."""
        print("🎵 Tonnetz Composition Commands:")
        print()
        print("Musical Guidance (natural language):")
        print("  'create a shivering opening section with tremolo strings'")
        print("  'add a solo violin melody in the style of Vivaldi'")
        print("  'create a dramatic storm section with fast arpeggios'")
        print("  'add a circle of fifths progression'")
        print("  'make the strings play pizzicato'")
        print()
        print("System Commands:")
        print("  help, h, ?        - Show this help")
        print("  summary, status   - Show current composition state")
        print("  render           - Render composition to audio")
        print("  reset            - Reset composition")
        print("  save <file>      - Save composition")
        print("  load <file>      - Load composition")
        print("  settings         - Show current settings")
        print("  toggle-render    - Toggle auto-render on/off")
        print("  toggle-play      - Toggle auto-play on/off")
        print("  quit, exit, q    - Exit")
        print()
        print("Tips:")
        print("  - Be specific about sections, instruments, and musical character")
        print("  - Reference classical forms and techniques")
        print("  - The AI understands music theory - use Roman numerals, chord names, etc.")


def main():
    """Entry point for the CLI."""
    cli = TonnetzCLI()
    cli.run()


if __name__ == "__main__":
    main()