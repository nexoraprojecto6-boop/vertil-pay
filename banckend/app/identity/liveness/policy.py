def liveness_flags(passed: bool | None) -> list[str]:
    if passed is None:
        return ["LIVENESS_NOT_CHECKED"]
    return [] if passed else ["LIVENESS_FAILED"]
