FACE_MATCH_THRESHOLD = 0.80


def face_flags(score: float | None) -> list[str]:
    """Pontuação baixa nunca rejeita automaticamente: encaminha para revisão humana."""
    if score is None:
        return ["FACE_NOT_CHECKED"]
    return [] if score >= FACE_MATCH_THRESHOLD else ["FACE_MISMATCH"]
