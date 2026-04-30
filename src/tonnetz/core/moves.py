"""Compositional moves — high-level musical operations the LLM can name.

The LLM-as-editor doesn't write notes directly: it chooses a *move*
("delay this resolution", "intensify the climax", "fragment that
motif"), names the bar/voice/parameters, and we apply it. Each move
reads the current notes, applies a transformation grounded in existing
theory modules (cadences, NCTs, scales), and writes back to the score.

Every move:
  * takes a global bar number (1-indexed across all sections),
  * a voice short alias OR full instrument name,
  * optional parameters,
  * returns a string description of what happened (or empty if it
    couldn't apply, e.g. the bar/voice didn't exist).

Moves are best-effort and SAFE: a move that would produce an
out-of-range note, parallel 5ths/8ves with the bass, or a bar of the
wrong total length is rolled back so the score never enters an
invalid state.

Public entry point: ``apply_move(score, name, **params) -> str``.
"""

from __future__ import annotations
from copy import deepcopy
from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from .pitch import Chord, Pitch, PitchClass, Voicing
from .scales import Scale
from .score import Bar, DynamicMark, Note, Score, Section, Voice
from .score_text import VOICE_ALIASES, find_bar, resolve_voice_name
from . import counterpoint as cpt


# --------------------------------------------------------------- ranges
# Mirror of art_composer's invariants. Solo violin extends to C7.
VOICE_RANGES: Dict[str, Tuple[int, int]] = {
    "Cello":       (36, 60),   # C2 - C4
    "Viola":       (48, 76),   # C3 - E5
    "Violin II":   (55, 84),   # G3 - C6
    "Violin I":    (60, 91),   # C4 - G6
    "Solo Violin": (60, 96),   # C4 - C7
}


# --------------------------------------------------------------- helpers
def _get_voice(score: Score, bar_no: int, voice: str) -> Optional[Tuple[Section, Bar, Voice, str]]:
    """Resolve (section, bar, voice, full_voice_name) or None."""
    full = resolve_voice_name(voice)
    loc = find_bar(score, bar_no)
    if loc is None:
        return None
    section, bar = loc
    v = bar.get_voice(full)
    if v is None:
        # A real voice that hasn't sounded in this bar — give it a rest
        # placeholder so transforms that need to write something can.
        bp = section.time_signature[0] * (4.0 / section.time_signature[1])
        v = bar.add_voice(full)
        v.notes = [Note(None, bp)]
    return section, bar, v, full


def _bar_beats(section: Section) -> float:
    return section.time_signature[0] * (4.0 / section.time_signature[1])


def _voice_total_duration(notes: List[Note]) -> float:
    return sum(n.duration for n in notes)


def _normalise_total(notes: List[Note], target_beats: float) -> List[Note]:
    """Trim/pad notes so they sum to ``target_beats``."""
    eps = 1e-3
    total = _voice_total_duration(notes)
    if total > target_beats + eps:
        out = []
        used = 0.0
        for n in notes:
            if used + n.duration > target_beats - eps:
                if target_beats - used > eps:
                    out.append(Note(n.pitch, target_beats - used))
                break
            out.append(n)
            used += n.duration
        return out
    if total < target_beats - eps:
        return notes + [Note(None, target_beats - total)]
    return notes


def _scale_for_section(section: Section) -> Scale:
    mode = section.key.mode
    if mode in ("minor", "natural_minor", "aeolian"):
        return Scale.natural_minor(section.key.root)
    if mode == "harmonic_minor":
        return Scale.from_mode(section.key.root, "harmonic_minor")
    if mode == "melodic_minor":
        return Scale.melodic_minor(section.key.root) if hasattr(Scale, "melodic_minor") \
            else Scale.from_mode(section.key.root, "melodic_minor")
    return Scale.from_mode(section.key.root, mode if mode else "major")


def _within_range(pitch: Pitch, voice_full: str) -> bool:
    lo, hi = VOICE_RANGES.get(voice_full, (12, 108))
    return lo <= pitch.midi_number() <= hi


def _validate_voice(notes: List[Note], voice_full: str) -> bool:
    for n in notes:
        if n.pitch is None:
            continue
        if not _within_range(n.pitch, voice_full):
            return False
    return True


