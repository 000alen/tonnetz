"""ArtComposer — short, intimate piece generator (ABA' form).

Designed for chamber works of 30-60 bars (think Dedicatoria, an Albéniz
miniature, a Schumann Albumblatt). The piece always follows ABA' and uses:

  * Modulation (pivot or chromatic) for the B section's contrasting key
  * Cadences (PAC, HC, Phrygian) at every phrase ending
  * Non-chord tones (passing, neighbor, suspension) for line shaping
  * Counterpoint validation + repair on the inner/outer voices
  * Per-section tension curve with climax at φ⁻¹ ≈ 0.618 of B
  * Texture variety (solo, duet, tutti) and figuration variety
    (sustained, alberti, arpeggio) per phrase
  * Mode-aware scale handling (melodic minor up, natural minor down)
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Sequence, Tuple

from ..core.pitch import Pitch, PitchClass, Chord, Voicing
from ..core.score import Score, Section, Bar, Voice, Note, Key, Instrument, DynamicMark
from ..core.motif import Motif
from ..core.scales import Scale
from ..core.form_graph import PHI
from ..core.voice_leading import VoiceLeadingOptimizer, VoiceRange
from ..core import counterpoint as cpt
from ..core import nonchord as nct
from ..core import cadences as cad
from ..core import modulation as mod
from ..generators.figuration import FigurationEngine


# Range guards: keep cello above C2 and violin below C7.
CELLO_MIN_MIDI = 36   # C2
VIOLIN_MAX_MIDI = 96  # C7

DEFAULT_INSTRUMENTS = [
    Instrument(name="Solo Violin", family="strings", clef="treble"),
    Instrument(name="Violin I",    family="strings", clef="treble"),
    Instrument(name="Violin II",   family="strings", clef="treble"),
    Instrument(name="Viola",       family="strings", clef="alto"),
    Instrument(name="Cello",       family="strings", clef="bass"),
]
QUARTET_VOICE_TO_INSTRUMENT = {
    0: "Cello",
    1: "Viola",
    2: "Violin II",
    3: "Violin I",
}


@dataclass
class ArtSectionPlan:
    """Plan for one ABA' section."""
    name: str
    bars: int
    key: Key
    chords: Tuple[Chord, ...]
    character: str
    base_dynamic: str
    figuration: str        # default texture for upper voices
    cadence: cad.CadenceType


@dataclass
class HarmonicEvent:
    bar: int
    beat: float
    duration: float
    chord: Chord
    cadential: str = ""


@dataclass
class TextureFrame:
    bar: int
    mode: str               # "tutti" | "duet" | "solo" | "trio"
    figuration: str
    dynamic: str
    tension: float
    plays_solo: bool = True
    plays_violin1: bool = True
    plays_violin2: bool = True
    plays_viola: bool = True
    plays_cello: bool = True


