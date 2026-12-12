"""Optional first pass on frozen tracker candidates. No images or labels enter Laya."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from math import isfinite


@dataclass(frozen=True)
class Candidate:
    probability: float
    appearance_lr: float
    views: int

    def __post_init__(self):
        if not 0 <= self.probability <= 1:
            raise ValueError("invalid tracker probability")
        if not isfinite(self.appearance_lr) or self.appearance_lr < 0:
            raise ValueError("invalid appearance likelihood ratio")
        if type(self.views) is not int or self.views < 1:
            raise ValueError("expected at least one supporting view")


def shortlist(
    candidates: Sequence[Candidate],
    policy: str,
    *,
    system_one: Callable | None = None,
    ratio: float = 4.0,
) -> tuple[int, ...]:
    """Return original indices for the second stage. Invalid decisions keep all options."""
    if policy not in {"all", "tracker", "reid", "reid2", "adaptive", "laya", "reversed", "stable"}:
        raise ValueError("unknown screening policy")
    if policy == "adaptive" and (not isfinite(ratio) or ratio <= 1):
        raise ValueError("expected a finite margin greater than one")
    indices = tuple(range(len(candidates)))
    if len(indices) > 3:
        raise ValueError("expected at most three tracker candidates")
    if len(indices) < 2 or policy == "all":
        return indices
    if policy == "tracker":
        return (max(indices, key=lambda i: candidates[i].probability),)
    if policy in ("reid", "reid2", "adaptive"):
        ranked = sorted(indices, key=lambda i: -candidates[i].appearance_lr)
        if policy == "adaptive":
            first, second = (candidates[i].appearance_lr for i in ranked[:2])
            # Missing separation or a zero denominator always sends both contenders.
            if first > second > 0 and first >= ratio * second:
                return (ranked[0],)
            return tuple(ranked[:2])
        return tuple(ranked[:2] if policy == "reid2" else ranked[:1])
    if system_one is None:
        raise ValueError("Laya policy requires a typed decision function")

    def pick(order):
        criteria = {}
        for letter, i in zip("ABC", order):
            cand = candidates[i]
            x = round(cand.probability * 100)
            y = round(100 * cand.appearance_lr / (1 + cand.appearance_lr))
            criteria[letter] = f"Tracker {x} / 100; appearance {y} / 100; supporting views {cand.views}"
        state = {
            "task": "Shortlist one candidate for a second check. Higher scores give stronger support. "
                    "Identity is unconfirmed.",
            "options": str(criteria),
        }
        questions = {"pick": {
            "type": "choice",
            "instructions": "Select the most likely match, combining appearance similarity and tracker "
                            "association. Choose exactly one option.",
            "criteria": criteria,
        }}
        try:
            answer = system_one(state, questions)["answers"]["pick"]["choice"]
        except (ValueError, KeyError, TypeError, TimeoutError):
            return indices
        if not isinstance(answer, str) or answer not in criteria:
            return indices
        return (order[list(criteria).index(answer)],)

    if policy == "reversed":
        return pick(indices[::-1])
    first = pick(indices)
    if policy == "stable" and first != pick(indices[::-1]):
        return indices
    return first
