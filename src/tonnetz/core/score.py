"""Score data structures for mutable composition state.

Supports addressing by section/voice/bar for the LLM Conductor.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Union
import json

from .pitch import Pitch, PitchClass


@dataclass
class Key:
    """Musical key signature."""
    root: PitchClass
    mode: str = "major"  # "major", "minor", "dorian", etc.

    def __str__(self) -> str:
        return f"{self.root.name()} {self.mode}"

    def to_dict(self) -> dict:
        """Serialize to dict for LLM context."""
        return {
            "root": self.root.name(),
            "mode": self.mode
        }


@dataclass
class DynamicMark:
    """Dynamic marking at a specific beat offset."""
    beat_offset: float
    marking: str  # "pp", "ff", "crescendo", "diminuendo", etc.

    def to_dict(self) -> dict:
        return {
            "beat": self.beat_offset,
            "marking": self.marking
        }


@dataclass
class Note:
    """A single note or rest."""
    pitch: Optional[Pitch]  # None = rest
    duration: float  # in beats (1.0 = quarter, 0.25 = 16th)
    tie: bool = False
    ornament: Optional[str] = None  # "trill", "mordent", "turn", etc.
    # Free-form LilyPond tokens appended after the note (e.g. r"\(", r"\)",
    # r"\fermata", r"\breathe", r"^\markup{\italic \"con sordino\"}"). Each
    # entry is a single token string.
    attachments: List[str] = field(default_factory=list)

    @property
    def is_rest(self) -> bool:
        return self.pitch is None

    def to_dict(self) -> dict:
        return {
            "pitch": self.pitch.to_dict() if self.pitch else None,
            "duration": self.duration,
            "tie": self.tie,
            "ornament": self.ornament,
            "attachments": list(self.attachments),
        }


@dataclass
class Voice:
    """Sequence of notes/rests for one voice part."""
    notes: List[Note] = field(default_factory=list)
    dynamics: List[DynamicMark] = field(default_factory=list)
    articulations: List[str] = field(default_factory=list)  # "legato", "staccato", etc.

    def total_duration(self) -> float:
        """Sum of all note durations in beats."""
        return sum(note.duration for note in self.notes)

    def add_note(self, pitch: Optional[Pitch], duration: float,
                 tie: bool = False, ornament: Optional[str] = None) -> None:
        """Add a note or rest to this voice."""
        self.notes.append(Note(pitch=pitch, duration=duration, tie=tie, ornament=ornament))

    def add_rest(self, duration: float) -> None:
        """Add a rest to this voice."""
        self.add_note(None, duration)

    def clear(self) -> None:
        """Clear all notes and markings."""
        self.notes.clear()
        self.dynamics.clear()
        self.articulations.clear()

    def to_dict(self) -> dict:
        return {
            "notes": [note.to_dict() for note in self.notes],
            "dynamics": [dyn.to_dict() for dyn in self.dynamics],
            "articulations": self.articulations
        }


@dataclass
class Bar:
    """One measure containing voices."""
    number: int
    voices: Dict[str, Voice] = field(default_factory=dict)  # instrument_name -> Voice
    # Bar-level markup that should appear once at the start of the bar,
    # outside any specific voice (tempo changes, rehearsal marks, etc).
    # Each entry is a raw LilyPond token string (e.g. r"\tempo 4 = 58").
    leading_markup: List[str] = field(default_factory=list)

    def add_voice(self, instrument: str) -> Voice:
        """Add a new voice for the given instrument."""
        if instrument not in self.voices:
            self.voices[instrument] = Voice()
        return self.voices[instrument]

    def get_voice(self, instrument: str) -> Optional[Voice]:
        """Get voice for instrument, or None if not present."""
        return self.voices.get(instrument)

    def remove_voice(self, instrument: str) -> None:
        """Remove voice for instrument."""
        self.voices.pop(instrument, None)

    def to_dict(self) -> dict:
        return {
            "number": self.number,
            "voices": {instr: voice.to_dict() for instr, voice in self.voices.items()}
        }


@dataclass
class Section:
    """A named section of the score."""
    name: str
    key: Key
    tempo: int = 120
    bars: List[Bar] = field(default_factory=list)
    character: str = ""  # "shivering", "lyrical", "storm", etc.
    time_signature: tuple[int, int] = (4, 4)

    def add_bars(self, count: int) -> None:
        """Add empty bars to this section."""
        start_num = len(self.bars) + 1
        for i in range(count):
            self.bars.append(Bar(number=start_num + i))

    def get_bar(self, bar_number: int) -> Optional[Bar]:
        """Get bar by number (1-indexed)."""
        if 1 <= bar_number <= len(self.bars):
            return self.bars[bar_number - 1]
        return None

    def total_bars(self) -> int:
        return len(self.bars)

    def total_beats(self) -> float:
        """Total beats in this section."""
        beats_per_bar = self.time_signature[0] * (4 / self.time_signature[1])
        return len(self.bars) * beats_per_bar

    def get_voice_range(self, instrument: str, from_bar: int, to_bar: int) -> List[Note]:
        """Get all notes from a voice across a bar range."""
        notes = []
        for bar_num in range(from_bar, to_bar + 1):
            bar = self.get_bar(bar_num)
            if bar and instrument in bar.voices:
                notes.extend(bar.voices[instrument].notes)
        return notes

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "key": self.key.to_dict(),
            "tempo": self.tempo,
            "time_signature": list(self.time_signature),
            "character": self.character,
            "bars": [bar.to_dict() for bar in self.bars],
            "total_bars": self.total_bars()
        }


@dataclass
class Instrument:
    """Instrument specification for orchestration."""
    name: str
    family: str  # "strings", "woodwinds", "brass", "percussion", "keyboard"
    clef: str = "treble"  # "treble", "bass", "alto", "tenor"

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "family": self.family,
            "clef": self.clef
        }


@dataclass
class Score:
    """The complete mutable score - central document for composition."""
    title: str = "Untitled"
    key: Key = field(default_factory=lambda: Key(PitchClass(0), "major"))  # C major default
    tempo: int = 120  # BPM
    time_signature: tuple[int, int] = (4, 4)
    instruments: List[Instrument] = field(default_factory=list)
    sections: List[Section] = field(default_factory=list)

    def add_section(self, name: str, bars: int, key: Optional[Key] = None,
                    tempo: Optional[int] = None, character: str = "") -> Section:
        """Add a new section to the score."""
        section_key = key if key else self.key
        section_tempo = tempo if tempo else self.tempo

        section = Section(
            name=name,
            key=section_key,
            tempo=section_tempo,
            character=character,
            time_signature=self.time_signature
        )
        section.add_bars(bars)
        self.sections.append(section)
        return section

    def get_section(self, name: str) -> Optional[Section]:
        """Get section by name."""
        for section in self.sections:
            if section.name == name:
                return section
        return None

    def remove_section(self, name: str) -> bool:
        """Remove section by name. Returns True if removed."""
        for i, section in enumerate(self.sections):
            if section.name == name:
                del self.sections[i]
                return True
        return False

    def reorder_sections(self, order: List[str]) -> None:
        """Reorder sections according to provided list of names."""
        section_map = {s.name: s for s in self.sections}
        self.sections = [section_map[name] for name in order if name in section_map]

    def total_bars(self) -> int:
        """Total bars across all sections."""
        return sum(section.total_bars() for section in self.sections)

    def add_instrument(self, name: str, family: str, clef: str = "treble") -> Instrument:
        """Add an instrument to the score."""
        instrument = Instrument(name=name, family=family, clef=clef)
        self.instruments.append(instrument)
        return instrument

    def get_instrument_names(self) -> List[str]:
        """Get list of all instrument names."""
        return [instr.name for instr in self.instruments]

    def to_dict(self) -> dict:
        """Serialize score to dict for LLM context."""
        return {
            "title": self.title,
            "key": self.key.to_dict(),
            "tempo": self.tempo,
            "time_signature": list(self.time_signature),
            "instruments": [instr.to_dict() for instr in self.instruments],
            "sections": [section.to_dict() for section in self.sections],
            "total_bars": self.total_bars()
        }

    def compact_dict(
        self,
        *,
        max_bars_per_section: int = 2,
        max_notes_per_voice: int = 12,
    ) -> dict:
        """Compact serialization for LLM prompting.

        The full score (with every 16th note) quickly becomes too large for
        iterative LLM loops. This method produces a small but informative
        summary that still lets an LLM critique structure, density, registers,
        dynamics, and orchestration.
        """

        def _voice_stats(voice: Voice) -> dict:
            pitches = [n.pitch for n in voice.notes if n.pitch]
            midi = [p.midi_number() for p in pitches]

            total_beats = sum(n.duration for n in voice.notes)
            unique_pcs = sorted({p.pitch_class.name() for p in pitches})

            # Show a small prefix of note tokens to make the critique concrete
            token_notes = []
            for n in voice.notes[:max_notes_per_voice]:
                if n.pitch is None:
                    token_notes.append({"r": n.duration})
                else:
                    token_notes.append({"p": n.pitch.name(), "d": n.duration, "o": n.ornament})

            return {
                "note_count": len(voice.notes),
                "total_beats": total_beats,
                "range_midi": [min(midi), max(midi)] if midi else None,
                "unique_pitch_classes": unique_pcs,
                "dynamics": [d.to_dict() for d in voice.dynamics[:6]],
                "articulations": voice.articulations[:6],
                "notes_preview": token_notes,
            }

        sections_out = []
        for section in self.sections:
            bars_preview = []

            # Preview first + last bars (up to max_bars_per_section total)
            first = section.bars[: max_bars_per_section // 2 or 1]
            last = section.bars[-(max_bars_per_section - len(first)) :] if section.bars else []
            preview_bars = first + [b for b in last if b not in first]

            for bar in preview_bars:
                bar_info = {"number": bar.number, "voices": {}}
                for instr_name, voice in bar.voices.items():
                    if voice.notes:
                        bar_info["voices"][instr_name] = _voice_stats(voice)
                bars_preview.append(bar_info)

            sections_out.append({
                "name": section.name,
                "key": section.key.to_dict(),
                "tempo": section.tempo,
                "time_signature": list(section.time_signature),
                "character": section.character,
                "bars": section.total_bars(),
                "bars_preview": bars_preview,
            })

        return {
            "title": self.title,
            "key": self.key.to_dict(),
            "tempo": self.tempo,
            "time_signature": list(self.time_signature),
            "instruments": [instr.to_dict() for instr in self.instruments],
            "sections": sections_out,
            "total_bars": self.total_bars(),
        }

    def to_json(self) -> str:
        """Serialize to JSON string."""
        return json.dumps(self.to_dict(), indent=2)

    def compact_json(
        self,
        *,
        max_bars_per_section: int = 2,
        max_notes_per_voice: int = 12,
    ) -> str:
        """Compact JSON representation (see compact_dict)."""
        return json.dumps(
            self.compact_dict(
                max_bars_per_section=max_bars_per_section,
                max_notes_per_voice=max_notes_per_voice,
            ),
            indent=2,
        )

    def summary(self) -> str:
        """Brief human-readable summary."""
        sections_info = []
        for section in self.sections:
            sections_info.append(f"{section.name} ({section.total_bars()} bars, {section.key}, {section.tempo} BPM)")

        return f"""Score: {self.title}
Key: {self.key}
Tempo: {self.tempo} BPM
Time Signature: {self.time_signature[0]}/{self.time_signature[1]}
Instruments: {', '.join(self.get_instrument_names())}
Sections: {'; '.join(sections_info)}
Total bars: {self.total_bars()}"""
