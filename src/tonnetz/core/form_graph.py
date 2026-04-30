"""Musical forms expressed as harmonic plans on directed graphs.

Each `FormPlan` is an ordered sequence of `FormBlock`s: a key area + tonal
goal, a chord progression (Roman-numeral level), bar count, and a character
tag. Section lengths follow golden-ratio proportions where appropriate.

This module is concerned only with high-level plans. Materialisation into
actual notes happens elsewhere (SymphonyComposer / generators).
"""

from __future__ import annotations
from dataclasses import dataclass, field
from typing import List, Sequence

import networkx as nx

from .pitch import PitchClass, Chord
from .tonnetz import Tonnetz


PHI = (1 + 5 ** 0.5) / 2  # golden ratio ≈ 1.6180339887


@dataclass(frozen=True)
class FormBlock:
    """One coherent stretch of music inside a movement."""
    name: str
    bars: int
    key: PitchClass
    mode: str                          # "major" | "minor"
    chords: tuple[Chord, ...]          # chord plan (one per harmonic step)
    character: str = "lyrical"
    dynamic_range: tuple[str, str] = ("p", "f")

    def __str__(self) -> str:
        return f"{self.name} ({self.bars} bars, {self.key.name()} {self.mode})"


@dataclass
class FormPlan:
    """A complete movement/work: ordered FormBlocks + the underlying graph."""
    name: str
    blocks: List[FormBlock] = field(default_factory=list)
    graph: nx.DiGraph = field(default_factory=nx.DiGraph)

    def add(self, block: FormBlock, *, after: FormBlock | None = None) -> None:
        self.blocks.append(block)
        self.graph.add_node(block)
        if after is not None:
            self.graph.add_edge(after, block)

    def total_bars(self) -> int:
        return sum(b.bars for b in self.blocks)

    def in_order(self) -> List[FormBlock]:
        return list(self.blocks)


# ---------------------------------------------------------------------- helpers
def _golden_split(total: int, parts: int) -> List[int]:
    """Split `total` bars into `parts` chunks weighted by powers of 1/phi.

    Guarantees: len == parts, sum == total, every entry >= 2 when feasible.
    """
    if parts <= 0:
        return []
    if total < 2 * parts:
        # Too small for floor of 2 each — fall back to as-even-as-possible.
        base = total // parts
        out = [base] * parts
        out[-1] += total - base * parts
        return out
    weights = [PHI ** -i for i in range(parts)]
    s = sum(weights)
    raw = [w / s * total for w in weights]
    out = [max(2, int(round(x))) for x in raw]
    diff = total - sum(out)
    if diff > 0:
        # Hand surplus to the largest entry so weighting stays sensible.
        idx = max(range(parts), key=lambda i: out[i])
        out[idx] += diff
    elif diff < 0:
        # Reclaim from the largest entries until balance is restored,
        # never letting any entry drop below 2.
        deficit = -diff
        while deficit > 0:
            idx = max(range(parts), key=lambda i: out[i])
            available = out[idx] - 2
            if available <= 0:
                break  # cannot reclaim further
            take = min(available, deficit)
            out[idx] -= take
            deficit -= take
        if deficit > 0:
            # Floors prevented full balance; absorb remainder in the largest.
            idx = max(range(parts), key=lambda i: out[i])
            out[idx] -= deficit
    return out


def _diatonic_triad(key: PitchClass, mode: str, degree: int) -> Chord:
    """Return the diatonic triad on `degree` of `key`+`mode`."""
    if mode == "minor":
        scale = [0, 2, 3, 5, 7, 8, 10]
        # natural minor qualities: i, ii°, III, iv, v, VI, VII
        qualities = ["minor", "diminished", "major", "minor", "minor", "major", "major"]
    else:
        scale = [0, 2, 4, 5, 7, 9, 11]
        qualities = ["major", "minor", "minor", "major", "major", "minor", "diminished"]
    deg = (degree - 1) % 7
    root = key.transpose(scale[deg])
    q = qualities[deg]
    if q == "major":
        return Chord.major(root)
    if q == "minor":
        return Chord.minor(root)
    return Chord.diminished(root)


