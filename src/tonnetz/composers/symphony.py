"""SymphonyComposer — produces a 4-movement symphony from a seed motif.

Pure-math pipeline (no LLM):

    seed motif  ─┐
                 ├─►  MotifTransformer  ──►  per-bar solo line
    FormGraph  ──┘                       │
                                         │
    diatonic chord plan  ──►  VoiceLeadingOptimizer  ──►  4-voice voicings
                                         │
    EuclideanRhythm + FigurationEngine ──┘──►  accompaniment textures
                                         │
                                         ▼
                              Score (sections / bars / voices)
"""

from __future__ import annotations
from dataclasses import dataclass
from typing import List, Sequence

from ..core.pitch import Pitch, PitchClass, Chord, Voicing
from ..core.score import Score, Section, Bar, Voice, Note, Key, Instrument
from ..core.motif import Motif, MotifNote
from ..core.form_graph import FormGraph, FormPlan, FormBlock
from ..core.voice_leading import VoiceLeadingOptimizer, VoiceRange
from ..generators.figuration import FigurationEngine
from ..generators.rhythm import euclidean, to_durations, TRESILLO, CINQUILLO


# Mapping: voicing pitch index → instrument name
DEFAULT_QUARTET_VOICE_TO_INSTRUMENT = {
    0: "Cello",       # bass
    1: "Viola",       # tenor
    2: "Violin II",   # alto
    3: "Violin I",    # soprano
}

DEFAULT_INSTRUMENTS = [
    Instrument(name="Solo Violin", family="strings", clef="treble"),
    Instrument(name="Violin I",    family="strings", clef="treble"),
    Instrument(name="Violin II",   family="strings", clef="treble"),
    Instrument(name="Viola",       family="strings", clef="alto"),
    Instrument(name="Cello",       family="strings", clef="bass"),
]


@dataclass
class MovementSpec:
    """Plan for one movement."""
    name: str
    plan: FormPlan
    tempo: int
    texture: str   # "sustained" | "alberti" | "broken_euclid" | "tremolo"


