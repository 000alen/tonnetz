"""Musical form as directed graph / state machine."""

from __future__ import annotations
from dataclasses import dataclass
from typing import ClassVar
import networkx as nx

from .pitch import PitchClass


@dataclass(frozen=True)
class FormSection:
    """A section of a musical form."""
    name: str  # "exposition", "development", "recapitulation", "A", "B", etc.
    bars: int
    key: PitchClass
    tempo: int  # BPM
    dynamic_range: tuple[str, str]  # ("pp", "ff")
    harmonic_density: float  # 0-1, how many chord changes per bar
    character: str  # "lyrical", "dramatic", "playful", etc.

    def __str__(self) -> str:
        return f"{self.name} ({self.bars} bars, {self.key.name()}, {self.tempo} BPM)"


class FormGraph:
    """Musical form as a directed graph."""

    # Standard dynamic levels (from softest to loudest)
    DYNAMICS: ClassVar[list[str]] = ["ppp", "pp", "p", "mp", "mf", "f", "ff", "fff"]

    def __init__(self):
        """Initialize empty form graph."""
        self.graph = nx.DiGraph()

    def add_section(self, section: FormSection) -> None:
        """Add a section to the form."""
        self.graph.add_node(section)

    def add_transition(
        self,
        from_section: FormSection,
        to_section: FormSection,
        transition_type: str = "direct",
        **kwargs
    ) -> None:
        """Add a transition between sections."""
        self.graph.add_edge(from_section, to_section, type=transition_type, **kwargs)

    @classmethod
    def sonata(cls, key: PitchClass, tempo: int) -> FormGraph:
        """Sonata form: Exposition - Development - Recapitulation."""
        form = cls()

        # Create sections
        exposition = FormSection(
            name="exposition",
            bars=64,
            key=key,
            tempo=tempo,
            dynamic_range=("p", "f"),
            harmonic_density=0.5,
            character="lyrical"
        )

        development = FormSection(
            name="development",
            bars=48,
            key=key.transpose(7),  # Dominant key
            tempo=int(tempo * 1.1),  # Slightly faster
            dynamic_range=("pp", "ff"),
            harmonic_density=0.8,  # More harmonically active
            character="dramatic"
        )

        recapitulation = FormSection(
            name="recapitulation",
            bars=64,
            key=key,  # Back to tonic
            tempo=tempo,
            dynamic_range=("p", "f"),
            harmonic_density=0.5,
            character="lyrical"
        )

        # Add sections
        form.add_section(exposition)
        form.add_section(development)
        form.add_section(recapitulation)

        # Add transitions
        form.add_transition(exposition, development, "modulation")
        form.add_transition(development, recapitulation, "return")

        return form

    @classmethod
    def ternary(cls, key: PitchClass, tempo: int) -> FormGraph:
        """Ternary form: ABA."""
        form = cls()

        # A section
        a_section = FormSection(
            name="A",
            bars=32,
            key=key,
            tempo=tempo,
            dynamic_range=("mp", "mf"),
            harmonic_density=0.4,
            character="lyrical"
        )

        # B section (contrasting)
        b_section = FormSection(
            name="B",
            bars=24,
            key=key.transpose(7),  # Dominant
            tempo=int(tempo * 1.15),
            dynamic_range=("p", "f"),
            harmonic_density=0.6,
            character="playful"
        )

        # A section return
        a_return = FormSection(
            name="A'",
            bars=32,
            key=key,
            tempo=tempo,
            dynamic_range=("mp", "mf"),
            harmonic_density=0.4,
            character="lyrical"
        )

        form.add_section(a_section)
        form.add_section(b_section)
        form.add_section(a_return)

        form.add_transition(a_section, b_section, "contrast")
        form.add_transition(b_section, a_return, "return")

        return form

    @classmethod
    def rondo(cls, key: PitchClass, tempo: int, episodes: int = 2) -> FormGraph:
        """Rondo form: ABACA... (refrain alternating with episodes)."""
        form = cls()

        # A section (refrain) - will appear multiple times
        a_refrain = FormSection(
            name="A",
            bars=24,
            key=key,
            tempo=tempo,
            dynamic_range=("mp", "f"),
            harmonic_density=0.5,
            character="lyrical"
        )

        sections = [a_refrain]
        episode_keys = [
            key.transpose(7),    # Dominant
            key.transpose(-3),   # Relative minor/major
            key.transpose(5),    # Subdominant
            key.transpose(2),    # Supertonic
        ]

        # Create episodes
        for i in range(episodes):
            episode_key = episode_keys[i % len(episode_keys)]
            episode = FormSection(
                name=f"{chr(66 + i)}",  # B, C, D, etc.
                bars=20,
                key=episode_key,
                tempo=int(tempo * (1.0 + 0.1 * i)),
                dynamic_range=("p", "ff"),
                harmonic_density=0.7,
                character="dramatic" if i % 2 == 0 else "playful"
            )
            sections.append(episode)

        # Add all sections
        for section in sections:
            form.add_section(section)

        # Add transitions: A-B-A-C-A...
        for i in range(episodes):
            if i == 0:
                # A -> B
                form.add_transition(a_refrain, sections[1], "contrast")
                # B -> A
                form.add_transition(sections[1], a_refrain, "return")
            else:
                # A -> next episode
                form.add_transition(a_refrain, sections[i + 1], "contrast")
                # Episode -> A
                form.add_transition(sections[i + 1], a_refrain, "return")

        return form

    @classmethod
    def theme_and_variations(cls, key: PitchClass, tempo: int, n_variations: int) -> FormGraph:
        """Theme and variations form."""
        form = cls()

        # Theme
        theme = FormSection(
            name="Theme",
            bars=32,
            key=key,
            tempo=tempo,
            dynamic_range=("mp", "mf"),
            harmonic_density=0.4,
            character="lyrical"
        )

        form.add_section(theme)
        prev_section = theme

        # Variations
        variation_characters = ["ornamental", "rhythmic", "harmonic", "dramatic", "lyrical"]
        dynamic_levels = [("p", "mp"), ("mp", "f"), ("pp", "mf"), ("f", "ff"), ("p", "f")]

        for i in range(n_variations):
            variation = FormSection(
                name=f"Variation {i + 1}",
                bars=32,
                key=key if i % 2 == 0 else key.transpose(-3),  # Alternate major/minor
                tempo=int(tempo * (1.0 + 0.1 * (i % 3 - 1))),  # Vary tempo
                dynamic_range=dynamic_levels[i % len(dynamic_levels)],
                harmonic_density=0.4 + (i * 0.1) % 0.4,
                character=variation_characters[i % len(variation_characters)]
            )

            form.add_section(variation)
            form.add_transition(prev_section, variation, "variation")
            prev_section = variation

        return form

    @classmethod
    def twelve_bar_blues(cls, key: PitchClass, tempo: int) -> FormGraph:
        """12-bar blues form."""
        form = cls()

        # Single section with internal harmonic structure
        blues = FormSection(
            name="Blues",
            bars=12,
            key=key,
            tempo=tempo,
            dynamic_range=("mf", "f"),
            harmonic_density=1.0,  # Chord every bar
            character="bluesy"
        )

        form.add_section(blues)
        return form

    @classmethod
    def binary(cls, key: PitchClass, tempo: int) -> FormGraph:
        """Binary form: AB."""
        form = cls()

        a_section = FormSection(
            name="A",
            bars=16,
            key=key,
            tempo=tempo,
            dynamic_range=("mp", "mf"),
            harmonic_density=0.5,
            character="lyrical"
        )

        b_section = FormSection(
            name="B",
            bars=16,
            key=key.transpose(7),  # Modulate to dominant
            tempo=tempo,
            dynamic_range=("mf", "f"),
            harmonic_density=0.6,
            character="dramatic"
        )

        form.add_section(a_section)
        form.add_section(b_section)
        form.add_transition(a_section, b_section, "modulation")

        return form

    def sections(self) -> list[FormSection]:
        """Get all sections in topological order."""
        try:
            return list(nx.topological_sort(self.graph))
        except nx.NetworkXError:
            # If not a DAG (cycles), return nodes in arbitrary order
            return list(self.graph.nodes())

    def transitions(self) -> list[tuple[FormSection, FormSection, dict]]:
        """Get all transitions with their properties."""
        return [(u, v, data) for u, v, data in self.graph.edges(data=True)]

    def total_bars(self) -> int:
        """Total length in bars."""
        return sum(section.bars for section in self.graph.nodes())

    def section_by_name(self, name: str) -> FormSection | None:
        """Find section by name."""
        for section in self.graph.nodes():
            if section.name == name:
                return section
        return None

    def get_section_sequence(self) -> list[FormSection]:
        """Get sections in performance order (handles cycles)."""
        # For forms with cycles (like rondo), we need to manually construct the sequence
        if not self.graph.nodes():
            return []

        # Start with first section (lowest number of incoming edges)
        start_section = min(self.graph.nodes(), key=lambda s: self.graph.in_degree(s))
        sequence = [start_section]

        current = start_section
        visited_edges = set()

        while True:
            # Find next unvisited outgoing edge
            next_section = None
            for neighbor in self.graph.successors(current):
                edge = (current, neighbor)
                if edge not in visited_edges:
                    next_section = neighbor
                    visited_edges.add(edge)
                    break

            if next_section is None:
                break

            sequence.append(next_section)
            current = next_section

        return sequence