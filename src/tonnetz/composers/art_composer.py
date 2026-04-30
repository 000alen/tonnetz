"""ArtComposer — short, intimate piece generator (ABA' form).

A 30-60 bar string-quartet miniature in the spirit of Albéniz's
"Dedicatoria" or a Schumann Albumblatt. Music quality, not just correctness.

Each instrument has its own line:

  * Cello — independent bass line (stepwise root motion, walking bass in B,
    leaps to dominant at cadence approaches, half + quarter on phrase-starts).
  * Viola, Violin II, Violin I — sustained inner voices using the optimizer's
    voicings, smoothed to nearest-note voice leading (max 4th between bars).
    A' uses a broken-chord cascade instead of straight sustain.
  * Solo Violin — phrase-shaped melody with rhythmic variety drawn from a
    template palette (lyrical, flowing, held, breath, syncopated, drop).
    Antecedent + consequent across each 4-bar phrase, climax at φ⁻¹,
    suspensions at PAC, breathing rests at phrase ends.

Per-bar dynamic arc with hairpins, sfz at the climax, A' coda dissolves to pp.
"""

from __future__ import annotations
from dataclasses import dataclass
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
# In 3/4 time. Each template yields slot durations summing to 3.0.
# `rests` lists slot indices (0-based) that render as rests, not pitches.
RHYTHM_TEMPLATES: Dict[str, Dict] = {
    "flowing":      {"durs": (1.0, 0.5, 0.5, 1.0), "rests": ()},
    "lyrical":      {"durs": (1.5, 0.5, 1.0),       "rests": ()},
    "ascent":       {"durs": (1.0, 1.0, 1.0),       "rests": ()},
    "held":         {"durs": (2.0, 1.0),            "rests": ()},
    "drop":         {"durs": (3.0,),                "rests": ()},
    "breath":       {"durs": (1.0, 1.0, 1.0),       "rests": (2,)},
    "after_breath": {"durs": (1.0, 2.0),            "rests": (0,)},
    "syncopated":   {"durs": (0.5, 1.5, 1.0),       "rests": ()},
    "appoggiatura": {"durs": (0.5, 2.5),            "rests": ()},  # leans on 2nd
    "long_short":   {"durs": (2.0, 1.0),            "rests": ()},
    "short_long":   {"durs": (1.0, 2.0),            "rests": ()},
    "fade":         {"durs": (1.0, 2.0),            "rests": (1,)},  # q + h-rest
}