class SymphonyComposer:
    """Top-level: seed motif + key + instruments → 4-movement symphony Score."""

    def __init__(
        self,
        key_root: str = "F",
        mode: str = "minor",
        seed_motif: Sequence[int] = (0, 3, 7, 5, 3),
        instruments: Sequence[Instrument] | None = None,
    ):
        self.key_pc = PitchClass.from_name(key_root)
        self.mode = mode
        self.seed_motif = Motif.from_intervals(seed_motif, duration=1.0)
        self.instruments = list(instruments) if instruments else list(DEFAULT_INSTRUMENTS)
        self.optimizer = VoiceLeadingOptimizer(n_voices=4)
        self.figuration = FigurationEngine()

    # ----------------------------------------------------------------- public
    def compose(self, title: str = "Math Symphony") -> Score:
        score = Score(
            title=title,
            key=Key(self.key_pc, self.mode),
            tempo=120,
            time_signature=(4, 4),
        )
        score.instruments = list(self.instruments)

        movements = self._plan_movements()
        for mv in movements:
            self._render_movement(score, mv)
        return score

    # ----------------------------------------------------------- planning
    def _plan_movements(self) -> List[MovementSpec]:
        return [
            MovementSpec(
                name="I-Allegro",
                plan=FormGraph.sonata(self.key_pc, self.mode, total_bars=48),
                tempo=132,
                texture="sustained",
            ),
            MovementSpec(
                name="II-Adagio",
                plan=FormGraph.variations(
                    self.key_pc, "major" if self.mode == "minor" else "minor",
                    n_variations=3, theme_bars=12,
                ),
                tempo=60,
                texture="alberti",
            ),
            MovementSpec(
                name="III-Scherzo",
                plan=FormGraph.scherzo_aba(self.key_pc, self.mode, total_bars=36),
                tempo=168,
                texture="broken_euclid",
            ),
            MovementSpec(
                name="IV-Presto",
                plan=FormGraph.rondo(
                    self.key_pc, "major" if self.mode == "minor" else "minor",
                    total_bars=60,
                ),
                tempo=192,
                texture="tremolo",
            ),
        ]

    # ----------------------------------------------------------- rendering
    def _render_movement(self, score: Score, mv: MovementSpec) -> None:
        for block in mv.plan.in_order():
            section_key = Key(block.key, block.mode)
            section = score.add_section(
                name=f"{mv.name}-{block.name}",
                bars=block.bars,
                key=section_key,
                tempo=mv.tempo,
                character=block.character,
            )
            section.time_signature = (4, 4)
            self._render_block(section, block, mv.texture, section_key)

    def _render_block(
        self,
        section: Section,
        block: FormBlock,
        texture: str,
        key: Key,
    ) -> None:
        self._current_texture = texture
        # 1) Make a chord-per-bar plan of length block.bars by cycling chord plan.
        per_bar_chords: list[Chord] = []
        for i in range(block.bars):
            per_bar_chords.append(block.chords[i % len(block.chords)])

        # 2) Voice the entire progression with per-voice register DP.
        try:
            voicings = self.optimizer.realize_progression(per_bar_chords)
        except ValueError:
            # Fallback: empty bars
            return

        # 3) Bar-by-bar populate instrument voices.
        for bar_idx, (bar, chord, voicing) in enumerate(
            zip(section.bars, per_bar_chords, voicings)
        ):
            self._fill_accompaniment(bar, voicing, texture, key)
            self._fill_solo(bar, chord, key, bar_idx)

    # ---------------------------------------------------- accompaniment writers
    def _fill_accompaniment(
        self,
        bar: Bar,
        voicing: Voicing,
        texture: str,
        key: Key,
    ) -> None:
        """Place chord voices into Cello/Viola/Vln II/Vln I."""
        for voice_idx, instr_name in DEFAULT_QUARTET_VOICE_TO_INSTRUMENT.items():
            if voice_idx >= len(voicing.pitches):
                continue
            v = bar.add_voice(instr_name)
            self._write_accompaniment_voice(v, voicing, voice_idx, texture, key)

    def _write_accompaniment_voice(
        self,
        voice: Voice,
        voicing: Voicing,
        voice_idx: int,
        texture: str,
        key: Key,
    ) -> None:
        pitch = voicing.pitches[voice_idx]
        if texture == "sustained":
            voice.add_note(pitch, duration=4.0)
            return

        if texture == "alberti" and voice_idx == 0:
            # Bass holds the root, others handled separately.
            voice.add_note(pitch, duration=4.0)
            return

        if texture == "alberti":
            # Alberti only on inner/upper voices: bottom-top-middle-top × 2 = 8 notes
            try:
                notes = self.figuration.alberti(voicing, beats=4.0)
            except ValueError:
                notes = [Note(pitch=pitch, duration=4.0)]
            # Each voice plays only its own slot's note pattern; pull pitches at this idx.
            sorted_pitches = sorted(voicing.pitches, key=lambda p: p.midi_number())
            mine = sorted_pitches[voice_idx]
            for n in notes:
                if n.pitch == mine:
                    voice.add_note(n.pitch, n.duration)
                else:
                    voice.add_rest(n.duration)
            return

        if texture == "broken_euclid":
            # Use cinquillo across the 4-beat bar; each voice plays its own onsets.
            pattern = euclidean(*CINQUILLO)
            durs = to_durations(pattern, slot_duration=4.0 / len(pattern))
            # Round-robin onsets across voices
            for i, dur in enumerate(durs):
                if i % 4 == voice_idx:
                    voice.add_note(pitch, dur)
                else:
                    voice.add_rest(dur)
            return

        if texture == "tremolo":
            # Sixteenth-note tremolo on each voice.
            n = 16
            d = 4.0 / n
            for _ in range(n):
                voice.add_note(pitch, d)
            return

        # Default fallback
        voice.add_note(pitch, duration=4.0)

    # Per-bar rhythm patterns (always sum to 4 beats; only standard subdivisions).
    # Index keyed by (texture, transformation_op).
    _SOLO_RHYTHM = {
        # Default rhythm fits 5 motif notes into 4 beats: 1+1+0.5+0.5+1
        "sustained":     [1.0, 1.0, 0.5, 0.5, 1.0],
        "alberti":       [2.0, 1.0, 0.5, 0.25, 0.25],
        "broken_euclid": [0.5, 0.5, 1.0, 1.0, 1.0],
        "tremolo":       [0.5, 0.5, 0.5, 0.5, 2.0],
    }

    # ----------------------------------------------------- solo writer
    def _fill_solo(self, bar: Bar, chord: Chord, key: Key, bar_idx: int) -> None:
        """Solo Violin: a motif transformation rooted at the chord, exactly 4 beats."""
        v = bar.add_voice("Solo Violin")

        # Choose transformation by bar index (deterministic):
        m = self.seed_motif
        op = bar_idx % 4
        if op == 1:
            m = m.invert()
        elif op == 2:
            m = m.retrograde()
        elif op == 3:
            m = m.invert().retrograde()

        if not m.notes:
            v.add_rest(4.0)
            return

        # Pick a clean rhythm template (sum = 4 beats, power-of-2 durations).
        texture = self._current_texture
        rhythm = list(self._SOLO_RHYTHM.get(texture, self._SOLO_RHYTHM["sustained"]))

        # Repeat the last motif note if rhythm has more slots than the motif.
        notes = list(m.notes)
        while len(notes) < len(rhythm):
            notes.append(notes[-1])
        notes = notes[: len(rhythm)]

        root_pitch = self._motif_root_pitch_for(chord)
        for note, dur in zip(notes, rhythm):
            pitch = root_pitch + note.interval
            v.add_note(pitch, duration=dur)

    def _motif_root_pitch_for(self, chord: Chord) -> Pitch:
        """Place the motif root in the violin register (G4-A5)."""
        root_pc = chord.root() if hasattr(chord, "root") else next(iter(chord.pitch_classes))
        # Pick octave 5 by default, drop down if it pushes the motif too high.
        base = Pitch(root_pc, 5)
        # Estimate the highest pitch the motif would reach
        max_iv = max(n.interval for n in self.seed_motif.notes)
        if base.midi_number() + max_iv > 96:
            base = Pitch(root_pc, 4)
        return base
