STEP = 1024.0


def bottom_position(positions: list[float]) -> float:
    return max(positions, default=0.0) + STEP


def top_position(positions: list[float]) -> float:
    return min(positions, default=STEP) - STEP


def position_between(before: float | None, after: float | None) -> float:
    """A position strictly between two neighbours; either may be missing."""
    if before is None and after is None:
        return STEP
    if before is None:
        return after - STEP
    if after is None:
        return before + STEP
    return (before + after) / 2
