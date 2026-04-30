"""LLM-assisted expression and melody refinement using Claude."""

from __future__ import annotations
import json
from typing import Any, Optional

from ..core.form import FormGraph, FormSection
from ..generators.melody import MelodyNote
from ..core.pitch import Pitch, PitchClass

try:
    import anthropic
    ANTHROPIC_AVAILABLE = True
except ImportError:
    ANTHROPIC_AVAILABLE = False


class ExpressionAgent:
    """Uses Claude to add musical expression to mathematically-generated skeleton."""

    def __init__(self, api_key: str | None = None):
        """Initialize expression agent."""
        if not ANTHROPIC_AVAILABLE:
            raise ImportError("anthropic package not installed. Install with: pip install anthropic")

        self.client = anthropic.Anthropic(api_key=api_key) if api_key else None
        self._fallback_mode = api_key is None

    def refine_melody(
        self,
        melody: list[MelodyNote],
        context: str,
        style: str = "classical"
    ) -> list[MelodyNote]:
        """Refine melody with passing tones, ornaments, rhythmic variation."""
        if self._fallback_mode:
            return self._fallback_refine_melody(melody, context, style)

        # Prepare melody data for LLM
        melody_data = self._serialize_melody(melody)

        prompt = f"""
You are a musical composition expert. I have a basic melody that needs refinement to make it more expressive and musical.

Context: {context}
Style: {style}

Current melody (pitch name, duration in beats, articulation):
{melody_data}

Please suggest improvements to make this melody more expressive. Consider:
1. Adding passing tones between large intervals
2. Adding ornaments (trills, mordents, grace notes)
3. Varying rhythm to create more interest
4. Improving phrasing and articulation
5. Adding musical character appropriate to the context and style

Return your response as a JSON object with the following structure:
{{
    "refined_melody": [
        {{
            "pitch": "C4",
            "duration": 1.0,
            "articulation": "normal",
            "ornament": null,
            "reason": "explanation for this note"
        }},
        ...
    ],
    "overall_analysis": "explanation of changes made"
}}

Make minimal but impactful changes - don't completely rewrite the melody.
"""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=2000,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text
            return self._parse_melody_response(response_text, melody)

        except Exception as e:
            print(f"LLM refinement failed: {e}, using fallback")
            return self._fallback_refine_melody(melody, context, style)

    def _serialize_melody(self, melody: list[MelodyNote]) -> str:
        """Convert melody to readable format for LLM."""
        lines = []
        for i, note in enumerate(melody):
            pitch_name = note.pitch.name() if note.pitch else "REST"
            lines.append(f"{i+1:2d}. {pitch_name:<4} {note.duration:4.1f} beats  {note.articulation}")
        return "\n".join(lines)

    def _parse_melody_response(self, response_text: str, original_melody: list[MelodyNote]) -> list[MelodyNote]:
        """Parse LLM response and create refined melody."""
        try:
            # Extract JSON from response
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start == -1 or end == 0:
                raise ValueError("No JSON found in response")

            json_text = response_text[start:end]
            data = json.loads(json_text)

            refined_notes = []
            for note_data in data.get("refined_melody", []):
                try:
                    # Parse pitch
                    pitch_str = note_data.get("pitch", "C4")
                    if pitch_str.upper() == "REST":
                        pitch = None
                    else:
                        pitch = self._parse_pitch_string(pitch_str)

                    # Parse duration and articulation
                    duration = float(note_data.get("duration", 1.0))
                    articulation = note_data.get("articulation", "normal")

                    note = MelodyNote(pitch, duration, articulation)
                    refined_notes.append(note)

                except Exception as e:
                    print(f"Error parsing note: {e}")
                    continue

            return refined_notes if refined_notes else original_melody

        except Exception as e:
            print(f"Error parsing LLM response: {e}")
            return original_melody

    def _parse_pitch_string(self, pitch_str: str) -> Pitch:
        """Parse pitch string like 'C4' or 'F#5'."""
        if not pitch_str or len(pitch_str) < 2:
            return Pitch(PitchClass(0), 4)  # Default to C4

        # Extract note name and octave
        note_part = pitch_str[:-1]  # Everything except last character
        octave_part = pitch_str[-1]   # Last character

        try:
            octave = int(octave_part)
        except ValueError:
            octave = 4  # Default octave

        # Parse pitch class
        try:
            pitch_class = PitchClass.from_name(note_part)
            return Pitch(pitch_class, octave)
        except ValueError:
            return Pitch(PitchClass(0), octave)  # Default to C

    def _fallback_refine_melody(
        self,
        melody: list[MelodyNote],
        context: str,
        style: str
    ) -> list[MelodyNote]:
        """Fallback melody refinement when LLM is not available."""
        if not melody:
            return melody

        refined = []

        for i, note in enumerate(melody):
            refined.append(note)

            # Add passing tones between large intervals
            if i < len(melody) - 1 and note.pitch and melody[i + 1].pitch:
                interval = melody[i + 1].pitch.midi_number() - note.pitch.midi_number()

                if abs(interval) > 3:  # Larger than a minor third
                    # Add a passing tone
                    passing_midi = note.pitch.midi_number() + (1 if interval > 0 else -1)
                    passing_pc = PitchClass(passing_midi % 12)
                    passing_octave = passing_midi // 12 - 1
                    passing_pitch = Pitch(passing_pc, passing_octave)

                    # Shorten original note and add passing tone
                    note.duration *= 0.7
                    passing_note = MelodyNote(
                        passing_pitch,
                        note.duration * 0.3,
                        "staccato"
                    )
                    refined.append(passing_note)

        return refined

    def add_dynamics(self, score_data: dict, form: FormGraph) -> dict:
        """Add dynamic markings, crescendos, diminuendos based on form."""
        if self._fallback_mode:
            return self._fallback_add_dynamics(score_data, form)

        # Serialize form and score for LLM
        form_description = self._serialize_form(form)
        score_description = self._serialize_score_for_dynamics(score_data)

        prompt = f"""
You are a musical expression expert. I need help adding dynamic markings to a musical score based on its formal structure.

Form structure:
{form_description}

Score information:
{score_description}

Please suggest appropriate dynamic markings for each section. Consider:
1. The character and mood of each section
2. Natural musical phrases and climaxes
3. Transitions between sections
4. Style-appropriate dynamic ranges

Return your response as a JSON object:
{{
    "dynamics": [
        {{
            "measure": 1,
            "beat": 1,
            "dynamic": "mp",
            "type": "absolute",
            "reason": "explanation"
        }},
        {{
            "measure": 8,
            "beat": 1,
            "dynamic": "crescendo",
            "type": "gradual",
            "duration": 4,
            "reason": "explanation"
        }}
    ],
    "analysis": "overall dynamic plan explanation"
}}

Use standard dynamic markings: ppp, pp, p, mp, mf, f, ff, fff, crescendo, diminuendo.
"""

        try:
            response = self.client.messages.create(
                model="claude-3-5-sonnet-20241022",
                max_tokens=1500,
                messages=[{"role": "user", "content": prompt}]
            )

            response_text = response.content[0].text
            return self._parse_dynamics_response(response_text, score_data)

        except Exception as e:
            print(f"LLM dynamics failed: {e}, using fallback")
            return self._fallback_add_dynamics(score_data, form)

    def _serialize_form(self, form: FormGraph) -> str:
        """Convert form to readable description."""
        sections = form.sections()
        description = []

        for section in sections:
            description.append(
                f"- {section.name}: {section.bars} bars, {section.key.name()} key, "
                f"{section.character} character, {section.dynamic_range[0]}-{section.dynamic_range[1]} range"
            )

        return "\n".join(description)

    def _serialize_score_for_dynamics(self, score_data: dict) -> str:
        """Convert score data to description for dynamics."""
        # This is a simplified version - would need actual score structure
        total_measures = score_data.get("total_measures", 32)
        instruments = score_data.get("instruments", ["Piano"])

        return f"""
Total measures: {total_measures}
Instruments: {', '.join(instruments)}
Time signature: {score_data.get('time_signature', '4/4')}
Tempo: {score_data.get('tempo', 120)} BPM
"""

    def _parse_dynamics_response(self, response_text: str, original_score: dict) -> dict:
        """Parse LLM dynamics response."""
        try:
            start = response_text.find('{')
            end = response_text.rfind('}') + 1
            if start == -1 or end == 0:
                raise ValueError("No JSON found in response")

            json_text = response_text[start:end]
            data = json.loads(json_text)

            # Add dynamics to score data
            enhanced_score = original_score.copy()
            enhanced_score["dynamics"] = data.get("dynamics", [])
            enhanced_score["dynamic_analysis"] = data.get("analysis", "")

            return enhanced_score

        except Exception as e:
            print(f"Error parsing dynamics response: {e}")
            return original_score

    def _fallback_add_dynamics(self, score_data: dict, form: FormGraph) -> dict:
        """Fallback dynamics when LLM is not available."""
        dynamics = []
        measure = 1

        for section in form.sections():
            # Add initial dynamic for section
            section_dynamic = self._get_section_dynamic(section)
            dynamics.append({
                "measure": measure,
                "beat": 1,
                "dynamic": section_dynamic,
                "type": "absolute"
            })

            measure += section.bars

        enhanced_score = score_data.copy()
        enhanced_score["dynamics"] = dynamics
        return enhanced_score

    def _get_section_dynamic(self, section: FormSection) -> str:
        """Get appropriate dynamic for section character."""
        character_dynamics = {
            "lyrical": "mp",
            "dramatic": "f",
            "playful": "mf",
            "peaceful": "p",
            "heroic": "ff",
            "mysterious": "pp",
        }
        return character_dynamics.get(section.character, "mf")

    def add_articulation(self, melody: list[MelodyNote], style: str) -> list[MelodyNote]:
        """Add staccato, legato, accents, etc. based on style."""
        if self._fallback_mode:
            return self._fallback_add_articulation(melody, style)

        # This would use LLM in full implementation
        # For now, use fallback
        return self._fallback_add_articulation(melody, style)

    def _fallback_add_articulation(self, melody: list[MelodyNote], style: str) -> list[MelodyNote]:
        """Fallback articulation when LLM is not available."""
        style_articulations = {
            "classical": {"normal": 0.6, "legato": 0.3, "staccato": 0.1},
            "romantic": {"normal": 0.4, "legato": 0.5, "accent": 0.1},
            "baroque": {"normal": 0.5, "staccato": 0.3, "accent": 0.2},
            "jazz": {"normal": 0.4, "staccato": 0.3, "accent": 0.3},
        }

        weights = style_articulations.get(style, {"normal": 1.0})

        # Simple rule-based articulation
        enhanced_melody = []
        for i, note in enumerate(melody):
            if note.articulation == "normal":
                # Apply style-based articulation
                if style == "classical" and i % 4 == 3:  # Fourth notes get staccato
                    note.articulation = "staccato"
                elif style == "romantic" and note.duration >= 2.0:  # Long notes get legato
                    note.articulation = "legato"

            enhanced_melody.append(note)

        return enhanced_melody