def _validate_against_bass(score: Score, bar_no: int, voice_full: str,
                           new_notes: List[Note]) -> bool:
    """No parallel 5ths/8ves between this voice's first sounding pitch and
    the cello's first sounding pitch in this bar AND the previous bar.
    We don't try to validate every internal step — only barline-to-barline,
    which is what the existing counterpoint repair does in ArtComposer.
    """
    if voice_full == "Cello":
        return True
    cur_loc = find_bar(score, bar_no)
    prev_loc = find_bar(score, bar_no - 1) if bar_no > 1 else None
    if cur_loc is None or prev_loc is None:
        return True

    def _first_pitch(bar: Bar, name: str) -> Optional[Pitch]:
        v = bar.get_voice(name)
        if not v or not v.notes:
            return None
        for n in v.notes:
            if n.pitch is not None:
                return n.pitch
        return None

    cur_section, cur_bar = cur_loc
    prev_section, prev_bar = prev_loc

    cur_bass_pitch = _first_pitch(cur_bar, "Cello")
    prev_bass_pitch = _first_pitch(prev_bar, "Cello")
    if cur_bass_pitch is None or prev_bass_pitch is None:
        return True

    cur_voice_pitch: Optional[Pitch] = None
    for n in new_notes:
        if n.pitch is not None:
            cur_voice_pitch = n.pitch
            break
    prev_voice_pitch = _first_pitch(prev_bar, voice_full)
    if cur_voice_pitch is None or prev_voice_pitch is None:
        return True

    voicing_prev = Voicing((prev_bass_pitch, prev_voice_pitch))
    voicing_cur = Voicing((cur_bass_pitch, cur_voice_pitch))
    issues = cpt.check_voicing_pair(voicing_prev, voicing_cur)
    for v in issues:
        if "parallel" in v.rule:
            return False
    return True


def _safe_replace(score: Score, bar_no: int, voice_full: str,
                  new_notes: List[Note], section: Section) -> bool:
    """Validate then commit a voice replacement. Returns True on success."""
    notes = _normalise_total(new_notes, _bar_beats(section))
    if not _validate_voice(notes, voice_full):
        return False
    # Try the new notes in place; revert if a parallel pops up against bass.
    if not _validate_against_bass(score, bar_no, voice_full, notes):
        return False
    bar = find_bar(score, bar_no)[1]
    v = bar.add_voice(voice_full)
    v.notes = notes
    return True


def _add_attachment(notes: List[Note], idx: int, token: str) -> None:
    if 0 <= idx < len(notes):
        notes[idx].attachments.append(token)


def _set_dynamic(voice: Voice, beat: float, marking: str) -> None:
    voice.dynamics = [d for d in voice.dynamics if abs(d.beat_offset - beat) > 1e-3]
    voice.dynamics.append(DynamicMark(beat, marking))


