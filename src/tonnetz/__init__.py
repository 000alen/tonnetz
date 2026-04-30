"""Tonnetz: Computational music composition engine."""

from .compose import CompositionEngine, CompositionRequest, quick_compose
from .core.pitch import PitchClass, Pitch, Interval, Chord, Voicing
from .core.tonnetz import Tonnetz
from .core.voice_leading import VoiceLeadingOptimizer
from .core.form import FormGraph, FormSection
from .generators.harmony import HarmonicGenerator
from .generators.melody import MelodyGenerator
from .solvers.orchestration import OrchestrationSolver
from .exporters.lilypond import LilyPondExporter
from .llm.expression import ExpressionAgent

__version__ = "0.1.0"
__author__ = "Alen Rubilar-Muñoz"

__all__ = [
    "CompositionEngine",
    "CompositionRequest",
    "quick_compose",
    "PitchClass",
    "Pitch",
    "Interval",
    "Chord",
    "Voicing",
    "Tonnetz",
    "VoiceLeadingOptimizer",
    "FormGraph",
    "FormSection",
    "HarmonicGenerator",
    "MelodyGenerator",
    "OrchestrationSolver",
    "LilyPondExporter",
    "ExpressionAgent",
]
