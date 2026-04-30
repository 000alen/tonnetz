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
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

from ..core.pitch import Pitch, PitchClass, Chord, Voicing
from ..core.score import Score, Section, Key, Note
from ..generators.figuration import FigurationEngine
from ..generators.harmony import HarmonicGenerator
from ..generators.melody import MelodyGenerator
from ..core.tonnetz import Tonnetz
from ..core.voice_leading import VoiceLeadingOptimizer


class Conductor:
    """LLM agent that interprets natural language → tool calls."""

    def __init__(self, score: Score, model: str = "claude-opus-4-6"):
        self.score = score
        self.backend = "anthropic"  # or "openai"

        anthropic_key = os.getenv("ANTHROPIC_API_KEY")
        openai_key = os.getenv("OPENAI_API_KEY")
        gateway_token = os.getenv("OPENCLAW_GATEWAY_TOKEN")

        # If the gateway token isn't exported, try to read it from OpenClaw's local config.
        if not gateway_token:
            try:
                cfg_path = os.path.expanduser("~/.openclaw/openclaw.json")
                with open(cfg_path, "r") as f:
                    cfg = json.load(f)
                gateway_token = cfg.get("gateway", {}).get("auth", {}).get("token")
            except Exception:
                gateway_token = None

        # Priority: Anthropic direct (Opus) > Gateway (Opus) > OpenAI
        if anthropic_key and HAS_ANTHROPIC:
            self.client = Anthropic(api_key=anthropic_key)
            self.backend = "anthropic"
        elif gateway_token and HAS_OPENAI:
            # Gateway routes to Opus via OpenClaw
            self.client = OpenAI(
                base_url="http://localhost:18789/v1",
                api_key=gateway_token
            )
            self.model_override = "openclaw"
            self.backend = "openai"
        elif openai_key and HAS_OPENAI:
            self.client = OpenAI(api_key=openai_key)
            # SOTA OpenAI fallback (only if gateway/Anthropic aren't available)
            self.model_override = "gpt-5.2"
            self.backend = "openai"
        elif gateway_token and HAS_OPENAI:
            self.client = OpenAI(
                base_url="http://localhost:18789/v1",
                api_key=gateway_token
            )
            self.model_override = "openclaw"
            self.backend = "openai"
        else:
            raise RuntimeError(
                "No LLM backend available. Set ANTHROPIC_API_KEY, OPENAI_API_KEY, "
                "or OPENCLAW_GATEWAY_TOKEN."
            )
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
            if self.backend == "anthropic":
                return self._call_anthropic(system_prompt)
            else:
                return self._call_openai(system_prompt)

        except Exception as e:
            return f"Error processing instruction: {e}"

    def _call_anthropic(self, system_prompt: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=4096,
            system=system_prompt,
            messages=self.history,
            tools=self.tools
        )

        result_text = ""
        for content_block in response.content:
            if hasattr(content_block, 'type'):
                if content_block.type == "text":
                    result_text += content_block.text
                elif content_block.type == "tool_use":
                    self._execute_tool(content_block.name, content_block.input)

        self.history.append({"role": "assistant", "content": response.content})
        return result_text if result_text else "Applied changes to score."

    def _call_openai(self, system_prompt: str) -> str:
        """Call via OpenAI-compatible API using structured JSON output (no tool_use)."""
        # Build tool documentation for the system prompt
        tool_docs = self._tools_as_docs()

        enhanced_prompt = system_prompt + "\n\n" + tool_docs

        messages = [{"role": "system", "content": enhanced_prompt}] + [
            {"role": m["role"], "content": m["content"] if isinstance(m["content"], str) else json.dumps(m["content"])}
            for m in self.history
        ]

        model = getattr(self, 'model_override', 'gpt-5.2')
        response = self.client.chat.completions.create(
            model=model,
            max_tokens=4096,
            messages=messages
        )

        choice = response.choices[0]
        result_text = choice.message.content or ""

        # Parse and execute JSON tool calls from the response
        executed = self._parse_and_execute_json_calls(result_text)

        self.history.append({"role": "assistant", "content": result_text})
        if executed:
            return f"Applied {executed} tool calls. {result_text[:200]}"
        return result_text if result_text else "Applied changes to score."

    def _tools_as_docs(self) -> str:
        """Convert tool definitions to text documentation for the system prompt."""
        lines = ["""TOOL CALLING INSTRUCTIONS:
You MUST output tool calls as a JSON array in a ```json fenced block.
Each call is an object with "tool" and "args" keys.
Execute ALL needed tools in a single response. Example:

```json
[
  {"tool": "create_section", "args": {"name": "intro", "bars": 8, "key_root": "C", "key_mode": "major"}},
  {"tool": "set_progression", "args": {"section": "intro", "chords": ["I", "IV", "V", "I"]}}
]
```

Available tools:"""]
        for tool in self.tools:
            name = tool["name"]
            desc = tool.get("description", "")
            schema = tool.get("input_schema", {})
            props = schema.get("properties", {})
            required = schema.get("required", [])
            params = []
            for pname, pinfo in props.items():
                req = "REQUIRED" if pname in required else "optional"
                ptype = pinfo.get("type", "any")
                pdesc = pinfo.get("description", "")
                params.append(f"    - {pname} ({ptype}, {req}): {pdesc}")
            lines.append(f"\n* {name}: {desc}")
            if params:
                lines.extend(params)
        return "\n".join(lines)

    def _parse_and_execute_json_calls(self, text: str) -> int:
        """Parse JSON tool calls from LLM response and execute them."""
        import re
        # Find JSON blocks
        pattern = r'```json\s*\n(.*?)```'
        matches = re.findall(pattern, text, re.DOTALL)

        executed = 0
        for match in matches:
            try:
                calls = json.loads(match)
                if isinstance(calls, dict):
                    calls = [calls]
                if not isinstance(calls, list):
                    continue
                for call in calls:
                    if isinstance(call, dict) and "tool" in call:
                        tool_name = call["tool"]
                        args = call.get("args", {})
                        result = self._execute_tool(tool_name, args)
                        executed += 1
            except (json.JSONDecodeError, TypeError, KeyError):
                continue
        return executed

    def _system_prompt(self) -> str:
        """System prompt with music theory knowledge and current score state."""
        return f"""You are a Conductor agent for the Tonnetz composition system. You interpret natural language instructions about music composition and use the available tools to modify a musical score.

MUSIC CONTEXT:
- You are working on a composition inspired by Baroque concertos (like Vivaldi's Four Seasons)
- The style should feature clear harmonic progressions, melodic figuration patterns, and contrasting sections
- Focus on mathematical precision while maintaining musical expressiveness

CURRENT SCORE STATE:
{self.score.compact_json()}

NOTE:
- The score state above is intentionally COMPACT to keep the iterative loop fast.
- If you need full details for a specific part, call get_section(name) or get_score_summary.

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
        """Set Roman numeral progression with actual voicings."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        def parse_chord_token(token: str) -> Chord:
            """Parse either a Roman numeral (I, iv, V7) or a chord symbol (Fm, C7, Edim)."""
            t = token.strip()
            # 1) Roman numerals
            try:
                # Prefer the richer harmonic generator parser when possible
                return self.harmony_generator._roman_to_chord(t, sect.key.root)  # type: ignore[attr-defined]
            except Exception:
                pass
            try:
                return Chord.from_roman(t, sect.key.root)
            except Exception:
                pass

            # 2) Chord symbols
            # Root is letters + optional accidental
            root = t
            quality = "major"
            has7 = False

            if t.endswith("7"):
                has7 = True
                root = t[:-1]

            # dim / minor markers
            if root.endswith("dim"):
                quality = "diminished"
                root = root[:-3]
            elif root.endswith("m") and len(root) > 1:
                quality = "minor"
                root = root[:-1]

            pc = PitchClass.from_name(root)
            if has7:
                # Only implement dominant 7 for now
                return Chord.dominant_seventh(pc)
            if quality == "minor":
                return Chord.minor(pc)
            if quality == "diminished":
                return Chord.diminished(pc)
            return Chord.major(pc)

        chord_objects: list[Chord] = []
        for tok in chords:
            try:
                chord_objects.append(parse_chord_token(tok))
            except Exception as e:
                return f"Invalid chord token '{tok}': {e}"

        # Generate optimal voicings for the progression
        try:
            voicings = self.voice_leading.realize_progression(chord_objects)

            # Distribute voicings across bars
            bars_per_chord = max(1, len(sect.bars) // len(voicings))

            for i, voicing in enumerate(voicings):
                start_bar = i * bars_per_chord
                end_bar = min(start_bar + bars_per_chord, len(sect.bars))

                # Fill bars with this voicing
                for bar_idx in range(start_bar, end_bar):
                    if bar_idx < len(sect.bars):
                        bar = sect.bars[bar_idx]

                        # Clear existing notes in harmonic voices
                        harmonic_instruments = ["Violin I", "Violin II", "Viola", "Cello"]

                        for j, instr in enumerate(harmonic_instruments):
                            if j < len(voicing.pitches):
                                # Ensure voice exists
                                voice = bar.add_voice(instr)
                                voice.clear()

                                # Add the chord tone for full bar duration
                                beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])
                                voice.add_note(voicing.pitches[j], beats_per_bar)

            sect.character += f" | Progression: {' - '.join(chords)}"
            return f"Set progression in '{section}': {' - '.join(chords)} with {len(voicings)} voicings"

        except Exception as e:
            # Fallback: just store chord info without voicings
            sect.character += f" | Progression: {' - '.join(chords)}"
            return f"Set progression in '{section}': {' - '.join(chords)} (voicing generation failed: {e})"

    def _tonnetz_walk(self, section: str, start_chord: str, operations: List[str]) -> str:
        """Generate progression via Tonnetz walk with actual voicings."""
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

            # Generate voicings for the progression
            voicings = self.voice_leading.realize_progression(progression)

            # Distribute voicings across bars
            bars_per_chord = max(1, len(sect.bars) // len(voicings))

            for i, voicing in enumerate(voicings):
                start_bar = i * bars_per_chord
                end_bar = min(start_bar + bars_per_chord, len(sect.bars))

                for bar_idx in range(start_bar, end_bar):
                    if bar_idx < len(sect.bars):
                        bar = sect.bars[bar_idx]
                        harmonic_instruments = ["Violin I", "Violin II", "Viola", "Cello"]

                        for j, instr in enumerate(harmonic_instruments):
                            if j < len(voicing.pitches):
                                voice = bar.add_voice(instr)
                                voice.clear()
                                beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])
                                voice.add_note(voicing.pitches[j], beats_per_bar)

            sect.character += f" | Tonnetz walk: {' - '.join(chord_names)}"
            return f"Applied Tonnetz walk in '{section}': {' - '.join(chord_names)} with {len(voicings)} voicings"

        except Exception as e:
            # Fallback: store text only
            try:
                if start_chord.endswith('m'):
                    root = PitchClass.from_name(start_chord[:-1])
                    start = Chord.minor(root)
                else:
                    root = PitchClass.from_name(start_chord)
                    start = Chord.major(root)

                progression = self.tonnetz.walk(start, operations)
                chord_names = [f"{c.root().name()}{' minor' if c.quality() == 'minor' else ''}" for c in progression]
                sect.character += f" | Tonnetz walk: {' - '.join(chord_names)}"
                return f"Applied Tonnetz walk in '{section}': {' - '.join(chord_names)} (voicing generation failed: {e})"
            except:
                return f"Error in Tonnetz walk: {e}"

    def _circle_of_fifths(self, section: str, start: str, steps: int, direction: str) -> str:
        """Generate circle of fifths progression with actual voicings."""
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

            # Generate voicings for the progression
            voicings = self.voice_leading.realize_progression(chords)

            # Distribute voicings across bars
            bars_per_chord = max(1, len(sect.bars) // len(voicings))

            for i, voicing in enumerate(voicings):
                start_bar = i * bars_per_chord
                end_bar = min(start_bar + bars_per_chord, len(sect.bars))

                for bar_idx in range(start_bar, end_bar):
                    if bar_idx < len(sect.bars):
                        bar = sect.bars[bar_idx]
                        harmonic_instruments = ["Violin I", "Violin II", "Viola", "Cello"]

                        for j, instr in enumerate(harmonic_instruments):
                            if j < len(voicing.pitches):
                                voice = bar.add_voice(instr)
                                voice.clear()
                                beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])
                                voice.add_note(voicing.pitches[j], beats_per_bar)

            sect.character += f" | Circle of fifths: {' - '.join(chord_names)}"
            return f"Applied circle of fifths in '{section}': {' - '.join(chord_names)} with {len(voicings)} voicings"

        except Exception as e:
            # Fallback: store text only
            try:
                root = PitchClass.from_name(start)
                interval = 7 if direction == "up" else -7
                chords = []
                current_root = root
                for _ in range(steps):
                    chords.append(Chord.major(current_root))
                    current_root = current_root.transpose(interval)
                chord_names = [f"{c.root().name()}" for c in chords]
                sect.character += f" | Circle of fifths: {' - '.join(chord_names)}"
                return f"Applied circle of fifths in '{section}': {' - '.join(chord_names)} (voicing generation failed: {e})"
            except:
                return f"Error in circle of fifths: {e}"

    def _set_figuration(self, section: str, voice: str, pattern: str,
                        subdivisions: int = 4, direction: str = "up") -> str:
        """Apply figuration pattern with actual note generation."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists in score
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")  # Default family

        try:
            total_notes_generated = 0
            beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])

            def _pick_voice_idx(v: Voicing) -> int:
                # Prefer using the pitch already assigned to this instrument in the bar.
                # If missing, map instrument family position to a voicing index.
                name = voice.lower()
                if not v.pitches:
                    return 0
                if "cello" in name or "bass" in name:
                    return 0
                if "viola" in name:
                    return max(0, len(v.pitches) // 2 - 1)
                if "violin ii" in name or "vln ii" in name:
                    return max(0, len(v.pitches) - 2)
                # Solo Violin / Violin I
                return max(0, len(v.pitches) - 1)

            for bar in sect.bars:
                # Get the current harmony from existing voices or create a simple chord
                existing_voices = [v for v in bar.voices.values() if v.notes]

                if existing_voices:
                    # Extract voicing from existing harmony
                    pitches = []
                    for v in existing_voices:
                        for note in v.notes:
                            if note.pitch and not note.is_rest:
                                pitches.append(note.pitch)
                                break  # Just take first pitch from each voice

                    if pitches:
                        voicing = Voicing(tuple(sorted(pitches, key=lambda p: p.midi_number())))
                    else:
                        # Fallback to simple chord in section key
                        root_pitch = Pitch(sect.key.root, 4)
                        pitches = [root_pitch, root_pitch + 4, root_pitch + 7]
                        voicing = Voicing(tuple(pitches))
                else:
                    # Create simple chord in section key
                    root_pitch = Pitch(sect.key.root, 4)
                    pitches = [root_pitch, root_pitch + 4, root_pitch + 7]
                    voicing = Voicing(tuple(pitches))

                # If the target instrument already has a sustained harmony note in this bar,
                # use that pitch as the figuration anchor by putting it into the voicing.
                existing_target = bar.get_voice(voice)
                if existing_target and existing_target.notes:
                    for n in existing_target.notes:
                        if n.pitch and not n.is_rest:
                            # Make sure anchor pitch exists in the voicing so voice_idx selection can hit it.
                            if n.pitch not in voicing.pitches:
                                voicing = Voicing(tuple(sorted((*voicing.pitches, n.pitch), key=lambda p: p.midi_number())))
                            break

                voice_idx = _pick_voice_idx(voicing)

                # Generate figuration pattern
                figuration_notes = []

                if pattern in {"tremolo", "shake"}:
                    figuration_notes = self.figuration_engine.tremolo(
                        voicing, voice_idx, subdivisions, beats_per_bar
                    )
                elif pattern in {"shiver", "vivaldi_shiver", "cold_shiver"}:
                    figuration_notes = self.figuration_engine.shiver(
                        voicing, voice_idx, sect.key, max(subdivisions, 8), beats_per_bar
                    )
                elif pattern == "alberti":
                    figuration_notes = self.figuration_engine.alberti(voicing, beats_per_bar)
                elif pattern == "arpeggiation":
                    figuration_notes = self.figuration_engine.arpeggiation(
                        voicing, direction, subdivisions, beats_per_bar
                    )
                elif pattern == "broken_chord":
                    # Generate simple broken chord rhythm
                    rhythm = [1.0] * int(beats_per_bar)  # Quarter notes
                    figuration_notes = self.figuration_engine.broken_chord(voicing, rhythm)
                elif pattern == "ostinato":
                    # Create simple ostinato pattern
                    base_pattern = self.figuration_engine.arpeggiation(
                        voicing, "up", 4, 1.0  # One beat pattern
                    )
                    figuration_notes = self.figuration_engine.ostinato(
                        base_pattern, 1, beats_per_bar
                    )
                else:
                    # Default to simple arpeggiation
                    figuration_notes = self.figuration_engine.arpeggiation(
                        voicing, direction, subdivisions, beats_per_bar
                    )

                # Apply figuration to the voice
                if figuration_notes:
                    target_voice = bar.add_voice(voice)
                    target_voice.clear()
                    target_voice.notes = figuration_notes
                    total_notes_generated += len(figuration_notes)

            sect.character += f" | {voice}: {pattern} figuration"
            return f"Applied {pattern} figuration to {voice} in section '{section}' ({total_notes_generated} notes generated)"

        except Exception as e:
            # Fallback: just record the figuration instruction
            sect.character += f" | {voice}: {pattern} figuration"
            return f"Applied {pattern} figuration to {voice} in section '{section}' (generation failed: {e})"

    def _generate_melody(self, section: str, voice: str, contour: str,
                         range_low: str, range_high: str, character: str = "lyrical",
                         density: float = 1.0) -> str:
        """Generate melody with actual note generation."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")

        try:
            # Parse pitch ranges
            low_pitch = self._parse_pitch_string(range_low)
            high_pitch = self._parse_pitch_string(range_high)
            pitch_range = (low_pitch, high_pitch)

            # Extract chord progression from existing harmony
            progression = []
            beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])

            for bar in sect.bars:
                # Extract chord from existing voices
                pitches = []
                for existing_voice in bar.voices.values():
                    for note in existing_voice.notes:
                        if note.pitch and not note.is_rest:
                            pitches.append(note.pitch)

                if pitches:
                    # Create chord from unique pitch classes
                    unique_pcs = set(p.pitch_class for p in pitches)
                    if len(unique_pcs) >= 3:
                        chord = Chord(frozenset(unique_pcs))
                    else:
                        # Fallback to tonic chord
                        chord = Chord.major(sect.key.root) if sect.key.mode == "major" else Chord.minor(sect.key.root)
                else:
                    # Fallback to tonic chord
                    chord = Chord.major(sect.key.root) if sect.key.mode == "major" else Chord.minor(sect.key.root)

                # Import ChordDuration from harmony module
                from ..generators.harmony import ChordDuration
                progression.append(ChordDuration(chord, int(beats_per_bar)))

            if not progression:
                # Create simple progression if none exists
                from ..generators.harmony import ChordDuration
                tonic = Chord.major(sect.key.root) if sect.key.mode == "major" else Chord.minor(sect.key.root)
                progression = [ChordDuration(tonic, int(beats_per_bar)) for _ in sect.bars]

            # Create FormSection for melody generator
            from ..core.form import FormSection
            form_section = FormSection(
                name=sect.name,
                bars=len(sect.bars),
                key=sect.key.root,
                tempo=sect.tempo,
                dynamic_range=("mp", "f"),
                harmonic_density=density,
                character=character
            )

            # Generate melody
            melody_notes = self.melody_generator.generate_complete_melody(
                form_section, progression, pitch_range
            )

            # Convert MelodyNote objects to Score Note objects and distribute across bars
            if melody_notes:
                notes_per_bar = max(1, len(melody_notes) // len(sect.bars))
                note_idx = 0

                for bar in sect.bars:
                    melody_voice = bar.add_voice(voice)
                    melody_voice.clear()

                    # Add notes for this bar
                    notes_for_bar = melody_notes[note_idx:note_idx + notes_per_bar]
                    for melody_note in notes_for_bar:
                        score_note = Note(
                            pitch=melody_note.pitch,
                            duration=melody_note.duration,
                            tie=False,
                            ornament=None
                        )
                        melody_voice.notes.append(score_note)

                    note_idx += notes_per_bar
                    if note_idx >= len(melody_notes):
                        break

            sect.character += f" | {voice}: {contour} melody ({range_low}-{range_high}, {character})"
            return f"Generated {contour} melody for {voice} in section '{section}' ({len(melody_notes)} notes)"

        except Exception as e:
            # Fallback: just record melody instruction
            sect.character += f" | {voice}: {contour} melody ({range_low}-{range_high}, {character})"
            return f"Generated {contour} melody for {voice} in section '{section}' (generation failed: {e})"

    def _parse_pitch_string(self, pitch_str: str) -> Pitch:
        """Parse a pitch string like 'C4' into a Pitch object."""
        # Extract note name and octave
        if len(pitch_str) < 2:
            raise ValueError(f"Invalid pitch string: {pitch_str}")

        note_part = pitch_str[:-1]  # Everything except last character
        octave_part = pitch_str[-1]  # Last character

        try:
            octave = int(octave_part)
            pitch_class = PitchClass.from_name(note_part)
            return Pitch(pitch_class, octave)
        except (ValueError, TypeError) as e:
            raise ValueError(f"Could not parse pitch '{pitch_str}': {e}")

    def _set_dynamics(self, section: str, voice: str, marks: List[Dict[str, Any]]) -> str:
        """Set dynamics with actual DynamicMark objects."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")

        try:
            beats_per_bar = sect.time_signature[0] * (4 / sect.time_signature[1])
            dynamics_added = 0

            for mark_info in marks:
                beat_position = float(mark_info['beat'])
                marking = mark_info['marking']

                # Find which bar this beat falls in
                current_beat = 0.0
                target_bar = None
                beat_in_bar = 0.0

                for bar in sect.bars:
                    if current_beat <= beat_position < current_beat + beats_per_bar:
                        target_bar = bar
                        beat_in_bar = beat_position - current_beat
                        break
                    current_beat += beats_per_bar

                if target_bar:
                    # Add voice if it doesn't exist
                    target_voice = target_bar.add_voice(voice)

                    # Create DynamicMark
                    from ..core.score import DynamicMark
                    dynamic_mark = DynamicMark(beat_offset=beat_in_bar, marking=marking)
                    target_voice.dynamics.append(dynamic_mark)
                    dynamics_added += 1

            dynamic_strs = [f"{m['marking']} at beat {m['beat']}" for m in marks]
            sect.character += f" | {voice} dynamics: {', '.join(dynamic_strs)}"

            return f"Set {dynamics_added} dynamic marks for {voice} in section '{section}': {', '.join(dynamic_strs)}"

        except Exception as e:
            # Fallback: just record the dynamic instruction
            dynamic_strs = [f"{m['marking']} at beat {m['beat']}" for m in marks]
            sect.character += f" | {voice} dynamics: {', '.join(dynamic_strs)}"
            return f"Set dynamics for {voice} in section '{section}': {', '.join(dynamic_strs)} (generation failed: {e})"

    def _set_articulation(self, section: str, voice: str, style: str) -> str:
        """Set articulation with actual voice updates."""
        sect = self.score.get_section(section)
        if not sect:
            return f"Section '{section}' not found"

        # Ensure instrument exists
        if voice not in self.score.get_instrument_names():
            self.score.add_instrument(voice, "strings")

        try:
            bars_updated = 0
            for bar in sect.bars:
                target_voice = bar.add_voice(voice)
                if style not in target_voice.articulations:
                    target_voice.articulations.append(style)
                    bars_updated += 1

            sect.character += f" | {voice}: {style}"
            return f"Set {style} articulation for {voice} in section '{section}' ({bars_updated} bars updated)"

        except Exception as e:
            # Fallback: just record the articulation instruction
            sect.character += f" | {voice}: {style}"
            return f"Set {style} articulation for {voice} in section '{section}' (generation failed: {e})"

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