# ============================================================================
# MOVES
# ============================================================================
def delay_resolution(score: Score, bar: int, voice: str, beats: float = 1.0) -> str:
    """Push the resolution note later by ``beats`` beats, filling the gap
    with a held suspension of the previous pitch (an aural promise that
    *something* will arrive but not yet).
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    notes = list(v.notes)
    if len(notes) < 2:
        return ""
    bp = _bar_beats(section)

    # The "resolution" is the LAST sounding note in the bar — the cadence
    # tone. We delay it by stealing ``beats`` from its predecessor and
    # *holding* the predecessor pitch over that gap.
    last_idx = len(notes) - 1
    last = notes[last_idx]
    if last.pitch is None or last.duration <= beats + 1e-3:
        return ""
    prev = notes[last_idx - 1]
    if prev.pitch is None:
        return ""

    held = Note(prev.pitch, beats, tie=False, attachments=["~"] if False else [])
    new_last = Note(last.pitch, last.duration - beats, ornament=last.ornament,
                    attachments=list(last.attachments))
    new_notes = notes[:last_idx] + [held, new_last]
    if not _safe_replace(score, bar, full, new_notes, section):
        return ""
    return (f"delay_resolution(bar={bar}, voice='{full}', beats={beats}): "
            f"held {prev.pitch.name(prefer_flat=True)} for {beats}b before "
            f"resolving to {last.pitch.name(prefer_flat=True)}")


def intensify_climax(score: Score, bar: int, voice: str) -> str:
    """Raise the highest note in the bar by a third, mark ff, attach an
    accent. Used at the structural peak.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    notes = list(v.notes)
    pitched = [(i, n) for i, n in enumerate(notes) if n.pitch is not None]
    if not pitched:
        return ""
    peak_idx, peak = max(pitched, key=lambda kv: kv[1].pitch.midi_number())
    raised = peak.pitch + 4   # major 3rd up
    if not _within_range(raised, full):
        raised = peak.pitch + 3   # minor 3rd
        if not _within_range(raised, full):
            return ""
    new_peak = Note(raised, peak.duration, ornament=peak.ornament,
                    attachments=list(peak.attachments) + ["->", r"\sfz"])
    new_notes = notes[:peak_idx] + [new_peak] + notes[peak_idx + 1:]
    if not _safe_replace(score, bar, full, new_notes, section):
        return ""
    _set_dynamic(v, 0.0, "ff")
    return (f"intensify_climax(bar={bar}, voice='{full}'): peak raised to "
            f"{raised.name(prefer_flat=True)}, marked ff sfz")


