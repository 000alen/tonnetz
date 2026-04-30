"""Expression layer — emotional intent → concrete musical parameters.

A composer doesn't think "ff in bar 14, dotted-quarter on the second
beat"; they think "passionate, cresting, then dissolving." This module
maps a small vocabulary of emotional states to the musical parameters
that bring them about: dynamics, articulation, register, density, and
tempo nudges.

The mapping is deliberately opinionated. Variation comes from *when*
expressions change — not from re-tuning each profile.
"""

from __future__ import annotations
from dataclasses import dataclass
from enum import Enum
from typing import Optional


class Expression(Enum):
    HESITANT    = "hesitant"
    TENDER      = "tender"
    PASSIONATE  = "passionate"
    ANGUISHED   = "anguished"
    PEACEFUL    = "peaceful"
    TRIUMPHANT  = "triumphant"
    DISSOLVING  = "dissolving"


@dataclass(frozen=True)
class ExpressionProfile:
    """Concrete parameters for one expressive state."""
    dynamic: str               # "ppp", "pp", "p", "mp", "mf", "f", "ff", "fff"
    articulation: str          # "legato", "tenuto", "marcato", "staccato", "portato"
    register_bias: int         # semitones to add to default register
    density: float             # 0.5 = half as dense, 1.5 = 50% more notes
    harmonic_rhythm: str       # "slow" | "medium" | "fast"
    rest_probability: float    # 0..1 — likelihood of a rest in any beat slot
    interval_bias: str         # "narrow" | "medium" | "wide"
    tempo_nudge: int           # BPM offset relative to section tempo
    breath_density: float      # 0..1 — how often \breathe marks appear
    leading_markup: Optional[str] = None  # text shown above the part (e.g. "morendo")


# ---------------------------------------------------------------------- profiles
PROFILES: dict[Expression, ExpressionProfile] = {
    Expression.HESITANT: ExpressionProfile(
        dynamic="pp",
        articulation="portato",
        register_bias=0,
        density=0.6,
        harmonic_rhythm="slow",
        rest_probability=0.25,
        interval_bias="narrow",
        tempo_nudge=-4,
        breath_density=0.5,
        leading_markup=r"\italic \"esitando\"",
    ),
    Expression.TENDER: ExpressionProfile(
        dynamic="p",
        articulation="legato",
        register_bias=0,
        density=0.85,
        harmonic_rhythm="medium",
        rest_probability=0.05,
        interval_bias="narrow",
        tempo_nudge=0,
        breath_density=0.25,
        leading_markup=r"\italic \"dolce\"",
    ),
    Expression.PASSIONATE: ExpressionProfile(
        dynamic="f",
        articulation="tenuto",
        register_bias=+5,
        density=1.3,
        harmonic_rhythm="fast",
        rest_probability=0.0,
        interval_bias="wide",
        tempo_nudge=+4,
        breath_density=0.0,
        leading_markup=r"\italic \"appassionato\"",
    ),
    Expression.ANGUISHED: ExpressionProfile(
        dynamic="ff",
        articulation="marcato",
        register_bias=+3,
        density=1.5,
        harmonic_rhythm="fast",
        rest_probability=0.05,
        interval_bias="wide",
        tempo_nudge=+2,
        breath_density=0.0,
        leading_markup=r"\italic \"con dolore\"",
    ),
    Expression.PEACEFUL: ExpressionProfile(
        dynamic="p",
        articulation="legato",
        register_bias=-2,
        density=0.7,
        harmonic_rhythm="slow",
        rest_probability=0.1,
        interval_bias="narrow",
        tempo_nudge=-2,
        breath_density=0.3,
        leading_markup=r"\italic \"tranquillo\"",
    ),
    Expression.TRIUMPHANT: ExpressionProfile(
        dynamic="ff",
        articulation="marcato",
        register_bias=+7,
        density=1.4,
        harmonic_rhythm="medium",
        rest_probability=0.0,
        interval_bias="wide",
        tempo_nudge=+6,
        breath_density=0.0,
        leading_markup=r"\italic \"trionfale\"",
    ),
    Expression.DISSOLVING: ExpressionProfile(
        dynamic="ppp",
        articulation="legato",
        register_bias=-2,
        density=0.4,
        harmonic_rhythm="slow",
        rest_probability=0.4,
        interval_bias="narrow",
        tempo_nudge=-8,
        breath_density=0.7,
        leading_markup=r"\italic \"morendo\"",
    ),
}


def profile_for(expression: Expression) -> ExpressionProfile:
    """Return the parameter profile for an expressive state."""
    return PROFILES[expression]


# ---------------------------------------------------------------------- arc
def expression_for_tension(tension: float, in_coda: bool = False) -> Expression:
    """Map a tension value (0..1) to an Expression label.

    Used by composers that already have a tension curve — the expression
    layer rides on top of that curve so each bar gets a coherent
    bundle of articulation/dynamics/register decisions.
    """
    if in_coda:
        return Expression.DISSOLVING
    if tension < 0.15:
        return Expression.HESITANT
    if tension < 0.32:
        return Expression.TENDER
    if tension < 0.55:
        return Expression.PEACEFUL
    if tension < 0.75:
        return Expression.PASSIONATE
    if tension < 0.92:
        return Expression.ANGUISHED
    return Expression.TRIUMPHANT


def section_arc(
    section_name: str,
    bar_idx: int,
    n_bars: int,
    *,
    climax_bar: Optional[int] = None,
    in_coda: bool = False,
) -> Expression:
    """Default expression arc keyed off (section, bar position).

    A: HESITANT → TENDER → PEACEFUL → TENDER (a small, intimate arc).
    B: TENDER → PASSIONATE → ANGUISHED (peak at climax) → PASSIONATE.
    A': PASSIONATE → TENDER → DISSOLVING (coda).
    """
    if in_coda:
        return Expression.DISSOLVING
    phase = bar_idx / max(1, n_bars - 1)
    if section_name.upper().startswith("A_PRIME") or section_name == "A'":
        if phase < 0.18:
            return Expression.PASSIONATE
        if phase < 0.45:
            return Expression.TENDER
        if phase < 0.7:
            return Expression.PEACEFUL
        return Expression.DISSOLVING
    if section_name.upper().startswith("B"):
        if climax_bar is not None and abs(bar_idx - climax_bar) <= 1:
            return Expression.ANGUISHED
        if phase < 0.3:
            return Expression.TENDER
        if phase < 0.55:
            return Expression.PASSIONATE
        if phase < 0.8:
            return Expression.ANGUISHED
        return Expression.PASSIONATE
    # Section A by default
    if phase < 0.2:
        return Expression.HESITANT
    if phase < 0.6:
        return Expression.TENDER
    if phase < 0.88:
        return Expression.PEACEFUL
    return Expression.TENDER
