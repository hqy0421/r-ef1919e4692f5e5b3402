"""Judge whether one guard can be wet-released on its own during rework."""

from dataclasses import dataclass

from bookmend.fitting.bench import Fit


@dataclass(frozen=True)
class Span:
    start: int
    end: int

    @property
    def length(self) -> int:
        return self.end - self.start


@dataclass(frozen=True)
class Cover(Span):
    """Release surface hidden under retained parts; never counts as wetted."""
    by: tuple[str, ...]


@dataclass(frozen=True)
class Touch(Span):
    """Wetted span and the retained layer lying directly beneath it."""
    rests_on: str


@dataclass(frozen=True)
class Release:
    target: str
    leaf: str
    surface_mm: int
    wetted: tuple[Span, ...]
    masked: tuple[Cover, ...]
    exposures: tuple[Span, ...]
    contacts: tuple[Touch, ...]

    @property
    def wetted_mm(self) -> int:
        return sum(span.length for span in self.wetted)

    @property
    def peelable(self) -> bool:
        return not self.masked

    @property
    def passed(self) -> bool:
        return self.peelable and not self.exposures


def _merge(rows):
    """Merge contiguous (start, end, payload) rows carrying an equal payload."""
    merged = []
    for start, end, payload in rows:
        if merged and merged[-1][1] == start and merged[-1][2] == payload:
            merged[-1][1] = end
        else:
            merged.append([start, end, payload])
    return merged


def release_check(fit: Fit, target: str) -> Release:
    part = next((item for item in fit.parts if item.key == target), None)
    if part is None or part.role != "guard":
        raise ValueError("Choose a guard blank from this trial.")
    if part.problems:
        raise ValueError(f"{target} is not accepted in this trial. Resolve its cutting issues first.")
    loss = next(item for item in fit.survey.losses if item.key == target)
    rows = []
    for band in fit.bands:
        if band.end <= part.start or band.start >= part.end or target not in band.part_keys:
            continue
        keys = band.part_keys
        above = keys[keys.index(target) + 1:]
        if above:
            rows.append(("masked", band.start, band.end, above))
        elif keys[0] == target:
            rows.append(("exposed", band.start, band.end, None))
        else:
            rows.append(("contact", band.start, band.end, keys[keys.index(target) - 1]))
    wetted = tuple(Span(start, end) for start, end, _ in _merge(
        [(start, end, None) for kind, start, end, _ in rows if kind != "masked"]))
    masked = tuple(Cover(start, end, by) for start, end, by in _merge(
        [(start, end, by) for kind, start, end, by in rows if kind == "masked"]))
    exposures = tuple(Span(start, end) for start, end, _ in _merge(
        [(start, end, None) for kind, start, end, _ in rows if kind == "exposed"]))
    contacts = tuple(Touch(start, end, rests_on) for start, end, rests_on in _merge(
        [(start, end, rests_on) for kind, start, end, rests_on in rows if kind == "contact"]))
    return Release(target, loss.leaf, part.end - part.start, wetted, masked, exposures, contacts)


def protection(fit: Fit, plan: Release, span: Span) -> str:
    """Name the original part that must be protected for an exposed span."""
    leaves = [loss.leaf for loss in fit.survey.losses if loss.start < span.end and loss.end > span.start]
    return ", ".join(dict.fromkeys(leaves)) or plan.leaf
