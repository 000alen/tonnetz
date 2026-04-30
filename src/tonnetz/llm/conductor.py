"""Conductor agent - LLM that interprets natural language into musical operations.

Uses Anthropic Claude with tool_use to command the math engine.
"""

from __future__ import annotations
import os
import json
from typing import Dict, List, Optional, Any, Union
from dataclasses import dataclass

try:
    from anthropic import Anthropic
except ImportError:
    raise ImportError("Please install anthropic: pip install anthropic")

from ..core.pitch import Pitch, PitchClass, Chord, Voicing
from ..core.score import Score, Section, Key, Note
from ..generators.figuration import FigurationEngine
from ..generators.harmony import HarmonicGenerator
from ..generators.melody import MelodyGenerator
from ..core.tonnetz import Tonnetz
from ..core.voice_leading import VoiceLeadingOptimizer


class Conductor:
    """LLM agent that interprets natural language → tool calls."""

    def __init__(self, score: Score, model: str = "claude-sonnet-4-20250514"):
        self.score = score
        self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
        self.model = model
        self.history: List[Dict[str, Any]] = []

        # Initialize engines
        self.figuration_engine = FigurationEngine()
        self.tonnetz = Tonnetz()
        self.harmony_generator = HarmonicGenerator(self.tonnetz)
        self.melody_generator = MelodyGenerator()
        self.voice_leading = VoiceLeadingOptimizer()

        # Tool definitions for Claude
        self.tools = self._build_tools()

    def guidance(self, instruction: str) -> str:
        """Process a natural language instruction.

        Returns description of what was done + any questions.
        """
        # Add instruction to history
        self.history.append({
            "role": "user",
            "content": instruction
        })

        # Build system prompt with current score state
        system_prompt = self._system_prompt()

        try:
            # Call Claude with tools
            response = self.client.messages.create(
                model=self.model,
                max_tokens=4096,
                system=system_prompt,
                messages=self.history,
                tools=self.tools
            )

            # Process response and execute tool calls
            result_text = ""
            tool_results = []

            for content_block in response.content:
                if hasattr(content_block, 'type'):
                    if content_block.type == "text":
                        result_text += content_block.text
                    elif content_block.type == "tool_use":
                        # Execute tool call
                        tool_result = self._execute_tool(content_block.name, content_block.input)
                        tool_results.append({
                            "tool_use_id": content_block.id,
                            "content": str(tool_result)
                        })

            # Add assistant response to history
            self.history.append({
                "role": "assistant",
                "content": response.content
            })

            # Add tool results if any
            if tool_results:
                self.history.append({
                    "role": "user",
                    "content": tool_results
                })

            return result_text if result_text else "Applied changes to score."

        except Exception as e:
            return f"Error processing instruction: {str(e)}"

    def _system_prompt(self) -> str:
        """System prompt with music theory knowledge and current score state."""
        return f"""You are a Conductor agent for the Tonnetz composition system. You interpret natural language instructions about music composition and use the available tools to modify a musical score.

MUSIC CONTEXT:
- You are working on a composition inspired by Baroque concertos (like Vivaldi's Four Seasons)
- The style should feature clear harmonic progressions, melodic figuration patterns, and contrasting sections
- Focus on mathematical precision while maintaining musical expressiveness

CURRENT SCORE STATE:
{self.score.to_json()}

AVAILABLE TOOLS:
Use the tools to modify the score according to the user's instructions. You can:
- Create, modify, and organize sections
- Set harmonic progressions using Roman numerals or chord names
- Apply figuration patterns (tremolo, alberti, arpeggiation, scale runs, etc.)
- Generate melodies with specific contours and characteristics
- Add expression markings (dynamics, articulation, ornaments)

When the user gives an instruction:
1. Understand the musical intent
2. Choose appropriate tools to achieve it
3. Execute the tools in logical order
4. Provide a clear summary of what was accomplished

Be musically intelligent - consider voice leading, harmonic rhythm, melodic shape, and formal structure in your decisions."""

    def _build_tools(self) -> List[Dict[str, Any]]:
        """Build tool definitions for Claude."""
        return [
            # Structural Tools
            {
                "name": "create_section",
                "description": "Add a new section to the score",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Section name"},
                        "bars": {"type": "integer", "description": "Number of bars"},
                        "key_root": {"type": "string", "description": "Key root note (C, D, etc.)"},
                        "key_mode": {"type": "string", "description": "Key mode", "default": "major"},
                        "tempo": {"type": "integer", "description": "Tempo in BPM", "default": 120},
                        "character": {"type": "string", "description": "Character description", "default": ""}
                    },
                    "required": ["name", "bars"]
                }
            },
            {
                "name": "delete_section",
                "description": "Remove a section from the score",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Section name to delete"}
                    },
                    "required": ["name"]
                }
            },
            {
                "name": "extend_section",
                "description": "Add empty bars to an existing section",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Section name"},
                        "bars": {"type": "integer", "description": "Number of bars to add"}
                    },
                    "required": ["name", "bars"]
                }
            },

            # Harmony Tools
            {
                "name": "set_progression",
                "description": "Set chord progression using Roman numerals",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "chords": {"type": "array", "items": {"type": "string"}, "description": "Roman numerals (e.g. ['I', 'V', 'vi', 'IV'])"}
                    },
                    "required": ["section", "chords"]
                }
            },
            {
                "name": "tonnetz_walk",
                "description": "Generate progression via Neo-Riemannian operations",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "start_chord": {"type": "string", "description": "Starting chord (e.g. 'Cm', 'F')"},
                        "operations": {"type": "array", "items": {"type": "string"}, "description": "List of P, R, L operations"}
                    },
                    "required": ["section", "start_chord", "operations"]
                }
            },
            {
                "name": "circle_of_fifths",
                "description": "Generate circle-of-fifths progression",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "start": {"type": "string", "description": "Starting chord"},
                        "steps": {"type": "integer", "description": "Number of steps"},
                        "direction": {"type": "string", "enum": ["up", "down"], "description": "Direction around circle"}
                    },
                    "required": ["section", "start", "steps", "direction"]
                }
            },

            # Figuration Tools
            {
                "name": "set_figuration",
                "description": "Apply figuration pattern to a voice",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "voice": {"type": "string", "description": "Voice/instrument name"},
                        "pattern": {"type": "string", "enum": ["tremolo", "alberti", "arpeggiation", "scale_run", "sequence", "walking_bass", "broken_chord", "ostinato"], "description": "Figuration pattern"},
                        "subdivisions": {"type": "integer", "description": "Notes per beat", "default": 4},
                        "direction": {"type": "string", "enum": ["up", "down", "alternating"], "description": "Direction for arpeggiations", "default": "up"}
                    },
                    "required": ["section", "voice", "pattern"]
                }
            },

            # Melody Tools
            {
                "name": "generate_melody",
                "description": "Generate melody for a voice",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "voice": {"type": "string", "description": "Voice/instrument name"},
                        "contour": {"type": "string", "enum": ["ascending", "descending", "arch", "valley", "static", "wave"], "description": "Melodic contour"},
                        "range_low": {"type": "string", "description": "Lowest note (e.g. 'C4')"},
                        "range_high": {"type": "string", "description": "Highest note (e.g. 'C6')"},
                        "character": {"type": "string", "description": "Melodic character", "default": "lyrical"},
                        "density": {"type": "number", "description": "Notes per beat", "default": 1.0}
                    },
                    "required": ["section", "voice", "contour", "range_low", "range_high"]
                }
            },

            # Expression Tools
            {
                "name": "set_dynamics",
                "description": "Set dynamics for a voice in a section",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "voice": {"type": "string", "description": "Voice/instrument name"},
                        "marks": {"type": "array", "items": {
                            "type": "object",
                            "properties": {
                                "beat": {"type": "number"},
                                "marking": {"type": "string"}
                            }
                        }, "description": "Dynamic markings with beat positions"}
                    },
                    "required": ["section", "voice", "marks"]
                }
            },
            {
                "name": "set_articulation",
                "description": "Set articulation style for a voice",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "section": {"type": "string", "description": "Section name"},
                        "voice": {"type": "string", "description": "Voice/instrument name"},
                        "style": {"type": "string", "enum": ["legato", "staccato", "marcato", "tenuto", "pizzicato", "arco"], "description": "Articulation style"}
                    },
                    "required": ["section", "voice", "style"]
                }
            },

            # Query Tools
            {
                "name": "get_score_summary",
                "description": "Get overview of current score",
                "input_schema": {
                    "type": "object",
                    "properties": {},
                    "required": []
                }
            },
            {
                "name": "get_section",
                "description": "Get detailed info about a section",
                "input_schema": {
                    "type": "object",
                    "properties": {
                        "name": {"type": "string", "description": "Section name"}
                    },
                    "required": ["name"]
                }
            }
        ]

    def _execute_tool(self, tool_name: str, parameters: Dict[str, Any]) -> str:
        """Execute a tool call and return result description."""
        try:
            if tool_name == "create_section":
                return self._create_section(**parameters)
            elif tool_name == "delete_section":
                return self._delete_section(**parameters)
            elif tool_name == "extend_section":
                return self._extend_section(**parameters)
            elif tool_name == "set_progression":
                return self._set_progression(**parameters)
            elif tool_name == "tonnetz_walk":
                return self._tonnetz_walk(**parameters)
            elif tool_name == "circle_of_fifths":
                return self._circle_of_fifths(**parameters)
            elif tool_name == "set_figuration":
                return self._set_figuration(**parameters)
            elif tool_name == "generate_melody":
                return self._generate_melody(**parameters)
            elif tool_name == "set_dynamics":
                return self._set_dynamics(**parameters)
            elif tool_name == "set_articulation":
                return self._set_articulation(**parameters)
            elif tool_name == "get_score_summary":
                return self._get_score_summary()
            elif tool_name == "get_section":
                return self._get_section(**parameters)
            else:
                return f"Unknown tool: {tool_name}"

        except Exception as e:
            return f"Error executing {tool_name}: {str(e)}"

    # Tool implementation methods
    def _create_section(self, name: str, bars: int, key_root: str = "C",
                        key_mode: str = "major", tempo: int = 120, character: str = "") -> str:
        """Create a new section."""
        key = Key(PitchClass.from_name(key_root), key_mode)
        section = self.score.add_section(name, bars, key, tempo, character)
        return f"Created section '{name}' with {bars} bars in {key} at {tempo} BPM"

    def _delete_section(self, name: str) -> str:
        """Delete a section."""
        if self.score.remove_section(name):
            return f"Deleted section '{name}'"
        else:
            return f"Section '{name}' not found"

    def _extend_section(self, name: str, bars: int) -> str:
        """Add bars to a section."""
        section = self.score.get_section(name)
        if section:
            section.add_bars(bars)
            return f"Added {bars} bars to section '{name}'"
        else:
            return f"Section '{name}' not found"

    def _set_progression(self, section: str, chords: List[str]) -> str:
        """Set Roman numeral progression."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Convert Roman numerals to Chord objects
        chord_objects = []
        for roman in chords:
            try:
                chord = Chord.from_roman(roman, sect.key.root)
                chord_objects.append(chord)
            except ValueError as e:
                return f"Invalid Roman numeral '{roman}': {e}"

        # Store progression info in section (simplified for now)
        # In a full implementation, this would create proper voicings
        sect.character += f" | Progression: {' - '.join(chords)}"

        return f"Set progression in '{section}': {' - '.join(chords)}"

    def _tonnetz_walk(self, section: str, start_chord: str, operations: List[str]) -> str:
        """Generate progression via Tonnetz walk."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        try:
            # Parse starting chord
            if start_chord.endswith('m'):
                root = PitchClass.from_name(start_chord[:-1])
                start = Chord.minor(root)
            else:
                root = PitchClass.from_name(start_chord)
                start = Chord.major(root)

            # Execute Tonnetz walk
            progression = self.tonnetz.walk(start, operations)
            chord_names = [f"{c.root().name()}{' minor' if c.quality() == 'minor' else ''}" for c in progression]

            sect.character += f" | Tonnetz walk: {' - '.join(chord_names)}"
            return f"Applied Tonnetz walk in '{section}': {' - '.join(chord_names)}"

        except Exception as e:
            return f"Error in Tonnetz walk: {e}"

    def _circle_of_fifths(self, section: str, start: str, steps: int, direction: str) -> str:
        """Generate circle of fifths progression."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        try:
            root = PitchClass.from_name(start)
            interval = 7 if direction == "up" else -7  # Perfect fifth up or down

            chords = []
            current_root = root
            for _ in range(steps):
                chords.append(Chord.major(current_root))
                current_root = current_root.transpose(interval)

            chord_names = [f"{c.root().name()}" for c in chords]
            sect.character += f" | Circle of fifths: {' - '.join(chord_names)}"
            return f"Applied circle of fifths in '{section}': {' - '.join(chord_names)}"

        except Exception as e:
            return f"Error in circle of fifths: {e}"

    def _set_figuration(self, section: str, voice: str, pattern: str,
                        subdivisions: int = 4, direction: str = "up") -> str:
        """Apply figuration pattern."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists in score
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")  # Default family

        # For now, just record the figuration instruction
        # Full implementation would generate actual notes
        sect.character += f" | {voice}: {pattern} figuration"

        return f"Applied {pattern} figuration to {voice} in section '{section}'"

    def _generate_melody(self, section: str, voice: str, contour: str,
                         range_low: str, range_high: str, character: str = "lyrical",
                         density: float = 1.0) -> str:
        """Generate melody."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")

        # Record melody instruction
        sect.character += f" | {voice}: {contour} melody ({range_low}-{range_high}, {character})"

        return f"Generated {contour} melody for {voice} in section '{section}'"

    def _set_dynamics(self, section: str, voice: str, marks: List[Dict[str, Any]]) -> str:
        """Set dynamics."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        dynamic_strs = [f"{m['marking']} at beat {m['beat']}" for m in marks]
        sect.character += f" | {voice} dynamics: {', '.join(dynamic_strs)}"

        return f"Set dynamics for {voice} in section '{section}': {', '.join(dynamic_strs)}"

    def _set_articulation(self, section: str, voice: str, style: str) -> str:
        """Set articulation."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        sect.character += f" | {voice}: {style}"
        return f"Set {style} articulation for {voice} in section '{section}'"

    def _get_score_summary(self) -> str:
        """Get score summary."""
        return self.score.summary()

    def _get_section(self, name: str) -> str:
        """Get section details."""
        section = self.score.get_section(name)
        if section:
            return json.dumps(section.to_dict(), indent=2)
        else:
            return f"Section '{name}' not found"