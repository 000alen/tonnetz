"""ArtComposer — short, intimate piece generator (ABA' form).

A 30-60 bar string-quartet miniature in the spirit of Albéniz's
"Dedicatoria" or a Schumann Albumblatt. The composer targets the
inverted-U pleasure curve described in the 2026-04-30 research brief:
moderate surprise inside a recognisable framework.

Key design choices
------------------

1. **Information-content selection** — melody candidates are scored with
   ``core.information.select_best`` so each note sits in a 1.0–4.0-bit
   surprise band against its context (last few notes + chord + scale).

2. **Asymmetric phrases** — A=4+8, B=6+10, A'=8+4 (body+coda). No
   square 4+4 phrases.

3. **Harmonic rhythm acceleration** — every phrase's penultimate bar
   carries 2 chords (predominant + dominant prep) and the cadence bar
   places V on beats 1-2 and I on beat 3 (PAC), or I on 1-2 + V on 3
   (HC). The forward momentum of music going somewhere.

4. **Bass as countermelody** — generated AFTER the melody so it can
   move contrary to it; uses chord 5ths on beat 2/3, steps under
   sustained sopranos, and approaches cadences from a step below.

5. **Peak management** — each section has exactly one climax pitch
   placed at the golden-ratio bar, approached stepwise, followed by
   descent, marked sfz/ff.

6. **Texture breathing** — ``_active_voices(plan, bar)`` picks which
   inner voices play vs rest each bar, so the texture grows and thins
   as a function of section position.

7. **A' ≠ A** — solo line one octave higher, broken figuration, dynamic
   profile inverted (mf→pp instead of pp→mp), 4-bar coda dissolving to
   a single held note.

8. **Non-chord tones** — passing tones inserted between melodic 3rds,
   4-3 suspensions at every cadence, an appoggiatura at the peak,
   upper neighbours on lyrical beat-2s.
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Sequence, Tuple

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
from ..core import information as info
from ..core import conversation as conv
from ..core import melody_craft as mc
from ..core import expression as expr
from ..core.chord_extensions import ExtendedChord


# ---------------------------------------------------------------- ranges
CELLO_MIN_MIDI = 36   # C2
CELLO_MAX_MIDI = 60   # C4
VIOLA_MIN_MIDI = 48   # C3
VIOLA_MAX_MIDI = 76   # E5
V2_MIN_MIDI = 55      # G3
V2_MAX_MIDI = 84      # C6
V1_MIN_MIDI = 60      # C4
V1_MAX_MIDI = 91      # G6
VIOLIN_MAX_MIDI = 96  # C7
VIOLIN_MIN_MIDI = 55  # G3 (open G)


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
INNER_VOICE_RANGES = {
    "Viola":     (VIOLA_MIN_MIDI, VIOLA_MAX_MIDI),
    "Violin II": (V2_MIN_MIDI,    V2_MAX_MIDI),
    "Violin I":  (V1_MIN_MIDI,    V1_MAX_MIDI),
}


# ---------------------------------------------------------------- rhythm
RHYTHM_TEMPLATES: Dict[str, Dict] = {
    "flowing":      {"durs": (1.0, 0.5, 0.5, 1.0), "rests": ()},
    "lyrical":      {"durs": (1.5, 0.5, 1.0),       "rests": ()},
    "ascent":       {"durs": (1.0, 1.0, 1.0),       "rests": ()},
    "held":         {"durs": (2.0, 1.0),            "rests": ()},
    "drop":         {"durs": (3.0,),                "rests": ()},
    "breath":       {"durs": (1.0, 1.0, 1.0),       "rests": (2,)},
    "after_breath": {"durs": (1.0, 2.0),            "rests": (0,)},
    "syncopated":   {"durs": (0.5, 1.5, 1.0),       "rests": ()},
    "appoggiatura": {"durs": (0.5, 2.5),            "rests": ()},
    "long_short":   {"durs": (2.0, 1.0),            "rests": ()},
    "short_long":   {"durs": (1.0, 2.0),            "rests": ()},
    "fade":         {"durs": (1.0, 2.0),            "rests": (1,)},
    "neighbor":     {"durs": (1.0, 0.5, 0.5, 1.0), "rests": ()},
    "passing":      {"durs": (0.5, 0.5, 1.0, 1.0),  "rests": ()},
}


@dataclass
class Phrase:
    """One musical phrase inside a section."""
    start: int       # first bar (0-indexed within section)
    end: int         # last bar (inclusive)
    role: str        # "antecedent" | "consequent" | "body" | "coda"

    @property
    def length(self) -> int:
        return self.end - self.start + 1


@dataclass
class ArtSectionPlan:
    """Plan for one ABA' section."""
    name: str
    bars: int
    key: Key
    chords: Tuple[Chord, ...]
    character: str
    figuration: str
    cadence: cad.CadenceType
    phrases: List[Phrase] = field(default_factory=list)