# ============================================================================
class ArtComposer:
    """Compose a short, intimate ABA' string-quartet piece."""

    def __init__(
        self,
        key_root: str = "Db",
        mode: str = "major",
        seed_motif: Sequence[int] = (0, 2, 4, 5),
        emotional_arc: str = "tender, longing, reconciled",
        tempo: int = 66,
        time_signature: Tuple[int, int] = (3, 4),
        section_bars: Tuple[int, int, int] = (12, 16, 12),
        instruments: Sequence[Instrument] | None = None,
    ):
        self.key_pc = PitchClass.from_name(key_root)
        self.mode = mode
        self.seed_motif = Motif.from_intervals(seed_motif, duration=1.0)
        self.emotional_arc = emotional_arc
        self.tempo = tempo
        self.time_signature = time_signature
        self.section_bars = section_bars
        self.instruments = list(instruments) if instruments else list(DEFAULT_INSTRUMENTS)
        self.optimizer = VoiceLeadingOptimizer(n_voices=4)
        self.figuration = FigurationEngine()

    # ---------------------------------------------------------------- public
    def compose(self, title: str = "Art Piece") -> Score:
        score = Score(
            title=title,
            key=Key(self.key_pc, self.mode),
            tempo=self.tempo,
            time_signature=self.time_signature,
        )
        score.instruments = list(self.instruments)

        plans = self._plan_sections()
        for plan in plans:
            section = score.add_section(
                name=plan.name,
                bars=plan.bars,
                key=plan.key,
                tempo=self.tempo,
                character=plan.character,
            )
            section.time_signature = self.time_signature
            self._render_section(section, plan)
        return score

    # -------------------------------------------------------- planning
    def _plan_sections(self) -> List[ArtSectionPlan]:
        a_bars, b_bars, ap_bars = self.section_bars

        home = mod.Key(self.key_pc, self.mode)
        # Choose the B-section key by emotional arc:
        #  - "longing", "doubt"          → relative minor
        #  - "darker"                    → parallel minor
        #  - "brighter"                  → dominant
        arc = self.emotional_arc.lower()
        if any(w in arc for w in ("doubt", "longing", "wistful", "melanchol")):
            b_key = mod.Key(self.key_pc.transpose(9 if self.mode == "major" else 3),
                            "minor" if self.mode == "major" else "major")
        elif "darker" in arc:
            b_key = mod.Key(self.key_pc, "minor" if self.mode == "major" else "major")
        else:
            # contrast in dominant
            b_key = mod.Key(self.key_pc.transpose(7), self.mode)

        a_chords = self._build_progression(home)
        b_chords = self._build_progression(b_key)
        ap_chords = self._build_progression(home)

        return [
            ArtSectionPlan(
                name="A",
                bars=a_bars,
                key=Key(home.tonic, home.mode),
                chords=a_chords,
                character="lyrical, intimate",
                base_dynamic="p",
                figuration="sustained",
                cadence=cad.CadenceType.HALF,
            ),
            ArtSectionPlan(
                name="B",
                bars=b_bars,
                key=Key(b_key.tonic, b_key.mode),
                chords=b_chords,
                character="searching, climactic",
                base_dynamic="mp",
                figuration="alberti",
                cadence=(cad.CadenceType.PHRYGIAN
                         if b_key.mode in ("minor", "natural_minor")
                         else cad.CadenceType.HALF),
            ),
            ArtSectionPlan(
                name="A_prime",
                bars=ap_bars,
                key=Key(home.tonic, home.mode),
                chords=ap_chords,
                character="reconciled, fuller",
                base_dynamic="mp",
                figuration="arpeggio",
                cadence=cad.CadenceType.PERFECT_AUTHENTIC,
            ),
        ]

    def _build_progression(self, k: mod.Key) -> Tuple[Chord, ...]:
        """A simple 4-chord plan: I - vi - IV - V (or i - VI - iv - V)."""
        scale = k.scale()
        triads = scale.diatonic_chords(3)
        # I, vi, IV, V (1-indexed → idx 0,5,3,4)
        if k.mode in ("major", "ionian"):
            idxs = [0, 5, 3, 4]
        else:
            idxs = [0, 5, 3, 4]  # i, VI, iv, v (or V if harmonic)
        return tuple(triads[i] for i in idxs)

    # =====================================================================
    # Section rendering
    # =====================================================================
    def _render_section(self, section: Section, plan: ArtSectionPlan) -> None:
        beats_per_bar = float(self.time_signature[0])

        events = self._harmonic_rhythm_plan(plan, beats_per_bar)
        chord_stream = [ev.chord for ev in events]
        try:
            voicings = self.optimizer.realize_progression(chord_stream)
        except ValueError:
            return
        voicings = self._repair_counterpoint(voicings)
        voicings = self._apply_cadential_suspensions(voicings, events)

        textures = self._texture_plan(plan, beats_per_bar)
        scale_asc, scale_desc = self._scales_for(plan.key)
        melody_per_bar = self._compose_melody(
            plan, events, voicings, textures, scale_asc, scale_desc, beats_per_bar,
        )

        for bar_idx, bar in enumerate(section.bars):
            tex = textures[bar_idx]
            bar_events = [e for e in events if e.bar == bar_idx]
            self._fill_bar(
                bar=bar,
                bar_idx=bar_idx,
                bar_events=bar_events,
                voicings=voicings,
                texture=tex,
                key=plan.key,
                scale=scale_asc,
                melody=melody_per_bar[bar_idx],
                beats_per_bar=beats_per_bar,
            )

    # --------------------------------------------- harmonic rhythm
    def _harmonic_rhythm_plan(
        self,
        plan: ArtSectionPlan,
        beats_per_bar: float,
    ) -> List[HarmonicEvent]:
        n = plan.bars
        if n <= 0 or not plan.chords:
            return []

        cad_mode = "major" if plan.key.mode in ("major", "ionian") else "minor"
        cad_chords = cad.generate(plan.cadence, plan.key.root, cad_mode)
        cad_label = self._cadence_label(plan.cadence)
        body = list(plan.chords)
        ci = 0

        def nxt() -> Chord:
            nonlocal ci
            c = body[ci % len(body)]
            ci += 1
            return c

        events: list[HarmonicEvent] = []
        # Opening: lyrical — one chord per 2 bars
        opening = min(2, n // 4 or 1)
        cad_bars = min(2, n // 4 or 1)
        bar = 0
        # Lyrical opening (1 chord per 2 bars when room permits)
        while bar < opening:
            ch = nxt()
            if bar + 1 < opening:
                events.append(HarmonicEvent(bar, 0.0, beats_per_bar * 2, ch))
                bar += 2
            else:
                events.append(HarmonicEvent(bar, 0.0, beats_per_bar, ch))
                bar += 1

        # Middle: 1 chord per bar
        middle_end = n - cad_bars
        while bar < middle_end:
            events.append(HarmonicEvent(bar, 0.0, beats_per_bar, nxt()))
            bar += 1

        # Cadence: pen-ult bar splits into PD + D, last bar resolves
        if cad_bars >= 2 and len(cad_chords) >= 2 and bar + 1 < n:
            half = beats_per_bar / 2
            penult = bar
            last = bar + 1
            events.append(HarmonicEvent(penult, 0.0, half, cad_chords[0]))
            events.append(HarmonicEvent(penult, half, half, cad_chords[1], cadential=cad_label))
            tonic = self._tonic_chord(plan.key.root, plan.key.mode)
            events.append(HarmonicEvent(last, 0.0, beats_per_bar, tonic, cadential=cad_label))
            bar += 2
        else:
            tonic = self._tonic_chord(plan.key.root, plan.key.mode)
            events.append(HarmonicEvent(bar, 0.0, beats_per_bar, tonic, cadential=cad_label))
            bar += 1

        events = [e for e in events if e.bar < n]
        covered = {e.bar for e in events}
        for missing in range(n):
            if missing not in covered:
                events.append(HarmonicEvent(missing, 0.0, beats_per_bar, body[0]))
        events.sort(key=lambda e: (e.bar, e.beat))
        return events

    @staticmethod
    def _tonic_chord(root: PitchClass, mode: str) -> Chord:
        return Chord.major(root) if mode in ("major", "ionian") else Chord.minor(root)

    @staticmethod
    def _cadence_label(c: cad.CadenceType) -> str:
        return {
            cad.CadenceType.PERFECT_AUTHENTIC: "PAC",
            cad.CadenceType.IMPERFECT_AUTHENTIC: "IAC",
            cad.CadenceType.HALF: "HC",
            cad.CadenceType.PLAGAL: "PLAGAL",
            cad.CadenceType.DECEPTIVE: "DEC",
            cad.CadenceType.PHRYGIAN: "PHR",
        }[c]

    # --------------------------------------------- counterpoint repair
    def _repair_counterpoint(self, voicings: List[Voicing]) -> List[Voicing]:
        if len(voicings) < 2:
            return list(voicings)
        out = list(voicings)
        for i in range(1, len(out)):
            issues = cpt.check_voicing_pair(out[i - 1], out[i])
            if not issues:
                continue
            best = out[i]
            best_count = len(issues)
            for v_idx in range(1, len(out[i].pitches)):
                for shift in (-12, 12):
                    cand = self._shift_voice(out[i], v_idx, shift)
                    if cand is None:
                        continue
                    cand_issues = cpt.check_voicing_pair(out[i - 1], cand)
                    if len(cand_issues) < best_count:
                        best = cand
                        best_count = len(cand_issues)
                        if best_count == 0:
                            break
                if best_count == 0:
                    break
            out[i] = best
        return out

    @staticmethod
    def _shift_voice(v: Voicing, idx: int, semitones: int) -> Voicing | None:
        if idx < 0 or idx >= len(v.pitches):
            return None
        new_pitches = list(v.pitches)
        moved = new_pitches[idx] + semitones
        if idx > 0 and moved.midi_number() < new_pitches[idx - 1].midi_number():
            return None
        if idx + 1 < len(new_pitches) and moved.midi_number() > new_pitches[idx + 1].midi_number():
            return None
        if not (CELLO_MIN_MIDI <= moved.midi_number() <= VIOLIN_MAX_MIDI):
            return None
        new_pitches[idx] = moved
        return Voicing(tuple(new_pitches))

    def _apply_cadential_suspensions(
        self,
        voicings: List[Voicing],
        events: List[HarmonicEvent],
    ) -> List[Voicing]:
        if len(voicings) != len(events):
            return voicings
        out = list(voicings)
        for i in range(1, len(events)):
            if events[i].cadential not in ("PAC", "IAC", "HC"):
                continue
            prev, cur = out[i - 1], out[i]
            held = prev.pitches[-1]
            if held.pitch_class in cur.chord().pitch_classes:
                continue
            if held.midi_number() <= cur.pitches[-2].midi_number():
                continue
            new_pitches = list(cur.pitches)
            new_pitches[-1] = held
            out[i] = Voicing(tuple(new_pitches))
        return out

    # --------------------------------------------- tension & textures
    def _tension_at(self, position: float, length: float) -> float:
        if length <= 0:
            return 0.0
        x = max(0.0, min(1.0, position / length))
        peak = 1.0 / PHI  # ≈ 0.618
        if x <= peak:
            return x / peak
        return max(0.0, (1.0 - x) / (1.0 - peak))

    def _texture_plan(
        self,
        plan: ArtSectionPlan,
        beats_per_bar: float,
    ) -> List[TextureFrame]:
        n = plan.bars
        out: list[TextureFrame] = []

        def dyn(t: float) -> str:
            if plan.name == "A":
                table = ["pp", "p", "p", "mp", "mp"]
            elif plan.name == "B":
                table = ["p", "mp", "mf", "f", "ff"]
            else:
                table = ["pp", "p", "mp", "mp", "p"]
            idx = min(len(table) - 1, int(t * len(table)))
            return table[idx]

        for bar_idx in range(n):
            t = self._tension_at(bar_idx + 0.5, n)
            phase = bar_idx / max(1, n - 1)

            # Section-specific texture entries:
            if plan.name == "A":
                if phase < 0.2:
                    mode = "solo"
                    plays = (True, False, False, False, True)
                elif phase < 0.55:
                    mode = "duet"
                    plays = (True, False, False, True, True)
                else:
                    mode = "trio"
                    plays = (True, True, False, True, True)
            elif plan.name == "B":
                if phase < 0.2:
                    mode = "duet"
                    plays = (True, False, True, True, True)
                elif phase < 0.55:
                    mode = "trio"
                    plays = (True, True, True, True, True)
                else:
                    mode = "tutti"
                    plays = (True, True, True, True, True)
            else:  # A'
                if phase < 0.15:
                    mode = "trio"
                    plays = (True, False, True, True, True)
                elif phase < 0.7:
                    mode = "tutti"
                    plays = (True, True, True, True, True)
                else:
                    mode = "duet"
                    plays = (True, False, False, True, True)

            # Force tutti at climax
            if 0.55 <= phase <= 0.72:
                mode = "tutti"
                plays = (True, True, True, True, True)

            # Final cadence bar: tutti, sustained, full sound
            if bar_idx == n - 1:
                mode = "tutti"
                plays = (True, True, True, True, True)
                figuration = "sustained"
            else:
                # Rotate figuration within the section for variety
                rotation = ["sustained", plan.figuration, "alberti", "arpeggio"]
                figuration = rotation[bar_idx % len(rotation)]

            out.append(TextureFrame(
                bar=bar_idx,
                mode=mode,
                figuration=figuration,
                dynamic=dyn(t),
                tension=t,
                plays_solo=plays[0],
                plays_violin1=plays[1],
                plays_violin2=plays[2],
                plays_viola=plays[3],
                plays_cello=plays[4],
            ))
        return out

    # --------------------------------------------- scales
    def _scales_for(self, key: Key) -> Tuple[Scale, Scale]:
        if key.mode in ("minor", "natural_minor", "aeolian"):
            return Scale.melodic_minor(key.root), Scale.natural_minor(key.root)
        return Scale.from_mode(key.root, key.mode), Scale.from_mode(key.root, key.mode)

    # --------------------------------------------- melody composition
    def _compose_melody(
        self,
        plan: ArtSectionPlan,
        events: List[HarmonicEvent],
        voicings: List[Voicing],
        textures: List[TextureFrame],
        scale_asc: Scale,
        scale_desc: Scale,
        beats_per_bar: float,
    ) -> List[List[Note]]:
        n = plan.bars
        if n <= 0:
            return []

        bar_chord: List[Chord] = [None] * n  # type: ignore
        for ev in events:
            if bar_chord[ev.bar] is None:
                bar_chord[ev.bar] = ev.chord
        for i in range(n):
            if bar_chord[i] is None:
                bar_chord[i] = bar_chord[max(0, i - 1)] or plan.chords[0]

        climax_bar = max(1, min(n - 1, int(round((1.0 / PHI) * (n - 1)))))
        mid_bar = n // 2

        per_bar: List[List[Note]] = []
        prev_pitch: Pitch | None = None

        for bar_idx in range(n):
            tex = textures[bar_idx]
            chord = bar_chord[bar_idx]

            if not tex.plays_solo:
                per_bar.append([Note(pitch=None, duration=beats_per_bar)])
                continue

            # Phrase position picks motif transformation:
            #   antecedent → original / inversion
            #   consequent → retrograde / RI ("the answer")
            if bar_idx < mid_bar:
                m = self.seed_motif if bar_idx % 2 == 0 else self.seed_motif.invert()
            else:
                m = self.seed_motif.retrograde() if bar_idx % 2 == 0 else self.seed_motif.retrograde_inversion()

            # Octave climbs to climax then settles
            root_pc = chord.root() if hasattr(chord, "root") else next(iter(chord.pitch_classes))
            base_octave = 5 if bar_idx <= climax_bar else 4
            root_pitch = Pitch(root_pc, base_octave)
            scale = scale_asc if bar_idx <= climax_bar else scale_desc

            raw = m.realize_at(root_pitch)
            pitches = [self._snap_to_scale(p, scale) for p in raw]
            pitches = [self._clip_violin(p) for p in pitches]

            # Smooth across barlines
            if prev_pitch is not None and pitches:
                while pitches[0].midi_number() - prev_pitch.midi_number() > 12:
                    pitches = [p + (-12) for p in pitches]
                while prev_pitch.midi_number() - pitches[0].midi_number() > 12:
                    pitches = [p + 12 for p in pitches]
                pitches = [self._clip_violin(p) for p in pitches]

            # Add passing tones; neighbor decoration near climax
            chords_for_pt = [chord] * len(pitches)
            with_pt = nct.add_passing_tones(pitches, chords_for_pt, scale)
            if abs(bar_idx - climax_bar) <= 1:
                with_pt = nct.add_neighbor_tones(with_pt, scale, density=0.5)
            with_pt = [self._clip_violin(p) for p in with_pt]

            notes = self._lay_out_rhythm(with_pt, beats_per_bar, tex.figuration)

            for nn in reversed(notes):
                if nn.pitch is not None:
                    prev_pitch = nn.pitch
                    break

            per_bar.append(notes)
        return per_bar

    @staticmethod
    def _lay_out_rhythm(pitches: List[Pitch], beats: float, figuration: str) -> List[Note]:
        if not pitches:
            return [Note(pitch=None, duration=beats)]
        n = len(pitches)
        if n > 6:
            pitches = pitches[:6]
            n = 6

        if n == 1:
            durs = [beats]
        elif n == 2:
            durs = [beats * 0.5, beats * 0.5]
        elif n == 3:
            durs = [beats * 0.5, beats * 0.25, beats * 0.25]
        elif n == 4:
            durs = [beats / 4] * 4
        elif n == 5:
            # 1 + 1 + 0.5 + 0.5 + 1  (when beats=3 → 0.75 + 0.75 + 0.375 + 0.375 + 0.75)
            unit = beats / 4
            durs = [unit, unit, unit / 2, unit / 2, unit]
        else:
            durs = [beats / n] * n

        # normalise
        s = sum(durs)
        if abs(s - beats) > 1e-6:
            scale_f = beats / s
            durs = [d * scale_f for d in durs]

        notes: List[Note] = []
        for p, d in zip(pitches, durs):
            ornament = "staccato" if figuration == "pizz" else None
            notes.append(Note(pitch=p, duration=d, ornament=ornament))
        return notes

    @staticmethod
    def _snap_to_scale(p: Pitch, scale: Scale) -> Pitch:
        if scale.contains(p):
            return p
        for delta in (1, -1, 2, -2, 3, -3):
            cand = p + delta
            if scale.contains(cand):
                return cand
        return p

    @staticmethod
    def _clip_violin(p: Pitch) -> Pitch:
        m = p.midi_number()
        while m > VIOLIN_MAX_MIDI:
            p = p + (-12)
            m = p.midi_number()
        while m < 55:  # G3 = open G string
            p = p + 12
            m = p.midi_number()
        return p

    # --------------------------------------------- bar fill
    def _fill_bar(
        self,
        bar: Bar,
        bar_idx: int,
        bar_events: List[HarmonicEvent],
        voicings: List[Voicing],
        texture: TextureFrame,
        key: Key,
        scale: Scale,
        melody: List[Note],
        beats_per_bar: float,
    ) -> None:
        # SOLO VIOLIN
        solo = bar.add_voice("Solo Violin")
        if texture.plays_solo and melody:
            self._write_voice_notes(solo, melody, beats_per_bar)
            if bar_idx == 0:
                solo.dynamics.append(DynamicMark(0.0, texture.dynamic))
        else:
            solo.add_rest(beats_per_bar)

        if not bar_events:
            for instr in QUARTET_VOICE_TO_INSTRUMENT.values():
                v = bar.add_voice(instr)
                v.add_rest(beats_per_bar)
            return

        # Match each bar event to its voicing by chord identity.
        matched: list[tuple[HarmonicEvent, Voicing]] = []
        for ev in bar_events:
            for vc in voicings:
                if vc.chord().pitch_classes == ev.chord.pitch_classes:
                    matched.append((ev, vc))
                    break

        if not matched:
            for instr in QUARTET_VOICE_TO_INSTRUMENT.values():
                v = bar.add_voice(instr)
                v.add_rest(beats_per_bar)
            return

        plays_map = {
            "Cello":     texture.plays_cello,
            "Viola":     texture.plays_viola,
            "Violin II": texture.plays_violin2,
            "Violin I":  texture.plays_violin1,
        }

        for v_idx, instr in QUARTET_VOICE_TO_INSTRUMENT.items():
            voice = bar.add_voice(instr)
            for (ev, voicing) in matched:
                seg = ev.duration
                if v_idx >= len(voicing.pitches) or not plays_map[instr]:
                    voice.add_rest(seg)
                    continue
                self._write_segment(
                    voice=voice,
                    voicing=voicing,
                    voice_idx=v_idx,
                    instr=instr,
                    figuration=texture.figuration,
                    seg_beats=seg,
                )
            self._normalize_voice_duration(voice, beats_per_bar)
            if bar_idx == 0:
                voice.dynamics.append(DynamicMark(0.0, texture.dynamic))

    @staticmethod
    def _write_voice_notes(voice: Voice, notes: List[Note], beats_per_bar: float) -> None:
        total = 0.0
        for n in notes:
            d = min(n.duration, beats_per_bar - total)
            if d <= 0:
                break
            voice.add_note(n.pitch, d, tie=n.tie, ornament=n.ornament)
            total += d
        if total < beats_per_bar - 1e-6:
            voice.add_rest(beats_per_bar - total)

    @staticmethod
    def _normalize_voice_duration(voice: Voice, beats_per_bar: float) -> None:
        total = sum(n.duration for n in voice.notes)
        if abs(total - beats_per_bar) < 1e-6:
            return
        if total < beats_per_bar:
            voice.add_rest(beats_per_bar - total)
            return
        excess = total - beats_per_bar
        while excess > 1e-6 and voice.notes:
            last = voice.notes[-1]
            if last.duration > excess + 1e-6:
                voice.notes[-1] = Note(
                    pitch=last.pitch,
                    duration=last.duration - excess,
                    tie=last.tie,
                    ornament=last.ornament,
                )
                excess = 0.0
            else:
                excess -= last.duration
                voice.notes.pop()

    def _write_segment(
        self,
        voice: Voice,
        voicing: Voicing,
        voice_idx: int,
        instr: str,
        figuration: str,
        seg_beats: float,
    ) -> None:
        pitch = voicing.pitches[voice_idx]
        # Cello range guard.
        if instr == "Cello":
            while pitch.midi_number() < CELLO_MIN_MIDI:
                pitch = pitch + 12
            while pitch.midi_number() > 60:
                pitch = pitch + (-12)
            if pitch.midi_number() < CELLO_MIN_MIDI:
                pitch = pitch + 12

        # Cello almost always sustained (the foundation of an art piece).
        if instr == "Cello":
            voice.add_note(pitch, seg_beats)
            return

        if figuration == "sustained":
            voice.add_note(pitch, seg_beats)
            return

        if figuration == "alberti":
            try:
                pat = self.figuration.alberti(voicing, beats=seg_beats)
            except ValueError:
                voice.add_note(pitch, seg_beats)
                return
            sorted_p = sorted(voicing.pitches, key=lambda p: p.midi_number())
            mine = sorted_p[min(voice_idx, len(sorted_p) - 1)]
            for n in pat:
                if n.pitch == mine:
                    voice.add_note(n.pitch, n.duration)
                else:
                    voice.add_rest(n.duration)
            return

        if figuration == "arpeggio":
            try:
                arp = self.figuration.arpeggiation(voicing, direction="up", subdivisions=4, beats=seg_beats)
            except ValueError:
                voice.add_note(pitch, seg_beats)
                return
            for n in arp:
                voice.add_note(n.pitch, n.duration)
            return

        if figuration == "pizz":
            attack = min(seg_beats, 0.5)
            voice.add_note(pitch, attack, ornament="staccato")
            if seg_beats - attack > 1e-6:
                voice.add_rest(seg_beats - attack)
            return

        # Fallback
        voice.add_note(pitch, seg_beats)
