"""Valores monetários: sempre Decimal, nunca float."""
from decimal import ROUND_HALF_EVEN, Decimal

TWO_PLACES = Decimal("0.01")


def q(value: Decimal | int | str) -> Decimal:
    """Normaliza para 2 casas decimais (arredondamento bancário)."""
    return Decimal(value).quantize(TWO_PLACES, rounding=ROUND_HALF_EVEN)
