"""LLMEditor — the demanding-teacher pass over a math-generated score.

Pipeline
--------

1. ``ArtComposer`` produces a harmonically-correct, math-generated score.
2. ``score_to_text`` converts it to a compact one-line-per-bar format.
3. We send that text to the OpenClaw gateway with a "demanding composition
   teacher" system prompt asking for a JSON list of *moves* (named
   transformations from ``core.moves``).
4. We parse the JSON, apply each move via ``moves.apply_move``, and log
   what changed.
5. Repeat for ``iterations`` rounds (default 3). Each round sees the
   updated score so the LLM can react to its own edits.

Backend
-------
Prefers the local OpenClaw gateway at ``http://localhost:18789/v1`` with
``model='openclaw'``. Token is read from the ``OPENCLAW_GATEWAY_TOKEN``
env var or, failing that, ``~/.openclaw/openclaw.json`` (gateway.auth.token).
Falls back to Anthropic if ``ANTHROPIC_API_KEY`` is set, and to a
no-op review if neither is available — in which case the editor returns
the original score unchanged with a warning.
"""

from __future__ import annotations
import json
import os
import re
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

try:
    from openai import OpenAI
    HAS_OPENAI = True
except ImportError:
    HAS_OPENAI = False

try:
    from anthropic import Anthropic
    HAS_ANTHROPIC = True
except ImportError:
    HAS_ANTHROPIC = False

from ..core.score import Score
from ..core.score_text import score_to_text
from ..core import moves as moves_mod


SYSTEM_PROMPT = """You are a demanding composition teacher reviewing a student's piece.
The piece was generated mathematically and is harmonically correct but may lack emotional depth.

Your job: review the piece bar by bar and suggest at most FIVE specific moves that would make it
more emotionally compelling. Output ONLY a JSON array of moves inside a ```json``` fenced block.
Each move is an object with "name" and "params" keys. Use only the moves listed below. Be specific
about bar numbers (1-indexed, global across the whole piece).

Available moves:
- delay_resolution(bar: int, voice: str, beats: float = 1.0)
    Hold the previous note over the cadence point so resolution arrives later.
- intensify_climax(bar: int, voice: str)
    Raise the bar's peak note by a third, mark ff and accent.
- create_anticipation(bar: int, voice: str)
    Insert a short rest before the bar's longest note, crescendo into it.
- soften_arrival(bar: int, voice: str)
    Convert the section's final V→I cadence into a deceptive V→vi.
- echo_phrase(source_bars: [int, int], target_bar: int, target_voice: str, transform: str)
    Copy a phrase from the solo to another voice. transform ∈ {"invert", "octave_down", "octave_up", "identity"}.
- fragment_motif(bar: int, voice: str, keep_beats: float = 2.0)
    Truncate the bar's content; rest the remainder. The listener supplies what's missing.
- stretch_phrase(bar_range: [int, int], voice: str, factor: float = 1.5)
    Augment durations across a range. Phrase relaxes, takes longer to say less.
- add_silence(bar: int, voice: str)
    Replace the bar with a full rest. Silence is powerful.
- chromatic_color(bar: int, voice: str)
    Insert a chromatic passing tone between two whole-step neighbours.
- widen_leap(bar: int, voice: str, beat: float, semitones: int)
    Widen an interval at a specific beat. Larger leaps reach further emotionally.

Voice names: "Solo Violin", "Violin I", "Violin II", "Viola", "Cello"
(or short aliases: "solo", "vl1", "vl2", "vla", "vc").

Focus on:
- Emotional peaks that don't peak enough
- Resolutions that arrive too easily (predictable cadences)
- Sections that feel static (too even, too symmetric)
- Moments that need silence (everything is happening at once)
- Moments where one voice could echo or fragment another

Output format example:

```json
[
  {"name": "delay_resolution", "params": {"bar": 7, "voice": "Solo Violin", "beats": 1.0}},
  {"name": "intensify_climax",  "params": {"bar": 22, "voice": "Solo Violin"}},
  {"name": "add_silence",       "params": {"bar": 14, "voice": "Solo Violin"}}
]
```

Begin your review with one short sentence describing what you hear, then the JSON block. Nothing else.
"""


@dataclass
class IterationLog:
    """One round of LLM critique + applied moves."""
    iteration: int
    critique: str = ""
    proposed: List[Dict[str, Any]] = field(default_factory=list)
    applied: List[str] = field(default_factory=list)
    skipped: List[Dict[str, Any]] = field(default_factory=list)


# --------------------------------------------------------------- gateway helpers
def _read_gateway_token() -> Optional[str]:
    tok = os.getenv("OPENCLAW_GATEWAY_TOKEN")
    if tok:
        return tok
    try:
        cfg_path = os.path.expanduser("~/.openclaw/openclaw.json")
        with open(cfg_path) as f:
            cfg = json.load(f)
        return cfg.get("gateway", {}).get("auth", {}).get("token")
    except Exception:
        return None