def create_anticipation(score: Score, bar: int, voice: str) -> str:
    """Insert a short rest before the bar's most important note and add a
    crescendo hairpin. The silence-then-arrival amplifies importance.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    notes = list(v.notes)
    if not notes:
        return ""
    # Pick the longest sounding note as "important".
    pitched = [(i, n) for i, n in enumerate(notes) if n.pitch is not None]
    if not pitched:
        return ""
    target_idx, target = max(pitched, key=lambda kv: kv[1].duration)
    # Steal up to half the target's duration for a leading rest, capped at 0.5b.
    silence = min(0.5, target.duration / 2.0)
    if silence < 0.125:
        return ""
    new_target = Note(target.pitch, target.duration - silence,
                      ornament=target.ornament,
                      attachments=list(target.attachments))
    rest = Note(None, silence)
    new_notes = notes[:target_idx] + [rest, new_target] + notes[target_idx + 1:]
    if not _safe_replace(score, bar, full, new_notes, section):
        return ""
    _set_dynamic(v, 0.0, "crescendo")
    return (f"create_anticipation(bar={bar}, voice='{full}'): inserted "
            f"{silence}b silence before {target.pitch.name(prefer_flat=True)}, "
            f"crescendo into it")


def soften_arrival(score: Score, bar: int, voice: str) -> str:
    """Replace a strong cadence (V→I) with a deceptive one (V→vi).

    Operates at the section level: looks at the LAST bar of the section
    containing this bar and rewrites the inner voices' final chord
    from tonic to submediant. ``voice`` is informational only.
    """
    loc = find_bar(score, bar)
    if loc is None:
        return ""
    section, _ = loc
    if not section.bars:
        return ""
    final_bar = section.bars[-1]
    key_root = section.key.root
    mode = section.key.mode
    # vi in major = minor on scale degree 6; in minor = major on degree ♭6.
    if mode in ("minor", "natural_minor", "aeolian"):
        vi_root = key_root.transpose(8)
        vi = Chord.major(vi_root)
    else:
        vi_root = key_root.transpose(9)
        vi = Chord.minor(vi_root)

    # Replace the final beat of each inner voice with a vi-chord tone in
    # the same register. We don't touch the solo melody or rhythm.
    bp = _bar_beats(section)
    inner = ["Violin I", "Violin II", "Viola", "Cello"]
    changed = 0
    for instr in inner:
        v = final_bar.get_voice(instr)
        if not v or not v.notes:
            continue
        # Find a vi-chord pitch close to the voice's current top pitch.
        last_pitched = next((n for n in reversed(v.notes) if n.pitch is not None), None)
        if last_pitched is None:
            continue
        cand_pitches: list[Pitch] = []
        for pc in vi.pitch_classes:
            for octv in range(1, 7):
                cand = Pitch(pc, octv)
                if _within_range(cand, instr):
                    cand_pitches.append(cand)
        if not cand_pitches:
            continue
        target = min(cand_pitches,
                     key=lambda p: abs(p.midi_number() - last_pitched.pitch.midi_number()))
        # Replace the last note's pitch in place.
        new_notes = list(v.notes)
        # Mutate the trailing pitched note.
        for i in range(len(new_notes) - 1, -1, -1):
            if new_notes[i].pitch is not None:
                old = new_notes[i]
                new_notes[i] = Note(target, old.duration, ornament=old.ornament,
                                    attachments=list(old.attachments))
                break
        # Find global bar index of the final bar to validate it.
        # final_bar.number is per-section; we need its global number.
        idx_in_section = section.bars.index(final_bar)
        # Compute global bar number.
        global_bar = 0
        for s in score.sections:
            if s is section:
                global_bar += idx_in_section + 1
                break
            global_bar += len(s.bars)
        if _safe_replace(score, global_bar, instr, new_notes, section):
            changed += 1
    if changed == 0:
        return ""
    return (f"soften_arrival(bar={bar}, voice='{voice}'): final cadence in "
            f"section '{section.name}' redirected V→vi (deceptive), "
            f"{changed} voices rewritten")


def echo_phrase(score: Score, source_bars: Tuple[int, int], target_bar: int,
                target_voice: str, transform: str = "invert") -> str:
    """Copy a phrase from one location to another voice, optionally
    transposed/inverted.

    ``source_bars`` is a (start, end) inclusive global range.
    ``transform`` ∈ {'invert', 'octave_down', 'octave_up', 'identity'}.
    The source voice is always Solo Violin (the lead).
    """
    if not isinstance(source_bars, (list, tuple)) or len(source_bars) != 2:
        return ""
    src_start, src_end = int(source_bars[0]), int(source_bars[1])
    if src_end < src_start:
        return ""
    target_full = resolve_voice_name(target_voice)

    # Collect the source phrase from the solo voice.
    src_notes: list[Note] = []
    src_first_pitch: Optional[Pitch] = None
    for b in range(src_start, src_end + 1):
        loc = find_bar(score, b)
        if loc is None:
            continue
        v = loc[1].get_voice("Solo Violin")
        if not v:
            continue
        for n in v.notes:
            if n.pitch is not None and src_first_pitch is None:
                src_first_pitch = n.pitch
            src_notes.append(Note(n.pitch, n.duration))
    if not src_notes or src_first_pitch is None:
        return ""

    # Apply transform.
    def _xform(p: Optional[Pitch]) -> Optional[Pitch]:
        if p is None:
            return None
        if transform == "invert":
            delta = p.midi_number() - src_first_pitch.midi_number()
            inverted_midi = src_first_pitch.midi_number() - delta
            return _midi_to_pitch(inverted_midi)
        if transform == "octave_down":
            return p + (-12)
        if transform == "octave_up":
            return p + 12
        return p

    transformed = [Note(_xform(n.pitch), n.duration) for n in src_notes]

    # Clip to target range — drop or octave-shift each note as needed.
    lo, hi = VOICE_RANGES.get(target_full, (12, 108))
    fitted: list[Note] = []
    for n in transformed:
        if n.pitch is None:
            fitted.append(n)
            continue
        m = n.pitch.midi_number()
        while m < lo:
            m += 12
        while m > hi:
            m -= 12
        if not (lo <= m <= hi):
            fitted.append(Note(None, n.duration))
            continue
        fitted.append(Note(_midi_to_pitch(m), n.duration))

    # Spread the phrase across consecutive bars starting at target_bar.
    # We overflow into successive bars one at a time.
    span = src_end - src_start + 1
    written = 0
    cursor = 0
    for offset in range(span):
        loc = find_bar(score, target_bar + offset)
        if loc is None:
            break
        sect, bar_obj = loc
        bp = _bar_beats(sect)
        bar_notes: list[Note] = []
        used = 0.0
        while cursor < len(fitted) and used + fitted[cursor].duration <= bp + 1e-3:
            bar_notes.append(fitted[cursor])
            used += fitted[cursor].duration
            cursor += 1
        if not bar_notes:
            continue
        if used < bp - 1e-3:
            bar_notes.append(Note(None, bp - used))
        if _safe_replace(score, target_bar + offset, target_full, bar_notes, sect):
            written += 1
    if written == 0:
        return ""
    return (f"echo_phrase(source={src_start}-{src_end}, target_bar={target_bar}, "
            f"voice='{target_full}', transform='{transform}'): wrote {written} bars")


def fragment_motif(score: Score, bar: int, voice: str, keep_beats: float = 2.0) -> str:
    """Truncate the bar's content to ``keep_beats`` beats, rest the rest.

    Fragmenting a known motif is one of music's strongest signals of
    "unfinished" — the listener supplies what's missing.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    bp = _bar_beats(section)
    keep = max(0.25, min(keep_beats, bp - 0.25))
    notes = list(v.notes)
    out: list[Note] = []
    used = 0.0
    for n in notes:
        if used + n.duration <= keep + 1e-3:
            out.append(n)
            used += n.duration
        elif used < keep - 1e-3:
            out.append(Note(n.pitch, keep - used, ornament=n.ornament))
            used = keep
            break
        else:
            break
    if used < bp:
        out.append(Note(None, bp - used))
    if not _safe_replace(score, bar, full, out, section):
        return ""
    return (f"fragment_motif(bar={bar}, voice='{full}', keep_beats={keep}): "
            f"truncated and rested the remainder")