def _tonnetz_walk_chords(start: Chord, n: int, seed: int = 0) -> tuple[Chord, ...]:
    """Pure-math chord plan via P/R/L cycles on the Tonnetz."""
    tonnetz = Tonnetz()
    ops_cycle = ["P", "L", "R", "L", "P", "R"]
    chords = [start]
    current = start
    for i in range(n - 1):
        op = ops_cycle[(i + seed) % len(ops_cycle)]
        try:
            if op == "P":
                current = tonnetz.parallel(current)
            elif op == "L":
                current = tonnetz.leading_tone(current)
            else:
                current = tonnetz.relative(current)
        except ValueError:
            current = start
        chords.append(current)
    return tuple(chords)


# ------------------------------------------------------------------ form factories
class FormGraph:
    """Factory for high-level harmonic plans."""

    @staticmethod
    def sonata(key: PitchClass, mode: str = "minor", total_bars: int = 96) -> FormPlan:
        """Sonata: exposition (I→V) → development (Tonnetz walk) → recap (I→I)."""
        plan = FormPlan(name="sonata")
        # Golden split: exposition longer, development medium, recap longer too
        # but we honour 3-part golden by using [phi^-0, phi^-1, phi^-1] manually.
        a, b, c = _golden_split(total_bars, 3)
        # Adjust so recap == exposition for symmetry.
        avg = (a + c) // 2
        a = c = avg
        b = total_bars - a - c
        if b < 4:
            b = 4
            a = c = (total_bars - b) // 2

        dom = key.transpose(7)
        exposition = FormBlock(
            name="exposition",
            bars=a,
            key=key,
            mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 4),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(dom, mode, 1),
            ),
            character="lyrical",
            dynamic_range=("mp", "f"),
        )
        # Development: Tonnetz walk starting from V chord
        dev_start = _diatonic_triad(dom, mode, 1)
        dev_chords = _tonnetz_walk_chords(dev_start, n=6)
        development = FormBlock(
            name="development",
            bars=b,
            key=dom,
            mode=mode,
            chords=dev_chords,
            character="dramatic",
            dynamic_range=("p", "ff"),
        )
        recap = FormBlock(
            name="recapitulation",
            bars=c,
            key=key,
            mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 4),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(key, mode, 1),
            ),
            character="resolved",
            dynamic_range=("mp", "f"),
        )
        plan.add(exposition)
        plan.add(development, after=exposition)
        plan.add(recap, after=development)
        return plan

    @staticmethod
    def rondo(key: PitchClass, mode: str = "major", total_bars: int = 80) -> FormPlan:
        """Rondo: A B A C A. Refrain + two episodes."""
        plan = FormPlan(name="rondo")
        # A B A C A → 5 sections. A refrains a bit shorter than episodes for variety.
        # Use golden split into 5; weight A sections together.
        chunks = _golden_split(total_bars, 5)
        labels = ["A", "B", "A'", "C", "A''"]
        keys = [key, key.transpose(7), key, key.transpose(-3), key]
        modes = [mode, mode, mode, "minor" if mode == "major" else "major", mode]
        characters = ["lyrical", "playful", "lyrical", "dramatic", "lyrical"]

        prev: FormBlock | None = None
        for label, bars, k, m, ch in zip(labels, chunks, keys, modes, characters):
            block = FormBlock(
                name=label,
                bars=bars,
                key=k,
                mode=m,
                chords=(
                    _diatonic_triad(k, m, 1),
                    _diatonic_triad(k, m, 4),
                    _diatonic_triad(k, m, 5),
                    _diatonic_triad(k, m, 1),
                ),
                character=ch,
            )
            plan.add(block, after=prev)
            prev = block
        return plan

    @staticmethod
    def variations(
        key: PitchClass,
        mode: str = "major",
        n_variations: int = 4,
        theme_bars: int = 16,
    ) -> FormPlan:
        """Theme + N variations.

        Each variation shares the harmonic skeleton of the theme but with
        progressively richer extensions and (optionally) a key shift.
        """
        plan = FormPlan(name="theme_and_variations")

        skeleton = (
            _diatonic_triad(key, mode, 1),
            _diatonic_triad(key, mode, 6 if mode == "major" else 6),
            _diatonic_triad(key, mode, 4),
            _diatonic_triad(key, mode, 5),
            _diatonic_triad(key, mode, 1),
        )

        theme = FormBlock(
            name="theme",
            bars=theme_bars,
            key=key,
            mode=mode,
            chords=skeleton,
            character="lyrical",
        )
        plan.add(theme)
        prev = theme

        characters = ["ornamental", "rhythmic", "harmonic", "dramatic", "lyrical"]
        for i in range(n_variations):
            var_key = key if i % 2 == 0 else key.transpose(-3)
            var_mode = mode if i != 1 else ("minor" if mode == "major" else "major")
            block = FormBlock(
                name=f"var{i + 1}",
                bars=theme_bars,
                key=var_key,
                mode=var_mode,
                chords=skeleton,
                character=characters[i % len(characters)],
            )
            plan.add(block, after=prev)
            prev = block
        return plan

    # ------------------------------------------------------------------
    # Large-form support
    # ------------------------------------------------------------------
    @staticmethod
    def development_section(
        motif_chords: tuple[Chord, ...],
        key: PitchClass,
        mode: str = "minor",
        bars: int = 32,
    ) -> FormBlock:
        """A development passage that puts the exposition's material through
        fragmentation, stretto, modulation, and a false recapitulation.

        The block's ``chords`` field is a chord plan that walks through 3-4
        related keys via Tonnetz operations; the actual fragmentation/stretto
        decisions are taken downstream by the composer that materialises
        the block. The character tag carries the development directives.
        """
        seed = motif_chords[0] if motif_chords else _diatonic_triad(key, mode, 1)
        # Walk through 4 related keys: i, iv (or IV), VI (or vi), V.
        if mode == "minor":
            key_path = [key, key.transpose(5), key.transpose(8), key.transpose(7)]
        else:
            key_path = [key, key.transpose(5), key.transpose(9), key.transpose(7)]
        chord_plan: list[Chord] = []
        for k_idx, k in enumerate(key_path):
            chord_plan.append(_diatonic_triad(k, mode, 1))
            chord_plan.append(_diatonic_triad(k, mode, 4))
            chord_plan.append(_diatonic_triad(k, mode, 5))
        # Add a false-recap leading chord (the 'wrong key' tonic).
        chord_plan.append(_diatonic_triad(key.transpose(5), mode, 1))
        chord_plan.append(_diatonic_triad(key, mode, 5))  # back to home V

        return FormBlock(
            name="development",
            bars=bars,
            key=key,
            mode=mode,
            chords=tuple(chord_plan),
            character="developmental,fragmentation,stretto,modulation,false_recap",
            dynamic_range=("p", "ff"),
        )

    @staticmethod
    def transition_passage(
        from_key: PitchClass,
        from_mode: str,
        to_key: PitchClass,
        to_mode: str,
        bars: int = 4,
    ) -> FormBlock:
        """A short connective passage — scale runs / sequences linking sections.

        Holds the V of the destination key for most of the bars so the
        next section enters with maximum tonic gravity, with a step-down
        approach in the bass.
        """
        v_dest = to_key.transpose(7)
        return FormBlock(
            name="transition",
            bars=max(2, bars),
            key=to_key,
            mode=to_mode,
            chords=(
                _diatonic_triad(from_key, from_mode, 1),
                _diatonic_triad(from_key, from_mode, 4),
                _diatonic_triad(v_dest, "major", 1),  # secondary dominant of dest
                _diatonic_triad(v_dest, "major", 1),
            ),
            character="transition,scale_run,sequence",
            dynamic_range=("mp", "f"),
        )

    @staticmethod
    def large_sonata(
        key: PitchClass,
        mode: str = "minor",
        total_bars: int = 240,
    ) -> FormPlan:
        """Sonata form scaled to ~200-bar movement length.

        Layout (typical proportions):
          intro (~6%) → exposition_P → transition → exposition_S
              → development (~30%, the dramatic core)
              → transition → recapitulation_P → recapitulation_S
              → coda (~8%)
        """
        plan = FormPlan(name="large_sonata")

        intro_bars   = max(4, int(total_bars * 0.05))
        coda_bars    = max(4, int(total_bars * 0.08))
        body_bars    = total_bars - intro_bars - coda_bars
        # Within the body: exposition ~38%, development ~32%, recap ~30%.
        expo_bars    = int(body_bars * 0.38)
        dev_bars     = int(body_bars * 0.32)
        recap_bars   = body_bars - expo_bars - dev_bars

        trans_a_bars = max(4, expo_bars // 6)
        p_bars       = (expo_bars - trans_a_bars) // 2
        s_bars       = expo_bars - trans_a_bars - p_bars
        trans_b_bars = max(4, recap_bars // 6)
        rp_bars      = (recap_bars - trans_b_bars) // 2
        rs_bars      = recap_bars - trans_b_bars - rp_bars

        dom = key.transpose(7) if mode == "major" else key.transpose(3)

        intro = FormBlock(
            name="intro",
            bars=intro_bars,
            key=key, mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(key, mode, 1),
            ),
            character="introduction",
            dynamic_range=("pp", "mp"),
        )
        expo_p = FormBlock(
            name="exposition_P",
            bars=p_bars,
            key=key, mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 6),
                _diatonic_triad(key, mode, 4),
                _diatonic_triad(key, mode, 5),
            ),
            character="lyrical,thematic_P",
            dynamic_range=("mp", "f"),
        )
        trans_a = FormGraph.transition_passage(
            key, mode, dom, "major" if mode == "minor" else mode, bars=trans_a_bars,
        )
        expo_s = FormBlock(
            name="exposition_S",
            bars=s_bars,
            key=dom, mode="major" if mode == "minor" else mode,
            chords=(
                _diatonic_triad(dom, "major" if mode == "minor" else mode, 1),
                _diatonic_triad(dom, "major" if mode == "minor" else mode, 5),
                _diatonic_triad(dom, "major" if mode == "minor" else mode, 4),
                _diatonic_triad(dom, "major" if mode == "minor" else mode, 1),
            ),
            character="lyrical,thematic_S,contrasting",
            dynamic_range=("p", "mf"),
        )
        development = FormGraph.development_section(
            motif_chords=expo_p.chords, key=key, mode=mode, bars=dev_bars,
        )
        trans_b = FormGraph.transition_passage(
            key.transpose(5), mode, key, mode, bars=trans_b_bars,
        )
        recap_p = FormBlock(
            name="recapitulation_P",
            bars=rp_bars,
            key=key, mode=mode,
            chords=expo_p.chords,
            character="resolved,thematic_P_return",
            dynamic_range=("mp", "f"),
        )
        recap_s = FormBlock(
            name="recapitulation_S",
            bars=rs_bars,
            key=key, mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(key, mode, 4),
                _diatonic_triad(key, mode, 1),
            ),
            character="resolved,thematic_S_in_home",
            dynamic_range=("mp", "ff"),
        )
        coda = FormBlock(
            name="coda",
            bars=coda_bars,
            key=key, mode=mode,
            chords=(
                _diatonic_triad(key, mode, 4),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(key, mode, 1),
            ),
            character="coda,dissolving",
            dynamic_range=("ff", "pp"),
        )

        prev: FormBlock | None = None
        for blk in (intro, expo_p, trans_a, expo_s, development,
                    trans_b, recap_p, recap_s, coda):
            plan.add(blk, after=prev)
            prev = blk
        return plan

    @staticmethod
    def scherzo_aba(key: PitchClass, mode: str = "minor", total_bars: int = 64) -> FormPlan:
        """Scherzo / Trio / Scherzo da capo."""
        plan = FormPlan(name="scherzo")
        a, b, c = _golden_split(total_bars, 3)
        # symmetric outer A's
        avg = (a + c) // 2
        a = c = avg
        b = total_bars - 2 * avg
        if b < 4:
            b = 4
            a = c = (total_bars - b) // 2

        a_block = FormBlock(
            name="A",
            bars=a,
            key=key,
            mode=mode,
            chords=(
                _diatonic_triad(key, mode, 1),
                _diatonic_triad(key, mode, 5),
                _diatonic_triad(key, mode, 1),
            ),
            character="playful",
            dynamic_range=("mp", "f"),
        )
        # Trio in relative major (or relative minor if main is major)
        trio_key = key.transpose(3) if mode == "minor" else key.transpose(-3)
        trio_mode = "major" if mode == "minor" else "minor"
        b_block = FormBlock(
            name="Trio",
            bars=b,
            key=trio_key,
            mode=trio_mode,
            chords=(
                _diatonic_triad(trio_key, trio_mode, 1),
                _diatonic_triad(trio_key, trio_mode, 4),
                _diatonic_triad(trio_key, trio_mode, 5),
                _diatonic_triad(trio_key, trio_mode, 1),
            ),
            character="lyrical",
            dynamic_range=("p", "mp"),
        )
        a_da_capo = FormBlock(
            name="A_dc",
            bars=c,
            key=key,
            mode=mode,
            chords=a_block.chords,
            character="playful",
            dynamic_range=("mp", "f"),
        )
        plan.add(a_block)
        plan.add(b_block, after=a_block)
        plan.add(a_da_capo, after=b_block)
        return plan