# --------------------------------------------------------------- editor
class LLMEditor:
    """Run an iterative LLM-edits-the-piece loop over a Score."""

    def __init__(
        self,
        iterations: int = 3,
        model: str = "openclaw",
        base_url: str = "http://localhost:18789/v1",
        max_moves_per_iter: int = 5,
        verbose: bool = True,
    ):
        self.iterations = iterations
        self.max_moves_per_iter = max_moves_per_iter
        self.verbose = verbose
        self.model = model
        self.base_url = base_url

        # Prefer the OpenClaw gateway, fall back to Anthropic, then a noop.
        gateway_token = _read_gateway_token()
        if HAS_OPENAI and gateway_token:
            self.client = OpenAI(base_url=base_url, api_key=gateway_token)
            self.backend = "openclaw"
        elif HAS_ANTHROPIC and os.getenv("ANTHROPIC_API_KEY"):
            self.client = Anthropic(api_key=os.getenv("ANTHROPIC_API_KEY"))
            self.backend = "anthropic"
        else:
            self.client = None
            self.backend = "noop"

    # ------------------------------------------------------------- public
    def edit(self, score: Score) -> Tuple[Score, List[IterationLog]]:
        """Run the loop. Returns (score, list_of_iteration_logs).

        The score is mutated in place; the return value is the same
        object for convenience.
        """
        logs: list[IterationLog] = []

        if self.backend == "noop":
            if self.verbose:
                print("[editor] no LLM backend available — returning unedited score.")
            return score, logs

        for i in range(1, self.iterations + 1):
            log = IterationLog(iteration=i)
            text = score_to_text(score)
            if self.verbose:
                print(f"\n=== Iteration {i} ===")
            critique, proposed = self._call_llm(text)
            log.critique = critique
            log.proposed = proposed
            if self.verbose and critique:
                print(f"LLM critique: {critique.strip()[:300]}")
            if not proposed:
                if self.verbose:
                    print("(no moves returned)")
                logs.append(log)
                continue
            for call in proposed[: self.max_moves_per_iter]:
                name = call.get("name") or call.get("tool") or call.get("move")
                params = call.get("params") or call.get("args") or {}
                if not isinstance(name, str) or not isinstance(params, dict):
                    log.skipped.append(call)
                    continue
                desc = moves_mod.apply_move(score, name, **params)
                if desc:
                    if self.verbose:
                        print(f"Applying: {desc}")
                    log.applied.append(desc)
                else:
                    if self.verbose:
                        print(f"Skipping (no-op or invalid): {name}({params})")
                    log.skipped.append(call)
            logs.append(log)
        return score, logs

    # ------------------------------------------------------------- llm
    def _call_llm(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        if self.backend == "openclaw":
            return self._call_openclaw(text)
        if self.backend == "anthropic":
            return self._call_anthropic(text)
        return "", []

    def _call_openclaw(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        prompt_user = (
            "Here is the piece in compact form (one line per bar). Review it.\n\n"
            f"{text}\n\nRespond with: one short critique sentence, then a JSON block of moves."
        )
        try:
            resp = self.client.chat.completions.create(
                model=self.model,
                max_tokens=2048,
                messages=[
                    {"role": "system", "content": SYSTEM_PROMPT},
                    {"role": "user",   "content": prompt_user},
                ],
            )
            body = resp.choices[0].message.content or ""
        except Exception as e:
            if self.verbose:
                print(f"[editor] OpenClaw call failed: {e}")
            return "", []
        return _split_critique_and_json(body)

    def _call_anthropic(self, text: str) -> Tuple[str, List[Dict[str, Any]]]:
        try:
            resp = self.client.messages.create(
                model=os.getenv("ANTHROPIC_MODEL", "claude-opus-4-7"),
                max_tokens=2048,
                system=SYSTEM_PROMPT,
                messages=[{
                    "role": "user",
                    "content": (
                        "Here is the piece in compact form (one line per bar). "
                        "Review it.\n\n"
                        f"{text}\n\nRespond with: one short critique sentence, "
                        "then a JSON block of moves."
                    ),
                }],
            )
        except Exception as e:
            if self.verbose:
                print(f"[editor] Anthropic call failed: {e}")
            return "", []
        body = ""
        for block in resp.content:
            t = getattr(block, "text", None)
            if t:
                body += t
        return _split_critique_and_json(body)


# --------------------------------------------------------------- response parser
_JSON_BLOCK = re.compile(r"```(?:json)?\s*\n(.*?)```", re.DOTALL)


def _split_critique_and_json(body: str) -> Tuple[str, List[Dict[str, Any]]]:
    """Pull a JSON array of move objects out of the LLM text. The text
    before the first fenced block is treated as the critique sentence.
    """
    match = _JSON_BLOCK.search(body)
    if not match:
        # Try parsing the whole body as JSON, in case the model skipped fences.
        return body.strip(), _try_parse_array(body)
    pre = body[:match.start()].strip()
    block = match.group(1).strip()
    return pre, _try_parse_array(block)


def _try_parse_array(text: str) -> List[Dict[str, Any]]:
    """Best-effort JSON-array parse; returns [] on any failure."""
    text = text.strip()
    if not text:
        return []
    # Heuristic: find the first '[' and last ']' to ignore trailing prose.
    if not text.startswith("["):
        i = text.find("[")
        j = text.rfind("]")
        if i >= 0 and j > i:
            text = text[i:j + 1]
    try:
        data = json.loads(text)
    except json.JSONDecodeError:
        return []
    if isinstance(data, dict):
        data = [data]
    if not isinstance(data, list):
        return []
    return [d for d in data if isinstance(d, dict)]
