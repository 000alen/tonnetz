"""Compact text representation of a Score for LLM editing.

The full Score (every 16th note across 5 voices) explodes the prompt
budget. This module produces a single human- and LLM-readable text
form, one line per bar, that fits a 40-bar string-quartet piece in
roughly 3 KB and round-trips back into a list of edits.

Format
------

    [Section A | Db major | q=66 | expr=TENDER]
    bar 1: solo=Db5(q.) F5(e) Gb5(q) | vl1=Ab4(h.) | vl2=r | vla=F3(h.) | vc=Db2(h) Ab2(q) | harm=DbM | tension=0.20
    bar 2: solo=Ab5(q) Ab5(e) Gb5(e) Eb5(q) | vl1=Ab4(h.) | vl2=r | vla=F3(h.) | vc=Bb2(h) F2(q) | harm=Bbm | tension=0.30

Voice aliases:
    solo  → Solo Violin
    vl1   → Violin I
    vl2   → Violin II
    vla   → Viola
    vc    → Cello

Duration tokens (beats):
    w   = 4.0   whole
    h.  = 3.0   dotted half
    h   = 2.0   half
    q.  = 1.5   dotted quarter
    q   = 1.0   quarter
    e.  = 0.75  dotted eighth
    e   = 0.5   eighth
    s.  = 0.375 dotted sixteenth
    s   = 0.25  sixteenth

A leading ``r`` (alone) for a voice means "rest the whole bar".
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import Dict, List, Optional, Sequence, Tuple
import re

from .pitch import Pitch, PitchClass, Chord
from .score import Bar, Note, Score, Section, Voice


# --------------------------------------------------------------- aliases
VOICE_ALIASES: Dict[str, str] = {
    "solo": "Solo Violin",
    "vl1":  "Violin I",
    "vl2":  "Violin II",
    "vla":  "Viola",
    "vc":   "Cello",
}
# Reverse map (full name → short)
VOICE_SHORT: Dict[str, str] = {v: k for k, v in VOICE_ALIASES.items()}


# --------------------------------------------------------------- durations
# Order matters for greedy formatting (longest first).
_DUR_TABLE: Tuple[Tuple[float, str], ...] = (
    (4.0,   "w"),
    (3.0,   "h."),
    (2.0,   "h"),
    (1.5,   "q."),
    (1.0,   "q"),
    (0.75,  "e."),
    (0.5,   "e"),
    (0.375, "s."),
    (0.25,  "s"),
)
_DUR_LOOKUP: Dict[str, float] = {token: beats for beats, token in _DUR_TABLE}


def _format_duration(beats: float) -> str:
    """Snap a beat duration to its closest token, never empty."""
    eps = 1e-3
    if beats <= eps:
        return "s"
    # exact-ish match first
    for d, token in _DUR_TABLE:
        if abs(beats - d) < eps:
            return token
    # nearest fallback
    nearest = min(_DUR_TABLE, key=lambda dt: abs(dt[0] - beats))
    return nearest[1]


def _parse_duration(token: str) -> float:
    """Parse a duration token. Defaults to a quarter on unknowns."""
    if token in _DUR_LOOKUP:
        return _DUR_LOOKUP[token]
    return 1.0


# --------------------------------------------------------------- pitches
def _format_pitch(p: Pitch) -> str:
    """Format a pitch as e.g. 'Db5', 'F#3'. Prefer flats for flat keys.

    We don't know the key at this scope, so we always use the flat
    spelling when an enharmonic flat exists — works correctly for the
    Db-major piece. Sharps are still legible by humans.
    """
    return p.name(prefer_flat=True)


_PITCH_PATTERN = re.compile(r"^([A-Ga-g][#b]?)(-?\d+)$")


def _parse_pitch(token: str) -> Optional[Pitch]:
    """Parse 'Db5' / 'F#3' / 'C-1' into a Pitch. Returns None on failure."""
    m = _PITCH_PATTERN.match(token)
    if not m:
        return None
    name, octave_str = m.group(1), m.group(2)
    try:
        pc = PitchClass.from_name(name[0].upper() + name[1:])
        return Pitch(pc, int(octave_str))
    except (ValueError, IndexError):
        return None


# --------------------------------------------------------------- harmony
def _bar_harmony_label(bar: Bar) -> str:
    """Identify the prevailing chord of a bar from its inner voices.

    Pools every sounding pitch class in the bar (across all voices,
    across all beats — the harmony rate inside one bar is rarely faster
    than the bar) and names the resulting chord. Falls back to a single
    pitch-class label when only one voice is sounding.
    """
    pcs: set[PitchClass] = set()
    for v in bar.voices.values():
        if not v.notes:
            continue
        for n in v.notes:
            if n.pitch is not None:
                pcs.add(n.pitch.pitch_class)
    if not pcs:
        return "—"
    if len(pcs) == 1:
        only = next(iter(pcs))
        return only.name(prefer_flat=True)
    chord = Chord(frozenset(pcs))
    root = chord.root()
    quality = chord.quality()
    suffix = {
        "major":      "M",
        "minor":      "m",
        "diminished": "°",
        "augmented":  "+",
    }.get(quality, "")
    if suffix == "":
        # Multi-pc but doesn't resolve to a triad — show the bass pitch
        # class as a key cue rather than a useless '?'.
        return root.name(prefer_flat=True)
    return f"{root.name(prefer_flat=True)}{suffix}"


def _bar_tension(section: Section, bar_idx: int) -> float:
    """Cheap tension proxy in [0, 1].

    Uses the bar position inside the section + the section's character so
    the LLM has *something* to react to. Real tension would be computed
    from dissonance + register + dynamics, but the LLM only needs an
    ordering signal, not a precise number.
    """
    n = max(1, len(section.bars))
    phi = bar_idx / max(1, n - 1)
    # Inverted-U around the golden ratio bar.
    GR = 0.618
    base = 1.0 - 2.0 * abs(phi - GR)
    base = max(0.0, base)
    name = section.name.upper()
    if name.startswith("B"):
        base = base * 0.5 + 0.5      # B section pushes tension higher
    elif name.startswith("A_PRIME") or name == "A'":
        base = base * 0.6 + 0.2
    else:                             # A section
        base = base * 0.4 + 0.1
    return round(min(1.0, max(0.0, base)), 2)


# --------------------------------------------------------------- expression label
def _section_expr_label(section: Section, bar_idx: int) -> str:
    """Quick expression hint based on tension bucket — same buckets the
    expression module uses but inlined to avoid a circular import path
    when score_text is consumed by anything that doesn't need expression.
    """
    t = _bar_tension(section, bar_idx)
    if t < 0.2:
        return "TENDER"
    if t < 0.4:
        return "PEACEFUL"
    if t < 0.65:
        return "PASSIONATE"
    if t < 0.85:
        return "ANGUISHED"
    return "TRIUMPHANT"


# --------------------------------------------------------------- format voice
def _format_voice_notes(voice: Voice) -> str:
    """Render a Voice as 'Db5(q.) F5(e)' (or 'r' for an empty/rest bar)."""
    if not voice.notes:
        return "r"
    # If every note is a rest, collapse to single 'r'.
    if all(n.pitch is None for n in voice.notes):
        return "r"
    out: list[str] = []
    for n in voice.notes:
        dur = _format_duration(n.duration)
        if n.pitch is None:
            out.append(f"r({dur})")
        else:
            out.append(f"{_format_pitch(n.pitch)}({dur})")
    return " ".join(out)


# --------------------------------------------------------------- public: serialize
def score_to_text(score: Score) -> str:
    """Serialize the score to the compact one-line-per-bar format."""
    lines: list[str] = []
    global_bar = 0
    for section in score.sections:
        # Section header — key + tempo + first-bar expression hint.
        first_expr = _section_expr_label(section, 0)
        lines.append(
            f"[Section {section.name} | {section.key.root.name(prefer_flat=True)} "
            f"{section.key.mode} | q={section.tempo} | expr={first_expr}]"
        )
        for bar_idx, bar in enumerate(section.bars):
            global_bar += 1
            cells: list[str] = []
            for short, full_name in VOICE_ALIASES.items():
                v = bar.get_voice(full_name)
                if v is None:
                    cells.append(f"{short}=r")
                else:
                    cells.append(f"{short}={_format_voice_notes(v)}")
            cells.append(f"harm={_bar_harmony_label(bar)}")
            cells.append(f"tension={_bar_tension(section, bar_idx):.2f}")
            lines.append(f"bar {global_bar}: " + " | ".join(cells))
        lines.append("")  # blank line between sections
    return "\n".join(lines).rstrip() + "\n"


# --------------------------------------------------------------- public: edits
@dataclass
class Edit:
    """A single bar/voice replacement parsed from the text format."""
    bar_number: int                 # 1-indexed global bar number
    voice: str                      # full instrument name
    notes: List[Note] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "bar_number": self.bar_number,
            "voice": self.voice,
            "notes": [n.to_dict() for n in self.notes],
        }


_NOTE_TOKEN = re.compile(r"^(r|[A-Ga-g][#b]?-?\d+)\(([a-z\.]+)\)$")


def _parse_voice_cell(cell: str) -> Optional[List[Note]]:
    """Parse the right-hand side of a voice cell into a list of Notes."""
    cell = cell.strip()
    if not cell or cell == "r":
        # Treat as a single bar-length rest (caller can resize if needed).
        return [Note(None, 4.0)]
    out: list[Note] = []
    for tok in cell.split():
        m = _NOTE_TOKEN.match(tok)
        if m:
            head, dur_token = m.group(1), m.group(2)
            dur = _parse_duration(dur_token)
            if head == "r":
                out.append(Note(None, dur))
            else:
                p = _parse_pitch(head)
                if p is None:
                    return None
                out.append(Note(p, dur))
            continue
        # Bare 'r' inside the cell = quarter rest.
        if tok == "r":
            out.append(Note(None, 1.0))
            continue
        # Bare pitch (no duration) = quarter note.
        p = _parse_pitch(tok)
        if p is not None:
            out.append(Note(p, 1.0))
            continue
        return None
    return out


_BAR_HEAD = re.compile(r"^bar\s+(\d+)\s*:\s*(.*)$")


def text_to_edits(text: str) -> List[Edit]:
    """Parse the compact text format into a list of Edit objects.

    Section headers are ignored — they are informational only. Each bar
    line yields one Edit per voice that has explicit content.
    Lines that fail to parse are skipped silently rather than raising,
    so an LLM that tweaks part of the text but garbles a token elsewhere
    can still produce *some* valid edits.
    """
    edits: list[Edit] = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("[") or line.startswith("#"):
            continue
        m = _BAR_HEAD.match(line)
        if not m:
            continue
        bar_no = int(m.group(1))
        body = m.group(2)
        for cell in body.split("|"):
            cell = cell.strip()
            if "=" not in cell:
                continue
            key, val = cell.split("=", 1)
            key = key.strip().lower()
            val = val.strip()
            if key not in VOICE_ALIASES:
                # harm= / tension= / unknown — informational, skip.
                continue
            notes = _parse_voice_cell(val)
            if notes is None:
                continue
            edits.append(Edit(bar_number=bar_no, voice=VOICE_ALIASES[key], notes=notes))
    return edits


# --------------------------------------------------------------- helpers
def find_bar(score: Score, global_bar: int) -> Optional[Tuple[Section, Bar]]:
    """Map a 1-based global bar number to (section, bar). None on miss."""
    cursor = 0
    for section in score.sections:
        n = len(section.bars)
        if global_bar <= cursor + n:
            return section, section.bars[global_bar - cursor - 1]
        cursor += n
    return None


def resolve_voice_name(name: str) -> str:
    """Accept short alias or full name; return the full instrument name."""
    if name in VOICE_ALIASES:
        return VOICE_ALIASES[name]
    return name


def apply_edits(score: Score, edits: Sequence[Edit]) -> int:
    """Replace the listed (bar, voice) cells in the score. Returns count
    of successfully applied edits.
    """
    applied = 0
    beats_per_bar = float(score.time_signature[0])
    for e in edits:
        loc = find_bar(score, e.bar_number)
        if loc is None:
            continue
        section, bar = loc
        bp = section.time_signature[0] * (4.0 / section.time_signature[1])
        # Trim or pad the new note list to the bar length so durations stay
        # well-formed; if the LLM gave one bar-length rest, normalise it.
        notes = list(e.notes)
        if len(notes) == 1 and notes[0].pitch is None:
            notes = [Note(None, bp)]
        else:
            total = sum(n.duration for n in notes)
            if total > bp + 1e-3:
                # Trim from the end until we fit.
                while notes and total > bp + 1e-3:
                    last = notes.pop()
                    total -= last.duration
                if total < bp - 1e-3:
                    notes.append(Note(None, bp - total))
            elif total < bp - 1e-3:
                notes.append(Note(None, bp - total))
        v = bar.add_voice(e.voice)
        # Preserve dynamics/articulations — only replace notes.
        v.notes = notes
        applied += 1
    return applied
