"""Tonnetz: Computational music composition engine."""

from .compose import CompositionEngine, CompositionRequest, quick_compose
from .core.pitch import PitchClass, Pitch, Interval, Chord, Voicing
from .core.tonnetz import Tonnetz
from .core.voice_leading import VoiceLeadingOptimizer, VoiceRange
from .core.form import FormGraph, FormSection
from .core.form_graph import FormGraph as FormPlanGraph, FormPlan, FormBlock
from .core.motif import Motif, MotifNote, RealizedMotif
from .generators.harmony import HarmonicGenerator
from .generators.melody import MelodyGenerator
from .generators.rhythm import euclidean, rotate, TRESILLO, CINQUILLO
from .solvers.orchestration import OrchestrationSolver
from .exporters.lilypond import LilyPondExporter
from .llm.expression import ExpressionAgent
from .composers.symphony import SymphonyComposer

__version__ = "0.2.0"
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
    "VoiceRange",
    "FormGraph",
    "FormSection",
    "FormPlanGraph",
    "FormPlan",
    "FormBlock",
    "Motif",
    "MotifNote",
    "RealizedMotif",
    "HarmonicGenerator",
    "MelodyGenerator",
    "euclidean",
    "rotate",
    "TRESILLO",
    "CINQUILLO",
    "OrchestrationSolver",
    "LilyPondExporter",
    "ExpressionAgent",
    "SymphonyComposer",
]