@dataclass
class HarmonicEvent:
    bar: int
    beat: float
    duration: float
    chord: Chord
    cadential: str = ""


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

    # ---------------------------------------------------------------- public
    def compose(self, title: str = "Art Piece") -> Score:
        score = Score(
            title=title,
            key=Key(self.key_pc, self.mode),
            tempo=self.tempo,
            time_signature=self.time_signature,
        )
        score.instruments = list(self.instruments)

        for plan in self._plan_sections():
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

    # =========================================================== planning
    def _plan_sections(self) -> List[ArtSectionPlan]:
        a_bars, b_bars, ap_bars = self.section_bars
        home = mod.Key(self.key_pc, self.mode)

        arc = self.emotional_arc.lower()
        if any(w in arc for w in ("doubt", "longing", "wistful", "melanchol")):
            b_key = mod.Key(self.key_pc.transpose(9 if self.mode == "major" else 3),
                            "minor" if self.mode == "major" else "major")
        elif "darker" in arc:
            b_key = mod.Key(self.key_pc, "minor" if self.mode == "major" else "major")
        else:
            b_key = mod.Key(self.key_pc.transpose(7), self.mode)

        plans = [
            ArtSectionPlan(
                name="A",
                bars=a_bars,
                key=Key(home.tonic, home.mode),
                chords=self._build_progression(home),
                character="lyrical, intimate",
                figuration="sustained",
                cadence=cad.CadenceType.HALF,
            ),
            ArtSectionPlan(
                name="B",
                bars=b_bars,
                key=Key(b_key.tonic, b_key.mode),
                chords=self._build_progression(b_key),
                character="searching, climactic",
                figuration="walking",
                cadence=(cad.CadenceType.PHRYGIAN
                         if b_key.mode in ("minor", "natural_minor")
                         else cad.CadenceType.HALF),
            ),
            ArtSectionPlan(
                name="A_prime",
                bars=ap_bars,
                key=Key(home.tonic, home.mode),
                chords=self._build_progression(home),
                character="reconciled, fuller",
                figuration="broken",
                cadence=cad.CadenceType.PERFECT_AUTHENTIC,
            ),
        ]
        for p in plans:
            p.phrases = self._phrases_for(p)
        return plans

    def _phrases_for(self, plan: ArtSectionPlan) -> List[Phrase]:
        """Asymmetric phrase split per section.

        A  = antecedent + consequent, biased so the consequent is longer
             (creates longing). 12 → 4+8.
        B  = same idea, scaled. 16 → 6+10.
        A' = body + 4-bar coda. 12 → 8+4.
        """
        n = plan.bars
        if plan.name == "A_prime":
            coda = max(3, min(4, n // 3))
            body = n - coda
            return [
                Phrase(start=0, end=body - 1, role="body"),
                Phrase(start=body, end=n - 1, role="coda"),
            ]

        # antecedent ≈ 1/3, consequent ≈ 2/3 (smaller question, longer answer).
        if n <= 4:
            return [Phrase(start=0, end=n - 1, role="body")]
        ante = max(3, n // 3)
        if (n - ante) < ante + 1:
            ante = max(3, n - ante - 1)
        return [
            Phrase(start=0, end=ante - 1, role="antecedent"),
            Phrase(start=ante, end=n - 1, role="consequent"),
        ]

    def _build_progression(self, k: mod.Key) -> Tuple[Chord, ...]:
        """4-chord plan: I - vi - IV - V (or i - VI - iv - V in minor)."""
        scale = k.scale()
        triads = scale.diatonic_chords(3)
        idxs = [0, 5, 3, 4]
        return tuple(triads[i] for i in idxs)

    # =========================================================== rendering
    def _render_section(self, section: Section, plan: ArtSectionPlan) -> None:
        beats_per_bar = float(self.time_signature[0])

        events = self._harmonic_rhythm_plan(plan, beats_per_bar)
        events = self._enrich_progression(events, plan)
        chord_stream = [ev.chord for ev in events]
        try:
            voicings = self.optimizer.realize_progression(chord_stream)
        except ValueError:
            return
        voicings = self._repair_counterpoint(voicings)
        voicings = self._apply_cadential_suspensions(voicings, events)

        scale_asc, scale_desc = self._scales_for(plan.key)

        # 1) Build a memorable theme via melody_craft for the OPENING phrase
        #    of the A section (so the listener gets a clean first impression),
        #    then fall back to the motif-based generator for the rest.
        melody_per_bar = self._compose_melody(
            plan, events, scale_asc, scale_desc, beats_per_bar,
        )
        if plan.name == "A":
            melody_per_bar = self._inject_craft_theme(
                plan, melody_per_bar, beats_per_bar,
            )
        melody_per_bar = self._enforce_peak(plan, melody_per_bar, beats_per_bar)

        bass_per_bar = self._compose_bass_line(
            plan, events, beats_per_bar, melody_per_bar,
        )
        inner_per_bar = self._compose_inner_voices(
            plan, events, voicings, beats_per_bar,
        )

        # 2) Contrapuntal conversation: in the B section, Violin I echoes a
        #    fragment of the solo (delayed by 2 bars, transposed down an
        #    octave + inverted) — the second voice answering the first.
        if plan.name == "B" and len(melody_per_bar) >= 6:
            inner_per_bar = self._add_voice_conversation(
                inner_per_bar, melody_per_bar, plan,
            )

        # 3) Slur marks: every 4-bar phrase in the solo gets a phrasing slur.
        self._add_phrase_slurs(melody_per_bar, plan)

        # 4) Orchestration markup (con sordino, pizz, arco, morendo, ...).
        self._add_orchestration_markup(
            plan, melody_per_bar, bass_per_bar, inner_per_bar,
        )

        dyn_plan = self._dynamic_plan(plan)

        for bar_idx, bar in enumerate(section.bars):
            self._write_bar(
                bar=bar,
                bar_idx=bar_idx,
                plan=plan,
                melody=melody_per_bar[bar_idx],
                bass=bass_per_bar[bar_idx],
                inner=inner_per_bar[bar_idx],
                dyn=dyn_plan[bar_idx],
                beats_per_bar=beats_per_bar,
            )

        # 5) Rubato / tempo curves on the bar objects: ritardando before
        #    cadences, fermata + a tempo at section starts, accelerando
        #    into the climax, breath marks between phrases.
        self._add_rubato_marks(section, plan)

    # ----------------------------------------------------- harmonic rhythm
    def _harmonic_rhythm_plan(
        self,
        plan: ArtSectionPlan,
        beats_per_bar: float,
    ) -> List[HarmonicEvent]:
        n = plan.bars
        if n <= 0 or not plan.chords:
            return []

        cad_mode = "major" if plan.key.mode in ("major", "ionian") else "minor"
        body = list(plan.chords)
        events: list[HarmonicEvent] = []
        global_ci = 0

        def nxt_body() -> Chord:
            nonlocal global_ci
            c = body[global_ci % len(body)]
            global_ci += 1
            return c

        for ph_i, phrase in enumerate(plan.phrases):
            is_final_phrase = ph_i == len(plan.phrases) - 1
            phrase_cad_type = (plan.cadence if is_final_phrase
                               else cad.CadenceType.HALF)
            phrase_cad_label = self._cadence_label(phrase_cad_type)

            # Coda: no acceleration, sustained tonic across all bars.
            if phrase.role == "coda":
                tonic = self._tonic_chord(plan.key.root, plan.key.mode)
                for b in range(phrase.start, phrase.end + 1):
                    events.append(HarmonicEvent(b, 0.0, beats_per_bar, tonic,
                                                cadential="CODA"))
                continue

            length = phrase.length
            cadence_bar = phrase.end
            approach_bar = phrase.end - 1 if length >= 3 else None

            # Body of phrase (1 chord/bar) up to the approach bar.
            body_end = approach_bar if approach_bar is not None else cadence_bar
            for b in range(phrase.start, body_end):
                events.append(HarmonicEvent(b, 0.0, beats_per_bar, nxt_body()))

            # Acceleration bar: 2 chords (PD + D-prep).
            cad_chords = cad.generate(phrase_cad_type, plan.key.root, cad_mode)
            if approach_bar is not None:
                pd_chord, d_chord = self._predominant_dominant(plan, phrase_cad_type)
                # PD takes 2 beats, D takes 1 beat.
                pd_dur = max(1.0, beats_per_bar - 1.0)
                d_dur = beats_per_bar - pd_dur
                events.append(HarmonicEvent(approach_bar, 0.0, pd_dur, pd_chord))
                events.append(HarmonicEvent(approach_bar, pd_dur, d_dur, d_chord))

            # Cadence bar: depends on cadence type.
            tonic = self._tonic_chord(plan.key.root, plan.key.mode)
            if phrase_cad_type in (cad.CadenceType.PERFECT_AUTHENTIC,
                                   cad.CadenceType.IMPERFECT_AUTHENTIC):
                # V on beat 1-2, I on beat 3.
                v_dur = max(1.0, beats_per_bar - 1.0)
                events.append(HarmonicEvent(cadence_bar, 0.0, v_dur, cad_chords[0],
                                            cadential=phrase_cad_label))
                events.append(HarmonicEvent(cadence_bar, v_dur,
                                            beats_per_bar - v_dur, cad_chords[1],
                                            cadential=phrase_cad_label))
            elif phrase_cad_type == cad.CadenceType.HALF:
                # I on beat 1-2, V on beat 3 — pause on the dominant.
                first_dur = max(1.0, beats_per_bar - 1.0)
                v_chord = cad_chords[1] if len(cad_chords) >= 2 else cad_chords[0]
                events.append(HarmonicEvent(cadence_bar, 0.0, first_dur, tonic))
                events.append(HarmonicEvent(cadence_bar, first_dur,
                                            beats_per_bar - first_dur, v_chord,
                                            cadential=phrase_cad_label))
            elif phrase_cad_type == cad.CadenceType.PHRYGIAN:
                # iv6 on 1-2, V on 3.
                first_dur = max(1.0, beats_per_bar - 1.0)
                events.append(HarmonicEvent(cadence_bar, 0.0, first_dur, cad_chords[0]))
                events.append(HarmonicEvent(cadence_bar, first_dur,
                                            beats_per_bar - first_dur, cad_chords[1],
                                            cadential=phrase_cad_label))
            else:
                # Plagal / Deceptive — chord1 on 1-2, chord2 on 3.
                first_dur = max(1.0, beats_per_bar - 1.0)
                events.append(HarmonicEvent(cadence_bar, 0.0, first_dur, cad_chords[0]))
                events.append(HarmonicEvent(cadence_bar, first_dur,
                                            beats_per_bar - first_dur, cad_chords[1],
                                            cadential=phrase_cad_label))

        # Fill any uncovered bar (defensive).
        covered = {ev.bar for ev in events}
        for missing in range(n):
            if missing not in covered:
                events.append(HarmonicEvent(missing, 0.0, beats_per_bar, body[0]))
        events.sort(key=lambda e: (e.bar, e.beat))
        return events

    def _predominant_dominant(
        self,
        plan: ArtSectionPlan,
        cad_type: cad.CadenceType,
    ) -> Tuple[Chord, Chord]:
        """Return (predominant, dominant-prep) chords for the approach bar."""
        root = plan.key.root
        mode = plan.key.mode
        # PD: ii in major, iv in minor.
        if mode in ("major", "ionian"):
            pd = Chord.minor(root.transpose(2))
        else:
            pd = Chord.minor(root.transpose(5))
        # D-prep: V (it bleeds across the barline into the cadence-bar V).
        d_prep = Chord.major(root.transpose(7))
        return pd, d_prep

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

    # ------------------------------------------------- counterpoint repair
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
        """4-3 / 7-6 suspensions in the soprano voice at every cadence."""
        if len(voicings) != len(events):
            return voicings
        out = list(voicings)
        for i in range(1, len(events)):
            if not events[i].cadential or events[i].cadential == "CODA":
                continue
            prev, cur = out[i - 1], out[i]
            held = prev.pitches[-1]
            # Don't bother if held pitch is already a chord tone of the new chord.
            if held.pitch_class in cur.chord().pitch_classes:
                continue
            # Only allow if held is above the next-voice-down (no crossing).
            if held.midi_number() <= cur.pitches[-2].midi_number():
                continue
            new_pitches = list(cur.pitches)
            new_pitches[-1] = held
            out[i] = Voicing(tuple(new_pitches))
        return out

    # =========================================================== scales
    def _scales_for(self, key: Key) -> Tuple[Scale, Scale]:
        if key.mode in ("minor", "natural_minor", "aeolian"):
            return Scale.melodic_minor(key.root), Scale.natural_minor(key.root)
        return Scale.from_mode(key.root, key.mode), Scale.from_mode(key.root, key.mode)

    # =========================================================== bass line
    def _compose_bass_line(
        self,
        plan: ArtSectionPlan,
        events: List[HarmonicEvent],
        beats_per_bar: float,
        melody_per_bar: List[List[Note]],
    ) -> List[List[Note]]:
        """Per-bar bass — moves contrary to the melody contour above."""
        by_bar: Dict[int, List[HarmonicEvent]] = {}
        for ev in events:
            by_bar.setdefault(ev.bar, []).append(ev)
        for bar_evs in by_bar.values():
            bar_evs.sort(key=lambda e: e.beat)

        n = plan.bars
        out: List[List[Note]] = []
        prev_pitch: Pitch | None = None
        sc_mode = plan.key.mode if plan.key.mode != "minor" else "natural_minor"
        sc = Scale.from_mode(plan.key.root, sc_mode)

        # Melody contour at each bar: +1 ascending, -1 descending, 0 holding.
        contour = self._melody_contour(melody_per_bar)

        for bar_idx in range(n):
            bar_evs = by_bar.get(bar_idx, [])
            if not bar_evs:
                out.append([Note(None, beats_per_bar)])
                continue

            is_final = bar_idx == n - 1
            in_coda = self._in_coda(plan, bar_idx)
            mel_dir = contour[bar_idx]

            # Multi-event bar (acceleration / cadence): one bass note per event.
            if len(bar_evs) >= 2:
                notes_for_bar: List[Note] = []
                for ev in bar_evs:
                    pitch = self._pick_bass_pitch(
                        ev.chord.root(), prev_pitch,
                        prefer_direction=-mel_dir,
                    )
                    notes_for_bar.append(Note(pitch, ev.duration))
                    prev_pitch = pitch
                out.append(notes_for_bar)
                continue

            ev = bar_evs[0]
            root_pc = ev.chord.root()

            # Final bar — drop low for finality.
            if is_final:
                pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                while pitch.midi_number() > 50 and pitch.midi_number() - 12 >= CELLO_MIN_MIDI:
                    pitch = pitch + (-12)
                out.append([Note(pitch, beats_per_bar)])
                prev_pitch = pitch
                continue

            # Coda — sustained low tonic, no figuration.
            if in_coda:
                pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                while pitch.midi_number() > 50 and pitch.midi_number() - 12 >= CELLO_MIN_MIDI:
                    pitch = pitch + (-12)
                out.append([Note(pitch, beats_per_bar)])
                prev_pitch = pitch
                continue

            root_pitch = self._pick_bass_pitch(
                root_pc, prev_pitch, prefer_direction=-mel_dir,
            )

            # If approaching a cadence within 2 bars, step in from a step below
            # toward the next chord root.
            next_evs = by_bar.get(bar_idx + 1, [])
            next_root_pc = next_evs[0].chord.root() if next_evs else root_pc
            next_root_pitch = self._pick_bass_pitch(next_root_pc, root_pitch)

            # Walking-bass figuration in B section middle bars.
            if plan.figuration == "walking" and 2 <= bar_idx < n - 2:
                fifth_pitch = self._adjust_octave(
                    Pitch(root_pc.transpose(7), root_pitch.octave), root_pitch,
                )
                fifth_pitch = self._clip_cello(fifth_pitch)
                step_pitch = self._step_toward(fifth_pitch, next_root_pitch, sc)
                step_pitch = self._clip_cello(step_pitch)
                out.append([
                    Note(root_pitch, 1.0),
                    Note(fifth_pitch, 1.0),
                    Note(step_pitch, 1.0),
                ])
                prev_pitch = step_pitch
                continue

            # Default countermelody figure: root (half) + chord 5th (quarter).
            # When the melody holds (mel_dir == 0), step from root toward next.
            if mel_dir == 0:
                approach = self._step_toward(root_pitch, next_root_pitch, sc)
                approach = self._clip_cello(approach)
                out.append([Note(root_pitch, 2.0), Note(approach, 1.0)])
                prev_pitch = approach
                continue

            # Mixed half + quarter figure (root, then 5th of chord).
            fifth_pitch = self._adjust_octave(
                Pitch(root_pc.transpose(7), root_pitch.octave), root_pitch,
            )
            fifth_pitch = self._clip_cello(fifth_pitch)
            out.append([Note(root_pitch, 2.0), Note(fifth_pitch, 1.0)])
            prev_pitch = fifth_pitch

        # Counterpoint pass: repair any parallel 5ths/8ves with the soprano.
        out = self._repair_bass_against_melody(out, melody_per_bar)
        return out

    def _melody_contour(self, melody_per_bar: List[List[Note]]) -> List[int]:
        """Per-bar contour: +1 ascending, -1 descending, 0 holding/silent."""
        contour = [0] * len(melody_per_bar)
        last_pitch_seen: Pitch | None = None
        for i, bar in enumerate(melody_per_bar):
            pitches = [n.pitch for n in bar if n.pitch is not None]
            if not pitches:
                contour[i] = 0
                continue
            first, last = pitches[0], pitches[-1]
            if last_pitch_seen is not None:
                first_cmp = first.midi_number() - last_pitch_seen.midi_number()
            else:
                first_cmp = 0
            local = last.midi_number() - first.midi_number()
            net = local + first_cmp
            contour[i] = (net > 0) - (net < 0)
            last_pitch_seen = last
        return contour

    def _in_coda(self, plan: ArtSectionPlan, bar_idx: int) -> bool:
        for ph in plan.phrases:
            if ph.role == "coda" and ph.start <= bar_idx <= ph.end:
                return True
        return False

    def _pick_bass_pitch(
        self,
        root_pc: PitchClass,
        prev: Pitch | None,
        prefer_direction: int = 0,
    ) -> Pitch:
        """Choose a cello-register pitch for ``root_pc``.

        ``prefer_direction`` is +1 (ascending) / -1 (descending) / 0 (none) and
        nudges the choice toward an octave that moves with that direction
        relative to ``prev``.
        """
        candidates = []
        for octv in (1, 2, 3):
            p = Pitch(root_pc, octv)
            if CELLO_MIN_MIDI <= p.midi_number() <= CELLO_MAX_MIDI:
                candidates.append(p)
        if not candidates:
            p = Pitch(root_pc, 2)
            while p.midi_number() < CELLO_MIN_MIDI:
                p = p + 12
            while p.midi_number() > CELLO_MAX_MIDI:
                p = p + (-12)
            candidates = [p]
        if prev is None:
            target = 41
            return min(candidates, key=lambda p: abs(p.midi_number() - target))

        def cost(c: Pitch) -> int:
            diff = c.midi_number() - prev.midi_number()
            base = abs(diff)
            if prefer_direction != 0 and diff != 0:
                same_dir = (diff > 0) == (prefer_direction > 0)
                return base + (0 if same_dir else 6)
            return base

        return min(candidates, key=cost)

    def _repair_bass_against_melody(
        self,
        bass_per_bar: List[List[Note]],
        melody_per_bar: List[List[Note]],
    ) -> List[List[Note]]:
        """Octave-shift a bass note to avoid parallel 5ths/8ves with melody."""
        out = list(bass_per_bar)
        prev_bass: Pitch | None = None
        prev_mel: Pitch | None = None
        for i in range(len(out)):
            bass_pitches = [n.pitch for n in out[i] if n.pitch is not None]
            mel_pitches = [n.pitch for n in melody_per_bar[i] if n.pitch is not None]
            if not bass_pitches or not mel_pitches:
                continue
            cur_bass = bass_pitches[0]
            cur_mel = mel_pitches[0]
            if prev_bass is not None and prev_mel is not None:
                # Parallel 5th/octave check.
                prev_int = (prev_mel.midi_number() - prev_bass.midi_number()) % 12
                cur_int = (cur_mel.midi_number() - cur_bass.midi_number()) % 12
                if (prev_int == cur_int and cur_int in (0, 7)
                        and (cur_bass.midi_number() != prev_bass.midi_number())
                        and (cur_mel.midi_number() != prev_mel.midi_number())
                        and ((cur_bass.midi_number() - prev_bass.midi_number())
                             * (cur_mel.midi_number() - prev_mel.midi_number()) > 0)):
                    # Shift first bass note up an octave (or down) to break parallel.
                    new_pitch = cur_bass + 12
                    if not (CELLO_MIN_MIDI <= new_pitch.midi_number() <= CELLO_MAX_MIDI):
                        new_pitch = cur_bass + (-12)
                        if not (CELLO_MIN_MIDI <= new_pitch.midi_number() <= CELLO_MAX_MIDI):
                            new_pitch = cur_bass
                    out[i] = [Note(new_pitch, out[i][0].duration)] + out[i][1:]
                    cur_bass = new_pitch
            prev_bass = bass_pitches[-1]
            prev_mel = mel_pitches[-1]
        return out

    @staticmethod
    def _adjust_octave(pitch: Pitch, anchor: Pitch) -> Pitch:
        while pitch.midi_number() - anchor.midi_number() > 7:
            pitch = pitch + (-12)
        while anchor.midi_number() - pitch.midi_number() > 7:
            pitch = pitch + 12
        return pitch

    def _step_toward(self, frm: Pitch, to: Pitch, scale: Scale) -> Pitch:
        if frm.midi_number() == to.midi_number():
            return frm
        direction = 1 if to.midi_number() > frm.midi_number() else -1
        offsets = list(scale.intervals)
        cur_off = (frm.pitch_class.value - scale.tonic.value) % 12
        if cur_off in offsets:
            idx = offsets.index(cur_off)
        else:
            idx = min(range(len(offsets)),
                      key=lambda k: abs(offsets[k] - cur_off))
        new_idx = (idx + direction) % len(offsets)
        new_pc = scale.tonic.transpose(offsets[new_idx])
        new_pitch = Pitch(new_pc, frm.octave)
        while new_pitch.midi_number() - frm.midi_number() > 6:
            new_pitch = new_pitch + (-12)
        while frm.midi_number() - new_pitch.midi_number() > 6:
            new_pitch = new_pitch + 12
        return new_pitch

    @staticmethod
    def _clip_cello(p: Pitch) -> Pitch:
        m = p.midi_number()
        while m < CELLO_MIN_MIDI:
            p = p + 12
            m = p.midi_number()
        while m > CELLO_MAX_MIDI:
            p = p + (-12)
            m = p.midi_number()
        return p

    # ====================================================== inner voices
    def _compose_inner_voices(
        self,
        plan: ArtSectionPlan,
        events: List[HarmonicEvent],
        voicings: List[Voicing],
        beats_per_bar: float,
    ) -> List[Dict[str, List[Note]]]:
        """Return [{instr_name -> [Note,...]}] per bar with texture breathing."""
        by_bar: Dict[int, List[Tuple[HarmonicEvent, Voicing]]] = {}
        for ev, vc in zip(events, voicings):
            by_bar.setdefault(ev.bar, []).append((ev, vc))
        for pairs in by_bar.values():
            pairs.sort(key=lambda x: x[0].beat)

        n = plan.bars
        out: List[Dict[str, List[Note]]] = []
        running: Dict[str, Pitch] = {}

        for bar_idx in range(n):
            bar_pairs = by_bar.get(bar_idx, [])
            bar_dict: Dict[str, List[Note]] = {}
            active = self._active_voices(plan, bar_idx)

            if not bar_pairs:
                for instr in ("Viola", "Violin II", "Violin I"):
                    bar_dict[instr] = [Note(None, beats_per_bar)]
                out.append(bar_dict)
                continue

            figuration = self._inner_figuration_for_bar(plan, bar_idx, n)
            # Multi-event bars (acceleration / cadence) get sustained inner
            # voices — broken-chord figures over fractional events produce
            # ugly subdivisions like 8~32./16/64.
            if len(bar_pairs) > 1 and figuration in ("broken", "fade"):
                figuration = "sustained"

            for vidx, instr in QUARTET_VOICE_TO_INSTRUMENT.items():
                if vidx == 0:
                    continue
                if instr not in active:
                    bar_dict[instr] = [Note(None, beats_per_bar)]
                    continue
                bar_notes: List[Note] = []
                for ev, vc in bar_pairs:
                    if vidx >= len(vc.pitches):
                        bar_notes.append(Note(None, ev.duration))
                        continue
                    pitch = vc.pitches[vidx]
                    prev = running.get(instr)
                    if prev is not None:
                        pitch = self._nearest_pc(pitch.pitch_class, prev)
                    pitch = self._clip_inner(instr, pitch)
                    seg = self._inner_figure(figuration, vidx, pitch, ev.duration)
                    bar_notes.extend(seg)
                    running[instr] = pitch
                bar_dict[instr] = bar_notes
            out.append(bar_dict)

        return out

    def _active_voices(
        self, plan: ArtSectionPlan, bar_idx: int,
    ) -> set[str]:
        """Which inner voices play this bar."""
        n = plan.bars
        all_voices = {"Viola", "Violin II", "Violin I"}

        if plan.name == "A":
            # Sparse opening, full middle, voices drop at the close.
            if bar_idx == 0:
                return set()                       # cello + solo only
            if bar_idx == 1:
                return {"Viola"}
            if bar_idx == 2:
                return {"Viola", "Violin II"}
            if bar_idx >= n - 1:
                return {"Viola"}
            if bar_idx >= n - 3:
                return {"Viola", "Violin II"}
            return all_voices

        if plan.name == "B":
            # Climax-driven: thin around the edges, fullest at the climax.
            climax = max(2, min(n - 2, int(round((1.0 / PHI) * (n - 1)))))
            if bar_idx <= 1:
                return {"Viola"}
            if bar_idx == 2:
                return {"Viola", "Violin II"}
            if abs(bar_idx - climax) <= 2:
                return all_voices
            if bar_idx >= n - 2:
                return {"Viola", "Violin II"}
            return all_voices

        # A_prime: full open (contrast with A), coda thins out.
        if self._in_coda(plan, bar_idx):
            # Coda: gradual exit — V1 first, then V2, then viola.
            coda_phrase = next(p for p in plan.phrases if p.role == "coda")
            offset = bar_idx - coda_phrase.start
            if offset == 0:
                return {"Viola", "Violin II"}
            if offset == 1:
                return {"Viola"}
            return set()
        return all_voices

    def _inner_figuration_for_bar(
        self,
        plan: ArtSectionPlan,
        bar_idx: int,
        n: int,
    ) -> str:
        if self._in_coda(plan, bar_idx):
            return "fade"
        if bar_idx == n - 1 or bar_idx == n - 2:
            return "sustained"

        if plan.name == "A":
            return "pulsing" if 4 <= bar_idx < 8 and bar_idx % 2 == 0 else "sustained"

        if plan.name == "B":
            climax_bar = max(1, int(round((1.0 / PHI) * (n - 1))))
            if abs(bar_idx - climax_bar) <= 1:
                return "pulsing"
            return "sustained"

        # A_prime body: broken-chord cascade.
        if bar_idx % 4 in (0, 2):
            return "broken"
        return "sustained"

    def _inner_figure(
        self,
        figuration: str,
        vidx: int,
        pitch: Pitch,
        beats: float,
    ) -> List[Note]:
        if figuration == "sustained":
            return [Note(pitch, beats)]

        if figuration == "pulsing":
            count = max(1, int(round(beats / 1.0)))
            d = beats / count
            return [Note(pitch, d) for _ in range(count)]

        if figuration == "broken":
            if vidx == 3:
                return [Note(pitch, beats / 3.0), Note(None, 2.0 * beats / 3.0)]
            if vidx == 2:
                return [Note(None, beats / 3.0), Note(pitch, 2.0 * beats / 3.0)]
            return [Note(pitch, beats)]

        if figuration == "fade":
            if vidx == 3:
                return [Note(None, beats)]
            if vidx == 2:
                return [Note(pitch, beats / 3.0), Note(None, 2.0 * beats / 3.0)]
            return [Note(pitch, 2.0 * beats / 3.0), Note(None, beats / 3.0)]

        return [Note(pitch, beats)]

    @staticmethod
    def _nearest_pc(pc: PitchClass, anchor: Pitch) -> Pitch:
        target_midi = anchor.midi_number()
        cand = Pitch(pc, anchor.octave)
        best = cand
        best_diff = abs(cand.midi_number() - target_midi)
        for shift in (-24, -12, 12, 24):
            alt = cand + shift
            d = abs(alt.midi_number() - target_midi)
            if d < best_diff:
                best = alt
                best_diff = d
        return best

    @staticmethod
    def _clip_inner(instr: str, p: Pitch) -> Pitch:
        lo, hi = INNER_VOICE_RANGES[instr]
        m = p.midi_number()
        while m < lo:
            p = p + 12
            m = p.midi_number()
        while m > hi:
            p = p + (-12)
            m = p.midi_number()
        return p

    # ============================================================ melody
    def _compose_melody(
        self,
        plan: ArtSectionPlan,
        events: List[HarmonicEvent],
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

        climax_bar = self._climax_bar(plan)
        is_a_prime = (plan.name == "A_prime")

        per_bar: List[List[Note]] = []
        prev_pitch: Pitch | None = None
        recent: List[Pitch] = []
        repeat_count = 0

        for bar_idx in range(n):
            chord = bar_chord[bar_idx]
            scale = scale_asc if bar_idx <= climax_bar else scale_desc
            in_coda = self._in_coda(plan, bar_idx)

            template_name = self._melody_template(
                plan.name, bar_idx, n, climax_bar, is_a_prime, in_coda,
            )
            template = RHYTHM_TEMPLATES[template_name]
            durs: Tuple[float, ...] = template["durs"]
            rest_idxs = set(template["rests"])
            n_pitch_slots = sum(1 for i in range(len(durs)) if i not in rest_idxs)

            # Final bar — held tonic.
            if bar_idx == n - 1:
                tonic_pc = plan.key.root
                pitch = Pitch(tonic_pc, 5)
                if prev_pitch is not None:
                    pitch = self._nearest_pc(tonic_pc, prev_pitch)
                pitch = self._clip_violin(pitch)
                per_bar.append([Note(pitch, beats_per_bar)])
                prev_pitch = pitch
                continue

            # Coda bars — sparse, dissolving toward the held tonic.
            if in_coda:
                tonic_pc = plan.key.root
                base = prev_pitch if prev_pitch else Pitch(tonic_pc, 5)
                pitch = self._nearest_pc(tonic_pc, base)
                pitch = self._clip_violin(pitch)
                # Sparse: rest + sustained note. Don't tie across the bar
                # line — the next bar starts with a rest and an unterminated
                # tie produces a LilyPond warning.
                per_bar.append([
                    Note(None, 1.0),
                    Note(pitch, 2.0),
                ])
                prev_pitch = pitch
                continue

            # Choose motif transformation by bar position.
            mid_bar = n // 2
            if bar_idx < mid_bar:
                m = self.seed_motif if bar_idx % 2 == 0 else self.seed_motif.invert()
            else:
                m = (self.seed_motif.retrograde() if bar_idx % 2 == 0
                     else self.seed_motif.retrograde_inversion())

            base_octave = 5
            if is_a_prime:
                base_octave = 6 if bar_idx <= climax_bar else 5
            elif plan.name == "B":
                base_octave = 5
            else:
                base_octave = 5 if bar_idx <= climax_bar else 4

            register_floor = {
                "A":       60,
                "B":       62,
                "A_prime": 72,
            }.get(plan.name, 55)

            root_pc = chord.root() if hasattr(chord, "root") else next(iter(chord.pitch_classes))
            root_pitch = Pitch(root_pc, base_octave)

            raw = m.realize_at(root_pitch)
            pitches = [self._snap_to_scale(p, scale) for p in raw]
            pitches = [self._clip_violin(p) for p in pitches]

            # Smooth across barlines.
            if prev_pitch is not None and pitches:
                while pitches[0].midi_number() - prev_pitch.midi_number() > 9:
                    pitches = [p + (-12) for p in pitches]
                while prev_pitch.midi_number() - pitches[0].midi_number() > 9:
                    pitches = [p + 12 for p in pitches]
                pitches = [self._clip_violin(p) for p in pitches]

            # Lift into the section's register floor.
            lifted: List[Pitch] = []
            for p in pitches:
                while p.midi_number() < register_floor and p.midi_number() + 12 <= VIOLIN_MAX_MIDI:
                    p = p + 12
                lifted.append(self._clip_violin(p))
            pitches = lifted

            # Trim/pad to slot count.
            if len(pitches) > n_pitch_slots:
                if n_pitch_slots == 1:
                    pitches = [pitches[0]]
                elif n_pitch_slots == 2:
                    pitches = [pitches[0], pitches[-1]]
                elif n_pitch_slots == 3:
                    pitches = [pitches[0], pitches[len(pitches) // 2], pitches[-1]]
                else:
                    pitches = pitches[:n_pitch_slots]
            elif len(pitches) < n_pitch_slots:
                while len(pitches) < n_pitch_slots:
                    if len(pitches) >= 2:
                        a, b = pitches[-2], pitches[-1]
                        diff = b.midi_number() - a.midi_number()
                        if abs(diff) >= 3:
                            mid_midi = (a.midi_number() + b.midi_number()) // 2
                            mid_pc = PitchClass(mid_midi % 12)
                            if scale.contains(mid_pc):
                                pitches.append(Pitch(mid_pc, mid_midi // 12 - 1))
                                continue
                    pitches.append(pitches[-1])

            # Cadence bar: end on the leading tone (resolves to tonic on next).
            if bar_idx == n - 2 and pitches:
                lt_pc = plan.key.root.transpose(-1)
                lt_pitch = self._nearest_pc(lt_pc, pitches[-1])
                lt_pitch = self._clip_violin(lt_pitch)
                pitches[-1] = lt_pitch

            # Information-content selection: rerank candidates around each
            # pitch and pick the one that best targets the surprise sweet spot.
            ic_ctx = info.Context(
                chord=chord, scale=scale,
                recent=tuple(recent[-4:]),
                repeat_count=repeat_count,
            )
            for pi in range(len(pitches)):
                cands = self._neighbour_candidates(pitches[pi], scale, register_floor)
                if cands:
                    pitches[pi] = info.select_best(cands, ic_ctx)
                    pitches[pi] = self._clip_violin(pitches[pi])
                # Update context as we progress within the bar.
                if recent and recent[-1].midi_number() == pitches[pi].midi_number():
                    repeat_count += 1
                else:
                    repeat_count = 0
                recent.append(pitches[pi])
                ic_ctx = info.Context(
                    chord=chord, scale=scale,
                    recent=tuple(recent[-4:]),
                    repeat_count=repeat_count,
                )

            # Insert passing tones between melodic 3rds (NCT integration).
            pitches = nct.add_passing_tones(pitches, [chord] * len(pitches), scale)
            pitches = [self._clip_violin(p) for p in pitches]
            # Trim back to slot count after passing-tone expansion.
            if len(pitches) > n_pitch_slots:
                pitches = pitches[:n_pitch_slots]

            # Beat-2 upper-neighbor on lyrical bars (NCT).
            if (template_name in ("lyrical", "held", "long_short")
                    and len(pitches) >= 2
                    and bar_idx not in (climax_bar, n - 2)):
                cur = pitches[1] if len(pitches) > 1 else pitches[0]
                upper = self._upper_scale_neighbour(cur, scale)
                upper = self._clip_violin(upper)
                # Replace beat-2 with neighbour, keep its pitch as the resolution.
                pitches = list(pitches)
                pitches[1] = upper

            # Climax bar appoggiatura — leap up by a 6th, snapped to scale.
            if bar_idx == climax_bar and len(pitches) >= 2:
                raw_top = pitches[-1] + 9
                if raw_top.midi_number() > VIOLIN_MAX_MIDI:
                    raw_top = pitches[-1]
                top = self._snap_to_scale(raw_top, scale)
                top = self._clip_violin(top)
                pitches[-1] = top

            # Layout into Notes per template.
            notes: List[Note] = []
            p_iter = iter(pitches)
            for i, d in enumerate(durs):
                if i in rest_idxs:
                    notes.append(Note(None, d))
                else:
                    p = next(p_iter, pitches[-1] if pitches else None)
                    if p is None:
                        notes.append(Note(None, d))
                    else:
                        notes.append(Note(p, d))

            for nb in reversed(notes):
                if nb.pitch is not None:
                    prev_pitch = nb.pitch
                    break
            per_bar.append(notes)

        return per_bar

    def _melody_template(
        self,
        section_name: str,
        bar_idx: int,
        n: int,
        climax_bar: int,
        is_a_prime: bool,
        in_coda: bool,
    ) -> str:
        if in_coda:
            return "fade"
        if bar_idx == n - 2:
            return "ascent"
        if bar_idx == climax_bar:
            return "syncopated"

        # Phrase end (one bar before the cadence at start of next phrase) gets a breath.
        in_phrase = bar_idx % 4
        is_phrase_end = (in_phrase == 3) and bar_idx < n - 2

        if is_phrase_end:
            return "breath"

        if section_name == "A":
            if in_phrase == 0:
                return "lyrical"
            if in_phrase == 1:
                return "flowing"
            return "held"

        if section_name == "B":
            if in_phrase == 0:
                return "flowing"
            if in_phrase == 1:
                return "syncopated" if bar_idx >= 4 else "flowing"
            return "lyrical"

        # A'
        if in_phrase == 0:
            return "appoggiatura" if is_a_prime else "lyrical"
        if in_phrase == 1:
            return "flowing"
        return "long_short"

    def _climax_bar(self, plan: ArtSectionPlan) -> int:
        """Golden-ratio bar inside the section."""
        # Use last non-coda phrase to pick the climax inside the body.
        body_end = plan.bars - 1
        for ph in plan.phrases:
            if ph.role == "coda":
                body_end = ph.start - 1
                break
        body_len = body_end + 1
        return max(2, min(body_end - 1, int(round((1.0 / PHI) * (body_len - 1)))))

    # ------------------------------------------------ peak management
    def _enforce_peak(
        self,
        plan: ArtSectionPlan,
        melody: List[List[Note]],
        beats_per_bar: float,
    ) -> List[List[Note]]:
        # The composing scale used by the climax bar (asc form).
        scale, _ = self._scales_for(plan.key)
        return self._enforce_peak_with_scale(plan, melody, scale)

    def _enforce_peak_with_scale(
        self,
        plan: ArtSectionPlan,
        melody: List[List[Note]],
        scale: Scale,
    ) -> List[List[Note]]:
        """Force ONE highest pitch per section at the climax bar.

        Other bars get clamped one semitone below the climax peak. The
        climax peak itself is approached stepwise from below and followed
        by a descent.
        """
        if not melody:
            return melody
        climax = self._climax_bar(plan)
        # Find current climax pitch.
        climax_notes = [n for n in melody[climax] if n.pitch is not None]
        if not climax_notes:
            return melody
        # Promote the LAST pitch in the climax bar to be the peak (strong-beat
        # placement is hard in 3/4 with our templates — beat 1 of climax is
        # already the start; the peak itself is the highest point we set on
        # the climax bar).
        peak_idx = max(range(len(climax_notes)),
                       key=lambda k: climax_notes[k].pitch.midi_number())
        peak_pitch = climax_notes[peak_idx].pitch

        # Lift the peak to a register where it stands out: at least +3
        # semitones above the highest other note across the section.
        max_other = 0
        for i, bar in enumerate(melody):
            if i == climax:
                continue
            for n in bar:
                if n.pitch is not None:
                    max_other = max(max_other, n.pitch.midi_number())
        if peak_pitch.midi_number() <= max_other + 1:
            target = max_other + 3
            while peak_pitch.midi_number() < target and (peak_pitch + 12).midi_number() <= VIOLIN_MAX_MIDI:
                peak_pitch = peak_pitch + 12
            peak_pitch = self._clip_violin(peak_pitch)

        # Clamp every OTHER bar's peak to be strictly below the climax peak.
        peak_midi = peak_pitch.midi_number()
        new_melody = [list(bar) for bar in melody]
        for i, bar in enumerate(new_melody):
            if i == climax:
                continue
            for j, nn in enumerate(bar):
                if nn.pitch is not None and nn.pitch.midi_number() >= peak_midi:
                    shifted = nn.pitch + (-12)
                    while shifted.midi_number() >= peak_midi:
                        shifted = shifted + (-12)
                    bar[j] = Note(self._clip_violin(shifted), nn.duration,
                                  tie=nn.tie, ornament=nn.ornament)

        # Replace climax peak with the lifted pitch.
        cb = list(new_melody[climax])
        # Track which pitch index in cb corresponds to peak_idx in climax_notes.
        non_rest_indices = [k for k, nn in enumerate(cb) if nn.pitch is not None]
        if peak_idx < len(non_rest_indices):
            real = non_rest_indices[peak_idx]
            cb[real] = Note(peak_pitch, cb[real].duration,
                            tie=cb[real].tie, ornament=cb[real].ornament)

        # Approach by scale-step from below (one diatonic step under the peak).
        approach_pitch = self._lower_scale_neighbour(peak_pitch, scale)
        approach_pitch = self._clip_violin(approach_pitch)
        if peak_idx > 0 and peak_idx - 1 < len(non_rest_indices):
            approach_real = non_rest_indices[peak_idx - 1]
            if approach_pitch.midi_number() < peak_midi:
                cb[approach_real] = Note(approach_pitch, cb[approach_real].duration,
                                         tie=cb[approach_real].tie,
                                         ornament=cb[approach_real].ornament)
        else:
            # Modify the last note of the previous bar instead.
            if climax > 0 and new_melody[climax - 1]:
                prev_bar = list(new_melody[climax - 1])
                for k in range(len(prev_bar) - 1, -1, -1):
                    if prev_bar[k].pitch is not None:
                        if approach_pitch.midi_number() < peak_midi:
                            prev_bar[k] = Note(approach_pitch, prev_bar[k].duration,
                                               tie=prev_bar[k].tie,
                                               ornament=prev_bar[k].ornament)
                        break
                new_melody[climax - 1] = prev_bar

        # Descent: pitches AFTER the peak step diatonically downward.
        cur = peak_pitch
        for k in range(peak_idx + 1, len(non_rest_indices)):
            cur = self._lower_scale_neighbour(cur, scale)
            below = self._clip_violin(cur)
            real = non_rest_indices[k]
            cb[real] = Note(below, cb[real].duration,
                            tie=cb[real].tie, ornament=cb[real].ornament)
        new_melody[climax] = cb
        return new_melody

    def _neighbour_candidates(
        self,
        pitch: Pitch,
        scale: Scale,
        register_floor: int,
    ) -> List[Pitch]:
        """Generate up to 5 candidate pitches around ``pitch`` for IC selection."""
        cands: List[Pitch] = [pitch]
        # Adjacent scale tones above and below.
        cands.append(self._upper_scale_neighbour(pitch, scale))
        cands.append(self._lower_scale_neighbour(pitch, scale))
        # Same pitch +/- octave when in range (rare candidate).
        plus = pitch + 12
        if plus.midi_number() <= VIOLIN_MAX_MIDI:
            cands.append(plus)
        minus = pitch + (-12)
        if minus.midi_number() >= max(register_floor - 12, VIOLIN_MIN_MIDI):
            cands.append(minus)
        # Filter to in-range and dedupe by midi.
        seen = set()
        unique: List[Pitch] = []
        for c in cands:
            c2 = self._clip_violin(c)
            if c2.midi_number() < register_floor - 12:
                continue
            if c2.midi_number() in seen:
                continue
            seen.add(c2.midi_number())
            unique.append(c2)
        return unique

    @staticmethod
    def _upper_scale_neighbour(p: Pitch, scale: Scale) -> Pitch:
        offsets = list(scale.intervals)
        cur_off = (p.pitch_class.value - scale.tonic.value) % 12
        if cur_off in offsets:
            idx = offsets.index(cur_off)
        else:
            idx = min(range(len(offsets)), key=lambda k: abs(offsets[k] - cur_off))
        nxt = offsets[(idx + 1) % len(offsets)]
        new_pc = scale.tonic.transpose(nxt)
        new_pitch = Pitch(new_pc, p.octave)
        if new_pitch.midi_number() <= p.midi_number():
            new_pitch = Pitch(new_pc, p.octave + 1)
        return new_pitch

    @staticmethod
    def _lower_scale_neighbour(p: Pitch, scale: Scale) -> Pitch:
        offsets = list(scale.intervals)
        cur_off = (p.pitch_class.value - scale.tonic.value) % 12
        if cur_off in offsets:
            idx = offsets.index(cur_off)
        else:
            idx = min(range(len(offsets)), key=lambda k: abs(offsets[k] - cur_off))
        prv = offsets[(idx - 1) % len(offsets)]
        new_pc = scale.tonic.transpose(prv)
        new_pitch = Pitch(new_pc, p.octave)
        if new_pitch.midi_number() >= p.midi_number():
            new_pitch = Pitch(new_pc, p.octave - 1)
        return new_pitch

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
        while m < VIOLIN_MIN_MIDI:
            p = p + 12
            m = p.midi_number()
        return p

    # =========================================================== dynamics
    def _dynamic_plan(self, plan: ArtSectionPlan) -> List[List[Tuple[float, str]]]:
        n = plan.bars
        out: List[List[Tuple[float, str]]] = [[] for _ in range(n)]
        if n == 0:
            return out

        climax = self._climax_bar(plan)

        if plan.name == "A":
            # A: pp → mp arc (intimate, growing).
            stops = [(0, "pp"), (4, "mp"), (8, "p"), (n - 1, "mp")]
        elif plan.name == "B":
            stops = [
                (0, "p"),
                (4, "mf"),
                (max(5, climax - 1), "f"),
                (min(n - 2, climax + 1), "mf"),
                (n - 2, "p"),
            ]
        else:
            # A_prime: mf → pp (inverted from A — descending arc).
            stops = [(0, "mf"), (3, "f"), (max(4, climax + 1), "mp"),
                     (n - 4, "p"), (n - 2, "pp")]

        clean: List[Tuple[int, str]] = []
        seen: set[int] = set()
        for b, mk in stops:
            b = max(0, min(n - 1, b))
            if b in seen:
                continue
            seen.add(b)
            clean.append((b, mk))
        clean.sort(key=lambda x: x[0])

        DYN_LEVEL = {"ppp": 0, "pp": 1, "p": 2, "mp": 3, "mf": 4, "f": 5, "ff": 6}
        for i, (b, mk) in enumerate(clean):
            out[b].append((0.0, mk))
            if i + 1 < len(clean):
                nb, nmk = clean[i + 1]
                if nb == b:
                    continue
                a_lvl = DYN_LEVEL.get(mk, 3)
                b_lvl = DYN_LEVEL.get(nmk, 3)
                if b_lvl > a_lvl:
                    out[b].append((0.0, "crescendo"))
                elif b_lvl < a_lvl:
                    out[b].append((0.0, "diminuendo"))

        # sfz at the climax (bar with no other dynamic).
        if plan.name == "B":
            for cand in (climax, climax + 1, climax - 1):
                if 0 <= cand < n and not out[cand]:
                    out[cand].append((0.0, "sfz"))
                    break
        elif plan.name == "A_prime":
            for cand in (climax, climax - 1, climax + 1):
                if 0 <= cand < n and not out[cand]:
                    out[cand].append((0.0, "sfz"))
                    break

        return out

    # ============================================================ writer
    def _write_bar(
        self,
        bar: Bar,
        bar_idx: int,
        plan: ArtSectionPlan,
        melody: List[Note],
        bass: List[Note],
        inner: Dict[str, List[Note]],
        dyn: List[Tuple[float, str]],
        beats_per_bar: float,
    ) -> None:
        tutti_dyn = [(o, m) for o, m in dyn if m != "sfz"]

        solo = bar.add_voice("Solo Violin")
        self._write_voice_notes(solo, melody, beats_per_bar)
        for offset, mk in dyn:
            solo.dynamics.append(DynamicMark(offset, mk))

        cello = bar.add_voice("Cello")
        self._write_voice_notes(cello, bass, beats_per_bar)
        for offset, mk in tutti_dyn:
            cello.dynamics.append(DynamicMark(offset, mk))

        for instr in ("Viola", "Violin II", "Violin I"):
            v = bar.add_voice(instr)
            notes = inner.get(instr, [Note(None, beats_per_bar)])
            self._write_voice_notes(v, notes, beats_per_bar)
            for offset, mk in tutti_dyn:
                v.dynamics.append(DynamicMark(offset, mk))

    @staticmethod
    def _write_voice_notes(voice: Voice, notes: List[Note], beats_per_bar: float) -> None:
        total = 0.0
        for n in notes:
            d = min(n.duration, beats_per_bar - total)
            if d <= 1e-6:
                break
            voice.add_note(n.pitch, d, tie=n.tie, ornament=n.ornament)
            # Carry over any attachments (slur markers, markup, fermatas).
            atts = list(getattr(n, "attachments", []) or [])
            if atts:
                voice.notes[-1].attachments.extend(atts)
            total += d
        if total < beats_per_bar - 1e-6:
            voice.add_rest(beats_per_bar - total)

    # =========================================================== rich harmony
    def _enrich_progression(
        self,
        events: List[HarmonicEvent],
        plan: ArtSectionPlan,
    ) -> List[HarmonicEvent]:
        """Upgrade selected chord events with extensions / chromatic flavour.

        Specifically:
          * Cadence-approach dominants become V7 (richer pull to tonic).
          * Emotional peaks (climax bar, A_prime opening) get a maj7 lift.
          * B section opening gets a Neapolitan 6th (the most surprising
            chord in tonal music — bII in first inversion).
          * A_prime climax is preceded by an Italian augmented-6th → V → I,
            the most dramatic cadence in the tonal idiom.
        """
        if not events:
            return events
        out = [HarmonicEvent(e.bar, e.beat, e.duration, e.chord, e.cadential)
               for e in events]
        key_root = plan.key.root
        is_minor = plan.key.mode in ("minor", "natural_minor", "aeolian")

        # 1) Promote cadence-prep dominants to V7.
        for ev in out:
            if not ev.cadential:
                continue
            # Identify the dominant: chord whose root is V (tonic + 7).
            try:
                root = ev.chord.root()
            except Exception:
                continue
            if root.value == key_root.transpose(7).value:
                # Replace with dominant 7th.
                ev.chord = ExtendedChord.dominant_seventh(root).as_chord()

        # 2) maj7 lift on the climax bar.
        climax = self._climax_bar(plan)
        for ev in out:
            if ev.bar == climax and ev.beat == 0.0:
                try:
                    root = ev.chord.root()
                except Exception:
                    continue
                if not is_minor and root.value == key_root.value:
                    # I -> Imaj7 at the peak — luminous, bittersweet.
                    ev.chord = ExtendedChord.major_seventh(root).as_chord()
                    break

        # 3) Neapolitan 6th opening the B section.
        if plan.name == "B" and out:
            n6 = ExtendedChord.neapolitan(plan.key.root).as_chord()
            # Place on the very first event so it gets full duration.
            first = out[0]
            first.chord = n6

        # 4) Italian +6 → V → I at A_prime climax.
        if plan.name == "A_prime":
            # Inject It+6 one beat before the climax bar (bumping into V).
            it6 = ExtendedChord.italian_augmented_sixth(plan.key.root).as_chord()
            cb = climax
            if cb >= 1:
                # Replace the chord on (cb-1) — the approach bar — with It+6.
                for ev in out:
                    if ev.bar == cb - 1 and ev.beat == 0.0:
                        ev.chord = it6
                        ev.cadential = ev.cadential or "AUG6"
                        break
        return out

    # ===================================================== conversation
    def _add_voice_conversation(
        self,
        inner_per_bar: List[Dict[str, List[Note]]],
        melody_per_bar: List[List[Note]],
        plan: ArtSectionPlan,
    ) -> List[Dict[str, List[Note]]]:
        """Make Violin I echo a 2-bar fragment of the solo line.

        Picks a short fragment from bars 2-3 of the section and re-emits it
        in Violin I two bars later, transposed down an octave and inverted
        — Violin I "answering" the solo's question.
        """
        n = plan.bars
        if n < 6:
            return inner_per_bar
        # Build a sparse per-bar list for Violin I that we will overwrite.
        v1_existing: List[List[Note]] = [
            list(inner_per_bar[i].get("Violin I", [])) for i in range(n)
        ]
        # Source phrase: bars 2-3 of the solo melody.
        src_start, src_end = 2, 3
        v1_new = conv.echo(
            source_per_bar=melody_per_bar,
            target_per_bar=v1_existing,
            source_start_bar=src_start,
            source_end_bar=src_end,
            delay_bars=2,
            transposition=-12,
            invert=True,
        )
        # Clip the echoed bars to violin-I range and re-attach.
        beats_per_bar = float(self.time_signature[0])
        out = [dict(d) for d in inner_per_bar]
        for bar_idx in range(src_start + 2, min(src_end + 2 + 1, n)):
            clipped: List[Note] = []
            total = 0.0
            for note in v1_new[bar_idx]:
                if total + note.duration > beats_per_bar + 1e-6:
                    break
                if note.pitch is None:
                    clipped.append(note)
                else:
                    p = self._clip_inner("Violin I", note.pitch)
                    clipped.append(Note(p, note.duration, tie=note.tie,
                                        ornament=note.ornament))
                total += note.duration
            if total < beats_per_bar - 1e-6:
                clipped.append(Note(None, beats_per_bar - total))
            out[bar_idx]["Violin I"] = clipped
        return out

    # ===================================================== slur marks
    def _add_phrase_slurs(
        self,
        melody_per_bar: List[List[Note]],
        plan: ArtSectionPlan,
    ) -> None:
        """Attach LilyPond phrasing slurs to each 4-bar phrase of the solo."""
        for ph in plan.phrases:
            start, end = ph.start, ph.end
            # Find first sounding note in the phrase.
            first_idx: tuple[int, int] | None = None
            last_idx: tuple[int, int] | None = None
            for b in range(start, end + 1):
                if b >= len(melody_per_bar):
                    break
                for j, n in enumerate(melody_per_bar[b]):
                    if n.pitch is not None:
                        if first_idx is None:
                            first_idx = (b, j)
                        last_idx = (b, j)
            if first_idx is None or last_idx is None:
                continue
            fb, fj = first_idx
            lb, lj = last_idx
            # We attach slur tokens to a *fresh* Note so we don't mutate
            # the existing one across bar boundaries.
            old = melody_per_bar[fb][fj]
            opened = Note(old.pitch, old.duration, tie=old.tie, ornament=old.ornament,
                          attachments=list(old.attachments) + ["\\("])
            melody_per_bar[fb][fj] = opened
            old = melody_per_bar[lb][lj]
            closed = Note(old.pitch, old.duration, tie=old.tie, ornament=old.ornament,
                          attachments=list(old.attachments) + ["\\)"])
            melody_per_bar[lb][lj] = closed

    # ============================================== orchestration markup
    def _add_orchestration_markup(
        self,
        plan: ArtSectionPlan,
        melody_per_bar: List[List[Note]],
        bass_per_bar: List[List[Note]],
        inner_per_bar: List[Dict[str, List[Note]]],
    ) -> None:
        """Attach string-technique markup to the first sounding note of
        specific instruments at section start (con sordino / pizz / arco /
        vibrato espressivo / morendo)."""

        def attach_to_first(per_bar: List[List[Note]] | List[Dict[str, List[Note]]],
                            instr: str | None,
                            text: str) -> None:
            for bar_idx, bar in enumerate(per_bar):
                seq = bar if isinstance(bar, list) else bar.get(instr or "", [])
                for j, n in enumerate(seq):
                    if n.pitch is not None:
                        new = Note(n.pitch, n.duration, tie=n.tie,
                                   ornament=n.ornament,
                                   attachments=list(n.attachments) + [text])
                        seq[j] = new
                        return

        if plan.name == "A":
            # Cello opens muted, intimate.
            attach_to_first(bass_per_bar, None,
                            r'^\markup{\italic "con sordino"}')
        elif plan.name == "B":
            # Cello switches to pizzicato, fewer voices.
            attach_to_first(bass_per_bar, None,
                            r'^\markup{\italic "pizz."}')
            # Mark vibrato espressivo on the solo at the climax bar.
            climax = self._climax_bar(plan)
            if 0 <= climax < len(melody_per_bar):
                for j, n in enumerate(melody_per_bar[climax]):
                    if n.pitch is not None:
                        new = Note(n.pitch, n.duration, tie=n.tie,
                                   ornament=n.ornament,
                                   attachments=list(n.attachments)
                                   + [r'^\markup{\italic "vibrato espressivo"}'])
                        melody_per_bar[climax][j] = new
                        break
        else:  # A_prime
            # Cello returns to arco; coda gets morendo on the solo.
            attach_to_first(bass_per_bar, None,
                            r'^\markup{\italic "arco"}')
            # Find first coda bar of the solo.
            for ph in plan.phrases:
                if ph.role != "coda":
                    continue
                if ph.start < len(melody_per_bar):
                    for j, n in enumerate(melody_per_bar[ph.start]):
                        if n.pitch is not None:
                            new = Note(n.pitch, n.duration, tie=n.tie,
                                       ornament=n.ornament,
                                       attachments=list(n.attachments)
                                       + [r'^\markup{\italic "morendo"}'])
                            melody_per_bar[ph.start][j] = new
                            break
                break

    # ===================================================== rubato marks
    def _add_rubato_marks(self, section: Section, plan: ArtSectionPlan) -> None:
        """Insert tempo / fermata / breath markings on the right bars."""
        n = len(section.bars)
        if n == 0:
            return
        base_tempo = self.tempo
        slow_tempo = max(40, base_tempo - 8)
        accel_tempo = base_tempo + 6

        # 1) "a tempo" at the start of every section so any preceding
        # ritardando is reset cleanly.
        section.bars[0].leading_markup.append(rf"\tempo 4 = {base_tempo}")

        # 2) Ritardando before the section's final cadence (last 2 bars).
        # We use \tempo with a string + new tempo, which LilyPond renders
        # as a metronome change with text — robust across versions.
        if n >= 2:
            section.bars[-2].leading_markup.append(r'\tempo \markup{\italic "rit."}')
            section.bars[-1].leading_markup.append(rf"\tempo 4 = {slow_tempo}")

        # 3) Accelerando into the B-section climax.
        if plan.name == "B":
            climax = self._climax_bar(plan)
            if 1 <= climax < n - 1:
                section.bars[max(0, climax - 1)].leading_markup.append(
                    r'\tempo \markup{\italic "accel."}'
                )
                section.bars[climax].leading_markup.append(rf"\tempo 4 = {accel_tempo}")

        # 4) Fermata on the last note of A_prime (final-bar held tonic).
        if plan.name == "A_prime":
            last_bar = section.bars[-1]
            for voice in last_bar.voices.values():
                for j in range(len(voice.notes) - 1, -1, -1):
                    if voice.notes[j].pitch is not None:
                        voice.notes[j].attachments.append(r"\fermata")
                        break

        # 5) Breath marks at phrase boundaries (between phrases).
        for i, ph in enumerate(plan.phrases[:-1]):
            br_bar = ph.end
            if 0 <= br_bar < n:
                # Attach \breathe to the last solo note of the bar.
                solo = section.bars[br_bar].voices.get("Solo Violin")
                if solo:
                    for j in range(len(solo.notes) - 1, -1, -1):
                        if solo.notes[j].pitch is not None:
                            solo.notes[j].attachments.append(r"\breathe")
                            break

    # ===================================================== craft theme inject
    def _inject_craft_theme(
        self,
        plan: ArtSectionPlan,
        melody_per_bar: List[List[Note]],
        beats_per_bar: float,
    ) -> List[List[Note]]:
        """Replace the first 4 bars of the A-section solo with a hummable
        theme from melody_craft.generate_theme.

        The theme repeats its opening rhythm, has one stepwise high point,
        and ends on a stable chord tone — producing a clean first
        impression for the listener.
        """
        n = plan.bars
        if n < 4:
            return melody_per_bar
        bars_to_replace = min(4, n - 1)
        phrase_beats = bars_to_replace * beats_per_bar
        try:
            theme = mc.generate_theme(
                key=plan.key,
                chord_progression=list(plan.chords),
                phrase_length=phrase_beats,
                character="tender",
                time_signature=self.time_signature,
                register_floor_midi=60,
                register_ceiling_midi=84,
            )
        except Exception:
            return melody_per_bar
        if not theme:
            return melody_per_bar
        # Pack the flat theme into bars.
        bar_lens = [beats_per_bar] * bars_to_replace
        repacked = conv._repack_into_bars(theme, bar_lens)
        out = [list(b) for b in melody_per_bar]
        for i, bar in enumerate(repacked):
            if i < len(out):
                out[i] = bar
        return out