@dataclass
class ArtSectionPlan:
    """Plan for one ABA' section."""
    name: str
    bars: int
    key: Key
    chords: Tuple[Chord, ...]
    character: str
    figuration: str        # "sustained" | "broken" | "walking"
    cadence: cad.CadenceType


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

        return [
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
        chord_stream = [ev.chord for ev in events]
        try:
            voicings = self.optimizer.realize_progression(chord_stream)
        except ValueError:
            return
        voicings = self._repair_counterpoint(voicings)
        voicings = self._apply_cadential_suspensions(voicings, events)

        # Dynamic plan: list of (marking, hairpin_or_None) per bar.
        dyn_plan = self._dynamic_plan(plan)

        scale_asc, scale_desc = self._scales_for(plan.key)

        bass_per_bar = self._compose_bass_line(plan, events, beats_per_bar)
        inner_per_bar = self._compose_inner_voices(plan, events, voicings, beats_per_bar)
        melody_per_bar = self._compose_melody(
            plan, events, scale_asc, scale_desc, beats_per_bar,
        )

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
        opening = min(2, n // 4 or 1)
        cad_bars = min(2, n // 4 or 1)
        bar = 0

        while bar < opening:
            ch = nxt()
            if bar + 1 < opening:
                events.append(HarmonicEvent(bar, 0.0, beats_per_bar * 2, ch))
                bar += 2
            else:
                events.append(HarmonicEvent(bar, 0.0, beats_per_bar, ch))
                bar += 1

        # Mid-phrase half-cadence at bar n//2 - 1 (gives audible 4-bar arc).
        mid_cad = max(1, n // 2 - 1) if n >= 8 else None

        middle_end = n - cad_bars
        while bar < middle_end:
            if mid_cad is not None and bar == mid_cad:
                # Half cadence on mid: previous chord + V
                tonic = self._tonic_chord(plan.key.root, plan.key.mode)
                dom = Chord.major(plan.key.root.transpose(7))
                half = beats_per_bar / 2
                events.append(HarmonicEvent(bar, 0.0, half, tonic))
                events.append(HarmonicEvent(bar, half, half, dom, cadential="HC"))
                bar += 1
            else:
                events.append(HarmonicEvent(bar, 0.0, beats_per_bar, nxt()))
                bar += 1

        # Section cadence: pen-ult bar splits PD + D, last bar resolves.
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
    ) -> List[List[Note]]:
        """Per-bar bass: roots, walking, leaps, cadence approach."""
        by_bar: Dict[int, List[HarmonicEvent]] = {}
        for ev in events:
            by_bar.setdefault(ev.bar, []).append(ev)
        for bar_evs in by_bar.values():
            bar_evs.sort(key=lambda e: e.beat)

        n = plan.bars
        out: List[List[Note]] = []
        prev_pitch: Pitch | None = None
        is_b_walking = (plan.figuration == "walking")
        scale = plan.key.root
        sc = Scale.from_mode(plan.key.root, plan.key.mode if plan.key.mode != "minor" else "natural_minor")

        for bar_idx in range(n):
            bar_evs = by_bar.get(bar_idx, [])
            if not bar_evs:
                out.append([Note(None, beats_per_bar)])
                continue

            is_final = bar_idx == n - 1
            is_penult = bar_idx == n - 2
            is_phrase_start = bar_idx % 4 == 0 and bar_idx > 0
            is_phrase_end = bar_idx % 4 == 3
            in_b_walking_zone = is_b_walking and 2 <= bar_idx < n - 2

            notes_for_bar: List[Note] = []

            # ----- multi-event (cadence split) bar: half + half ---------
            if len(bar_evs) >= 2:
                for i, ev in enumerate(bar_evs):
                    pitch = self._pick_bass_pitch(ev.chord.root(), prev_pitch)
                    # On final D of a cadence, leap up if needed for a strong arrival
                    if i > 0 and bar_idx == n - 2 and prev_pitch is not None:
                        # Approach dominant from above by step or by 5th leap
                        target = self._pick_bass_pitch(ev.chord.root(), prev_pitch)
                        # If smooth target is too close to prev, use a 4th/5th leap.
                        if abs(target.midi_number() - prev_pitch.midi_number()) <= 2:
                            pitch = self._maybe_leap(target, prev_pitch)
                        else:
                            pitch = target
                    notes_for_bar.append(Note(pitch, ev.duration))
                    prev_pitch = pitch
                out.append(notes_for_bar)
                continue

            ev = bar_evs[0]
            root_pc = ev.chord.root()

            # ----- final bar: held tonic root -------------------------
            if is_final:
                pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                # Land in low register for finality.
                while pitch.midi_number() > 50 and pitch.midi_number() - 12 >= CELLO_MIN_MIDI:
                    pitch = pitch + (-12)
                notes_for_bar.append(Note(pitch, beats_per_bar))

            # ----- B-section walking bass: q q q ----------------------
            elif in_b_walking_zone:
                root_pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                next_evs = by_bar.get(bar_idx + 1, [])
                next_root_pc = next_evs[0].chord.root() if next_evs else root_pc
                next_pitch = self._pick_bass_pitch(next_root_pc, root_pitch)
                # Walk: root -> chord 5th -> step toward next root
                fifth_pitch = self._adjust_octave(
                    Pitch(root_pc.transpose(7), root_pitch.octave), root_pitch
                )
                fifth_pitch = self._clip_cello(fifth_pitch)
                step_pitch = self._step_toward(fifth_pitch, next_pitch, sc)
                step_pitch = self._clip_cello(step_pitch)
                notes_for_bar.append(Note(root_pitch, 1.0))
                notes_for_bar.append(Note(fifth_pitch, 1.0))
                notes_for_bar.append(Note(step_pitch, 1.0))

            # ----- phrase start: leap to root, then settle on 5th -----
            elif is_phrase_start:
                root_pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                # Force a 4th/5th leap from prev_pitch when possible.
                if prev_pitch is not None and abs(root_pitch.midi_number() - prev_pitch.midi_number()) <= 2:
                    root_pitch = self._maybe_leap(root_pitch, prev_pitch)
                fifth_pitch = self._adjust_octave(
                    Pitch(root_pc.transpose(7), root_pitch.octave), root_pitch
                )
                fifth_pitch = self._clip_cello(fifth_pitch)
                notes_for_bar.append(Note(root_pitch, 2.0))
                notes_for_bar.append(Note(fifth_pitch, 1.0))

            # ----- phrase end: half + step approach to next bar -------
            elif is_phrase_end:
                root_pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                next_evs = by_bar.get(bar_idx + 1, [])
                if next_evs:
                    next_root_pc = next_evs[0].chord.root()
                    next_pitch = self._pick_bass_pitch(next_root_pc, root_pitch)
                    approach = self._step_toward(root_pitch, next_pitch, sc)
                    approach = self._clip_cello(approach)
                else:
                    approach = root_pitch
                notes_for_bar.append(Note(root_pitch, 2.0))
                notes_for_bar.append(Note(approach, 1.0))

            # ----- default: dotted half on root -----------------------
            else:
                pitch = self._pick_bass_pitch(root_pc, prev_pitch)
                notes_for_bar.append(Note(pitch, beats_per_bar))

            for nb in reversed(notes_for_bar):
                if nb.pitch is not None:
                    prev_pitch = nb.pitch
                    break
            out.append(notes_for_bar)

        return out

    def _pick_bass_pitch(self, root_pc: PitchClass, prev: Pitch | None) -> Pitch:
        """Choose a cello-register pitch for ``root_pc``, smoothed from ``prev``."""
        candidates = []
        for octv in (1, 2, 3):
            p = Pitch(root_pc, octv)
            if CELLO_MIN_MIDI <= p.midi_number() <= CELLO_MAX_MIDI:
                candidates.append(p)
        if not candidates:
            # Force into range
            p = Pitch(root_pc, 2)
            while p.midi_number() < CELLO_MIN_MIDI:
                p = p + 12
            while p.midi_number() > CELLO_MAX_MIDI:
                p = p + (-12)
            candidates = [p]
        if prev is None:
            target = 41  # F2 — middle of cello bass range
            return min(candidates, key=lambda p: abs(p.midi_number() - target))
        return min(candidates, key=lambda p: abs(p.midi_number() - prev.midi_number()))

    @staticmethod
    def _adjust_octave(pitch: Pitch, anchor: Pitch) -> Pitch:
        while pitch.midi_number() - anchor.midi_number() > 7:
            pitch = pitch + (-12)
        while anchor.midi_number() - pitch.midi_number() > 7:
            pitch = pitch + 12
        return pitch

    def _step_toward(self, frm: Pitch, to: Pitch, scale: Scale) -> Pitch:
        """Return the scale step from ``frm`` in the direction of ``to``."""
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
        # Keep close to frm.
        while new_pitch.midi_number() - frm.midi_number() > 6:
            new_pitch = new_pitch + (-12)
        while frm.midi_number() - new_pitch.midi_number() > 6:
            new_pitch = new_pitch + 12
        return new_pitch

    @staticmethod
    def _maybe_leap(target: Pitch, prev: Pitch) -> Pitch:
        """If ``target`` is too close to ``prev``, transpose by ±12 for a leap."""
        diff = target.midi_number() - prev.midi_number()
        if abs(diff) >= 5:
            return target
        # Try octave below first (more common in bass), then above.
        candidates = [target + (-12), target + 12]
        candidates = [
            c for c in candidates
            if CELLO_MIN_MIDI <= c.midi_number() <= CELLO_MAX_MIDI
            and abs(c.midi_number() - prev.midi_number()) >= 5
            and abs(c.midi_number() - prev.midi_number()) <= 12
        ]
        if not candidates:
            return target
        return min(candidates, key=lambda c: abs(abs(c.midi_number() - prev.midi_number()) - 7))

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
        """Return a list of {instr_name -> [Note,...]} per bar."""
        by_bar: Dict[int, List[Tuple[HarmonicEvent, Voicing]]] = {}
        for ev, vc in zip(events, voicings):
            by_bar.setdefault(ev.bar, []).append((ev, vc))
        for pairs in by_bar.values():
            pairs.sort(key=lambda x: x[0].beat)

        n = plan.bars
        out: List[Dict[str, List[Note]]] = []
        # Smoothed running pitch per inner voice.
        running: Dict[str, Pitch] = {}

        for bar_idx in range(n):
            bar_pairs = by_bar.get(bar_idx, [])
            bar_dict: Dict[str, List[Note]] = {}

            if not bar_pairs:
                for instr in ("Viola", "Violin II", "Violin I"):
                    bar_dict[instr] = [Note(None, beats_per_bar)]
                out.append(bar_dict)
                continue

            figuration = self._inner_figuration_for_bar(plan, bar_idx, n)

            for vidx, instr in QUARTET_VOICE_TO_INSTRUMENT.items():
                if vidx == 0:  # cello has its own line
                    continue
                bar_notes: List[Note] = []
                for ev, vc in bar_pairs:
                    if vidx >= len(vc.pitches):
                        bar_notes.append(Note(None, ev.duration))
                        continue
                    pitch = vc.pitches[vidx]
                    prev = running.get(instr)
                    if prev is not None:
                        # Voice leading: nearest octave of pitch.pc to prev.
                        pitch = self._nearest_pc(pitch.pitch_class, prev)
                    pitch = self._clip_inner(instr, pitch)

                    seg = self._inner_figure(figuration, vidx, pitch, ev.duration)
                    bar_notes.extend(seg)
                    running[instr] = pitch

                bar_dict[instr] = bar_notes
            out.append(bar_dict)

        return out

    def _inner_figuration_for_bar(
        self,
        plan: ArtSectionPlan,
        bar_idx: int,
        n: int,
    ) -> str:
        # Last bar of any section: tutti sustained for the cadence.
        if bar_idx == n - 1 or bar_idx == n - 2:
            return "sustained"

        if plan.name == "A":
            # Mostly sustained, with a gentle pulse mid-section.
            return "pulsing" if 4 <= bar_idx < 8 and bar_idx % 2 == 0 else "sustained"

        if plan.name == "B":
            # Sustained with mid-bar swell into climax.
            climax_bar = max(1, int(round((1.0 / PHI) * (n - 1))))
            if abs(bar_idx - climax_bar) <= 1:
                return "pulsing"
            return "sustained"

        # A': broken-chord cascade except the coda (last 3 bars) which fades.
        if bar_idx >= n - 3:
            return "fade"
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
        """One single-voice inner-voice figure summing to ``beats``."""
        if figuration == "sustained":
            return [Note(pitch, beats)]

        if figuration == "pulsing":
            # quarter pulses: in 3/4 -> 3 quarter notes. Fewer if seg < bar.
            count = max(1, int(round(beats / 1.0)))
            d = beats / count
            return [Note(pitch, d) for _ in range(count)]

        if figuration == "broken":
            # Cascade: V1 (vidx 3) on beat 1 only, V2 (vidx 2) on beats 2-3,
            # Viola (vidx 1) sustained whole. Heard together = harp-like roll.
            if vidx == 3:  # Violin I — top of cascade, beat 1 entry
                return [Note(pitch, beats / 3.0), Note(None, 2.0 * beats / 3.0)]
            if vidx == 2:  # Violin II — beat 2 entry, sustained to end
                return [Note(None, beats / 3.0), Note(pitch, 2.0 * beats / 3.0)]
            # Viola — full sustain underneath
            return [Note(pitch, beats)]

        if figuration == "fade":
            # Coda figure: short note, then rest the rest of the bar.
            # Each voice plays fewer notes the higher it sits.
            if vidx == 3:
                return [Note(None, beats)]                     # silent
            if vidx == 2:
                return [Note(pitch, beats / 3.0), Note(None, 2.0 * beats / 3.0)]
            return [Note(pitch, 2.0 * beats / 3.0), Note(None, beats / 3.0)]

        # default
        return [Note(pitch, beats)]

    @staticmethod
    def _nearest_pc(pc: PitchClass, anchor: Pitch) -> Pitch:
        """Octave of ``pc`` whose MIDI number is closest to ``anchor``."""
        target_midi = anchor.midi_number()
        # The pitch class octave-nearest to anchor: ``target_midi // 12``
        # then refine by ±12 if necessary.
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

        climax_bar = max(2, min(n - 2, int(round((1.0 / PHI) * (n - 1)))))
        mid_bar = n // 2
        is_a_prime = (plan.name == "A_prime")

        per_bar: List[List[Note]] = []
        prev_pitch: Pitch | None = None

        for bar_idx in range(n):
            chord = bar_chord[bar_idx]
            scale = scale_asc if bar_idx <= climax_bar else scale_desc

            # Decide rhythm template by phrase position + section.
            template_name = self._melody_template(
                plan.name, bar_idx, n, climax_bar, is_a_prime,
            )
            template = RHYTHM_TEMPLATES[template_name]
            durs: Tuple[float, ...] = template["durs"]
            rest_idxs = set(template["rests"])
            n_pitch_slots = sum(1 for i in range(len(durs)) if i not in rest_idxs)

            # Soloist silent on coda (last bar of A' before final): make it sparse.
            # Final bar = held tonic on scale degree 1.
            if bar_idx == n - 1:
                tonic_pc = plan.key.root
                root_octave = 5 if not is_a_prime else 5
                pitch = Pitch(tonic_pc, root_octave)
                pitch = self._clip_violin(pitch)
                if prev_pitch is not None:
                    pitch = self._nearest_pc(tonic_pc, prev_pitch)
                    pitch = self._clip_violin(pitch)
                per_bar.append([Note(pitch, beats_per_bar)])
                prev_pitch = pitch
                continue

            # Coda: very last 2 bars of A' use sparse "fade" / "after_breath".
            if is_a_prime and bar_idx >= n - 3:
                tonic_pc = plan.key.root
                pitch = Pitch(tonic_pc, 5)
                if prev_pitch is not None:
                    pitch = self._nearest_pc(tonic_pc, prev_pitch)
                pitch = self._clip_violin(pitch)
                # Sparse: rest + held note
                if bar_idx == n - 3:
                    per_bar.append([
                        Note(None, 1.0),
                        Note(pitch, 2.0, tie=True),
                    ])
                else:  # n-2 — held echo
                    per_bar.append([Note(pitch, beats_per_bar)])
                prev_pitch = pitch
                continue

            # Choose motif transformation.
            if bar_idx < mid_bar:
                m = self.seed_motif if bar_idx % 2 == 0 else self.seed_motif.invert()
            else:
                m = (self.seed_motif.retrograde() if bar_idx % 2 == 0
                     else self.seed_motif.retrograde_inversion())

            # Octave: A in 5, B drifts up, A' starts a 5th higher than A.
            base_octave = 5
            if is_a_prime:
                base_octave = 6 if bar_idx <= climax_bar else 5
            elif plan.name == "B":
                base_octave = 5 if bar_idx <= climax_bar else 5
            else:
                base_octave = 5 if bar_idx <= climax_bar else 4

            # Per-section register floor — A' must sit above the A statement.
            register_floor = {
                "A":       60,  # C4
                "B":       62,  # D4
                "A_prime": 72,  # C5 (one full octave above A)
            }.get(plan.name, 55)

            root_pc = chord.root() if hasattr(chord, "root") else next(iter(chord.pitch_classes))
            root_pitch = Pitch(root_pc, base_octave)

            raw = m.realize_at(root_pitch)
            pitches = [self._snap_to_scale(p, scale) for p in raw]
            pitches = [self._clip_violin(p) for p in pitches]

            # Smooth across barlines (one-octave window).
            if prev_pitch is not None and pitches:
                while pitches[0].midi_number() - prev_pitch.midi_number() > 9:
                    pitches = [p + (-12) for p in pitches]
                while prev_pitch.midi_number() - pitches[0].midi_number() > 9:
                    pitches = [p + 12 for p in pitches]
                pitches = [self._clip_violin(p) for p in pitches]

            # Enforce the section's register floor so A' stays in the upper register.
            lifted: List[Pitch] = []
            for p in pitches:
                while p.midi_number() < register_floor and p.midi_number() + 12 <= VIOLIN_MAX_MIDI:
                    p = p + 12
                lifted.append(self._clip_violin(p))
            pitches = lifted

            # Trim or pad to n_pitch_slots.
            if len(pitches) > n_pitch_slots:
                # Take the most expressive pitches — keep first and last, drop middles.
                if n_pitch_slots == 1:
                    pitches = [pitches[0]]
                elif n_pitch_slots == 2:
                    pitches = [pitches[0], pitches[-1]]
                elif n_pitch_slots == 3:
                    pitches = [pitches[0], pitches[len(pitches) // 2], pitches[-1]]
                else:
                    pitches = pitches[:n_pitch_slots]
            elif len(pitches) < n_pitch_slots:
                # Add a passing tone or repeat the last.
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

            # Climax bar: appoggiatura — leap up by a 6th into the second slot.
            if bar_idx == climax_bar and len(pitches) >= 2:
                top = pitches[-1] + 9 if (pitches[-1] + 9).midi_number() <= VIOLIN_MAX_MIDI else pitches[-1]
                top = self._clip_violin(top)
                pitches[-1] = top

            # Cadence approach: at the bar before final, end on the leading tone.
            if bar_idx == n - 2 and pitches:
                lt_pc = plan.key.root.transpose(-1)
                lt_pitch = self._nearest_pc(lt_pc, pitches[-1])
                lt_pitch = self._clip_violin(lt_pitch)
                pitches[-1] = lt_pitch

            # Lay out: assemble notes and rests per template.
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

            # Track last pitch.
            for nb in reversed(notes):
                if nb.pitch is not None:
                    prev_pitch = nb.pitch
                    break
            per_bar.append(notes)

        return per_bar

    @staticmethod
    def _melody_template(
        section_name: str,
        bar_idx: int,
        n: int,
        climax_bar: int,
        is_a_prime: bool,
    ) -> str:
        in_phrase = bar_idx % 4
        is_phrase_end = (in_phrase == 3) and bar_idx < n - 2

        # The bar before the section cadence: clear ascent/lead-in.
        if bar_idx == n - 2:
            return "ascent"
        if bar_idx == climax_bar:
            return "syncopated"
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
            return "lyrical" if not is_a_prime else "appoggiatura"
        if in_phrase == 1:
            return "flowing"
        return "long_short"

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
        """Per-bar list of (beat_offset, marking) tuples for the bar's dynamics."""
        n = plan.bars
        out: List[List[Tuple[float, str]]] = [[] for _ in range(n)]
        if n == 0:
            return out

        climax = max(2, min(n - 2, int(round((1.0 / PHI) * (n - 1)))))

        # Section profiles. Stops bracket the climax so the bar itself is free
        # to take a `\sfz` accent without colliding with a hairpin.
        if plan.name == "A":
            stops = [(0, "pp"), (4, "mp"), (8, "p"), (n - 1, "mp")]
        elif plan.name == "B":
            stops = [
                (0, "p"),
                (4, "mf"),
                (max(5, climax - 1), "f"),
                (min(n - 2, climax + 1), "mf"),
                (n - 2, "p"),
            ]
        else:  # A_prime
            stops = [(0, "mp"), (4, "f"), (8, "p"), (n - 3, "pp")]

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

        # `\sfz` on a bar with no other dynamic so LilyPond doesn't warn about
        # conflicting absolute-dynamic events.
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
        # Tutti dynamics (level changes + hairpins) apply to every voice;
        # `\sfz` is reserved for the soloist so it pops out of the texture.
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
            total += d
        if total < beats_per_bar - 1e-6:
            voice.add_rest(beats_per_bar - total)