def stretch_phrase(score: Score, bar_range: Tuple[int, int], voice: str,
                   factor: float = 1.5) -> str:
    """Augment the durations in a bar range by ``factor``.

    The total length grows by ``factor``, so we redistribute notes across
    the same number of bars by clipping any overflow into later bars
    until the source is exhausted. Anything past the range edge is
    dropped (musically: the phrase relaxes, taking longer to say less).
    """
    if not isinstance(bar_range, (list, tuple)) or len(bar_range) != 2:
        return ""
    start, end = int(bar_range[0]), int(bar_range[1])
    if end < start or factor <= 0:
        return ""
    full = resolve_voice_name(voice)

    # Gather all original notes across the range for this voice.
    pooled: list[Note] = []
    section_for_bar: Dict[int, Section] = {}
    for b in range(start, end + 1):
        loc = find_bar(score, b)
        if loc is None:
            return ""
        sect, bar_obj = loc
        section_for_bar[b] = sect
        v = bar_obj.get_voice(full)
        if v and v.notes:
            for n in v.notes:
                pooled.append(Note(n.pitch, n.duration * factor,
                                   ornament=n.ornament,
                                   attachments=list(n.attachments)))
    if not pooled:
        return ""

    # Distribute pooled notes across the same range.
    cursor = 0
    written = 0
    for b in range(start, end + 1):
        sect = section_for_bar[b]
        bp = _bar_beats(sect)
        bar_notes: list[Note] = []
        used = 0.0
        while cursor < len(pooled):
            n = pooled[cursor]
            remaining = bp - used
            if remaining <= 1e-3:
                break
            if n.duration <= remaining + 1e-3:
                bar_notes.append(n)
                used += n.duration
                cursor += 1
            else:
                # Split: take what fits.
                head = Note(n.pitch, remaining, ornament=n.ornament,
                            attachments=list(n.attachments), tie=True)
                bar_notes.append(head)
                pooled[cursor] = Note(n.pitch, n.duration - remaining)
                used = bp
                break
        if used < bp - 1e-3:
            bar_notes.append(Note(None, bp - used))
        if _safe_replace(score, b, full, bar_notes, sect):
            written += 1
    return (f"stretch_phrase(bars={start}-{end}, voice='{full}', "
            f"factor={factor}): augmented across {written} bars")


