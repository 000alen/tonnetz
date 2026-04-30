"""The Tonnetz graph - 2D lattice for Neo-Riemannian operations."""

from __future__ import annotations
from typing import ClassVar
import networkx as nx

from .pitch import PitchClass, Chord


class Tonnetz:
    """2D lattice: x-axis = perfect fifths, y-axis = major thirds.

    Nodes are PitchClasses. Chords are triangles.
    Neo-Riemannian operations are graph transformations.
    """

    # Neo-Riemannian operation mappings for major and minor triads
    MAJOR_OPERATIONS: ClassVar[dict[str, tuple[int, int, int]]] = {
        "P": (0, -1, 0),  # Parallel: major to minor (same root and fifth)
        "R": (-3, 0, -4),  # Relative: to relative minor
        "L": (4, 0, 3),   # Leading-tone: leading-tone exchange
    }

    MINOR_OPERATIONS: ClassVar[dict[str, tuple[int, int, int]]] = {
        "P": (0, 1, 0),   # Parallel: minor to major
        "R": (3, 0, 4),   # Relative: to relative major
        "L": (-4, 0, -3), # Leading-tone: leading-tone exchange
    }

    def __init__(self):
        """Build the standard Tonnetz graph."""
        self.graph = nx.Graph()

        # Add all pitch classes as nodes
        for i in range(12):
            self.graph.add_node(PitchClass(i))

        # Add edges for perfect fifths (horizontal)
        for i in range(12):
            pc1 = PitchClass(i)
            pc2 = PitchClass((i + 7) % 12)  # Perfect fifth
            self.graph.add_edge(pc1, pc2, interval_type="P5")

        # Add edges for major thirds (vertical-ish)
        for i in range(12):
            pc1 = PitchClass(i)
            pc2 = PitchClass((i + 4) % 12)  # Major third
            self.graph.add_edge(pc1, pc2, interval_type="M3")

    def get_triangle(self, root: PitchClass, quality: str) -> tuple[PitchClass, PitchClass, PitchClass]:
        """Get the triangle (triad) for a given root and quality."""
        if quality.lower() == "major":
            return (root, root.transpose(4), root.transpose(7))
        elif quality.lower() == "minor":
            return (root, root.transpose(3), root.transpose(7))
        elif quality.lower() == "diminished":
            return (root, root.transpose(3), root.transpose(6))
        elif quality.lower() == "augmented":
            return (root, root.transpose(4), root.transpose(8))
        else:
            raise ValueError(f"Unknown chord quality: {quality}")

    def _identify_triad_type(self, chord: Chord) -> str | None:
        """Identify if a chord is a major or minor triad."""
        if len(chord.pitch_classes) != 3:
            return None

        # Try all possible roots
        for pc in chord.pitch_classes:
            major_triad = set(self.get_triangle(pc, "major"))
            minor_triad = set(self.get_triangle(pc, "minor"))

            if chord.pitch_classes == major_triad:
                return "major"
            elif chord.pitch_classes == minor_triad:
                return "minor"

        return None

    def _get_triad_root(self, chord: Chord) -> PitchClass | None:
        """Get the root of a major or minor triad."""
        if len(chord.pitch_classes) != 3:
            return None

        # Try all possible roots - return the one that forms the chord in root position
        for pc in chord.pitch_classes:
            major_triad = set(self.get_triangle(pc, "major"))
            minor_triad = set(self.get_triangle(pc, "minor"))

            if chord.pitch_classes == major_triad:
                return pc  # This pc is the root of a major triad
            elif chord.pitch_classes == minor_triad:
                return pc  # This pc is the root of a minor triad

        return None

    def parallel(self, chord: Chord) -> Chord:
        """P: major <-> minor (shared root and fifth)."""
        triad_type = self._identify_triad_type(chord)
        root = self._get_triad_root(chord)

        if triad_type is None or root is None:
            raise ValueError("Parallel transformation only works on major/minor triads")

        if triad_type == "major":
            return Chord.minor(root)
        else:
            return Chord.major(root)

    def relative(self, chord: Chord) -> Chord:
        """R: relative major/minor."""
        triad_type = self._identify_triad_type(chord)
        root = self._get_triad_root(chord)

        if triad_type is None or root is None:
            raise ValueError("Relative transformation only works on major/minor triads")

        if triad_type == "major":
            # Relative minor is a major sixth up (or minor third down from the original root)
            rel_root = root.transpose(9)  # 9 semitones = major 6th
            return Chord.minor(rel_root)
        else:
            # Relative major is a minor third up from the minor root
            rel_root = root.transpose(3)   # 3 semitones = minor third up
            return Chord.major(rel_root)

    def leading_tone(self, chord: Chord) -> Chord:
        """L: leading-tone exchange."""
        triad_type = self._identify_triad_type(chord)
        root = self._get_triad_root(chord)

        if triad_type is None or root is None:
            raise ValueError("Leading-tone transformation only works on major/minor triads")

        if triad_type == "major":
            # In a major triad, replace the root with the leading tone (semitone below)
            # C major (C-E-G) -> E minor (E-G-B)
            new_root = root.transpose(4)  # Major third up from original root
            return Chord.minor(new_root)
        else:
            # In a minor triad, replace the fifth with the leading tone (semitone above)
            # A minor (A-C-E) -> C major (C-E-G)
            new_root = root.transpose(3)  # Minor third up from original root
            return Chord.major(new_root)

    def walk(self, start: Chord, operations: list[str]) -> list[Chord]:
        """Perform a sequence of Neo-Riemannian operations."""
        result = [start]
        current = start

        for op in operations:
            if op.upper() == "P":
                current = self.parallel(current)
            elif op.upper() == "R":
                current = self.relative(current)
            elif op.upper() == "L":
                current = self.leading_tone(current)
            else:
                raise ValueError(f"Unknown operation: {op}")

            result.append(current)

        return result

    def neighbors(self, chord: Chord) -> list[tuple[str, Chord]]:
        """All single-operation neighbors."""
        try:
            return [
                ("P", self.parallel(chord)),
                ("R", self.relative(chord)),
                ("L", self.leading_tone(chord)),
            ]
        except ValueError:
            # Not a major/minor triad
            return []

    def shortest_path(self, start: Chord, end: Chord) -> list[str]:
        """Find shortest sequence of P/R/L operations between two chords."""
        if start.pitch_classes == end.pitch_classes:
            return []

        # BFS to find shortest path
        queue = [(start, [])]
        visited = {frozenset(start.pitch_classes)}

        while queue:
            current_chord, path = queue.pop(0)

            for op_name, neighbor in self.neighbors(current_chord):
                neighbor_set = frozenset(neighbor.pitch_classes)

                if neighbor_set == frozenset(end.pitch_classes):
                    return path + [op_name]

                if neighbor_set not in visited:
                    visited.add(neighbor_set)
                    queue.append((neighbor, path + [op_name]))

        # No path found
        raise ValueError(f"No path found from {start} to {end}")

    def distance(self, chord1: Chord, chord2: Chord) -> int:
        """Distance between two chords (number of operations)."""
        try:
            return len(self.shortest_path(chord1, chord2))
        except ValueError:
            return float('inf')