def add_silence(score: Score, bar: int, voice: str) -> str:
    """Replace the entire bar of this voice with a rest. Silence is
    powerful — sometimes the most musical move is to remove notes.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    bp = _bar_beats(section)
    if _safe_replace(score, bar, full, [Note(None, bp)], section):
        return f"add_silence(bar={bar}, voice='{full}'): bar replaced with full rest"
    return ""


def chromatic_color(score: Score, bar: int, voice: str) -> str:
    """Insert a chromatic passing tone between two scalar steps.

    Looks for adjacent notes a whole step (2 semitones) apart and slips
    the half-step pitch between them, halving each one's duration.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    notes = list(v.notes)
    for i in range(len(notes) - 1):
        a, b = notes[i], notes[i + 1]
        if a.pitch is None or b.pitch is None:
            continue
        diff = b.pitch.midi_number() - a.pitch.midi_number()
        if abs(diff) != 2:
            continue
        if a.duration < 0.5:
            continue
        chrom_midi = a.pitch.midi_number() + (1 if diff > 0 else -1)
        chrom = _midi_to_pitch(chrom_midi)
        if not _within_range(chrom, full):
            continue
        half = a.duration / 2.0
        new_a = Note(a.pitch, half, ornament=a.ornament, attachments=list(a.attachments))
        new_chrom = Note(chrom, half)
        new_notes = notes[:i] + [new_a, new_chrom] + notes[i + 1:]
        if _safe_replace(score, bar, full, new_notes, section):
            return (f"chromatic_color(bar={bar}, voice='{full}'): inserted "
                    f"{chrom.name(prefer_flat=True)} between "
                    f"{a.pitch.name(prefer_flat=True)} and "
                    f"{b.pitch.name(prefer_flat=True)}")
    return ""


def widen_leap(score: Score, bar: int, voice: str, beat: float = 0.0,
               semitones: int = 2) -> str:
    """Widen the interval at ``beat`` by ``semitones`` (always upward).

    Finds the note that *starts* at or after ``beat`` and shifts it up
    by ``semitones``. If that puts it out of range, tries downward
    instead. Increases the gap between it and its predecessor for an
    extra emotional reach.
    """
    info = _get_voice(score, bar, voice)
    if info is None:
        return ""
    section, bar_obj, v, full = info
    notes = list(v.notes)
    cursor = 0.0
    target_idx = -1
    for i, n in enumerate(notes):
        if cursor >= beat - 1e-3 and n.pitch is not None:
            target_idx = i
            break
        cursor += n.duration
    if target_idx < 0:
        return ""
    target = notes[target_idx]
    candidates_midi = [target.pitch.midi_number() + semitones,
                       target.pitch.midi_number() - semitones]
    for new_midi in candidates_midi:
        new_pitch = _midi_to_pitch(new_midi)
        if not _within_range(new_pitch, full):
            continue
        new_notes = list(notes)
        new_notes[target_idx] = Note(new_pitch, target.duration,
                                     ornament=target.ornament,
                                     attachments=list(target.attachments))
        if _safe_replace(score, bar, full, new_notes, section):
            return (f"widen_leap(bar={bar}, voice='{full}', beat={beat}, "
                    f"semitones={semitones}): {target.pitch.name(prefer_flat=True)} → "
                    f"{new_pitch.name(prefer_flat=True)}")
    return ""


# --------------------------------------------------------------- midi → pitch
def _midi_to_pitch(midi: int) -> Pitch:
    pc = PitchClass(midi % 12)
    octv = (midi // 12) - 1
    return Pitch(pc, octv)


# ============================================================================
# DISPATCH
# ============================================================================
MOVES: Dict[str, Callable[..., str]] = {
    "delay_resolution":    delay_resolution,
    "intensify_climax":    intensify_climax,
    "create_anticipation": create_anticipation,
    "soften_arrival":      soften_arrival,
    "echo_phrase":         echo_phrase,
    "fragment_motif":      fragment_motif,
    "stretch_phrase":      stretch_phrase,
    "add_silence":         add_silence,
    "chromatic_color":     chromatic_color,
    "widen_leap":          widen_leap,
}


def apply_move(score: Score, name: str, **params: Any) -> str:
    """Dispatch a named move with kwargs. Returns description or "".

    Unknown move names return an empty string. Errors during the move
    (range issues, malformed params) also return "" — the editor loop
    treats both as "skipped" without raising.
    """
    fn = MOVES.get(name)
    if fn is None:
        return ""
    try:
        return fn(score, **params) or ""
    except (TypeError, ValueError, KeyError):
        return ""
