"""Enumerações do módulo P2P/USDC (separadas de constants.py para não o alterar)."""
from enum import StrEnum


class PartnerStatus(StrEnum):
    APPLIED = "APPLIED"        # candidatura submetida
    ACTIVE = "ACTIVE"          # aprovado pelo admin
    REJECTED = "REJECTED"
    SUSPENDED = "SUSPENDED"


class P2POrderType(StrEnum):
    BUY_USDC = "BUY_USDC"      # depósito: o utilizador compra USDC e paga em moeda local ao parceiro
    SELL_USDC = "SELL_USDC"    # levantamento: o utilizador vende USDC e recebe moeda local do parceiro


class P2POrderStatus(StrEnum):
    OPEN = "OPEN"              # enviada a todos os parceiros elegíveis
    ASSIGNED = "ASSIGNED"      # um parceiro aceitou (escrow feito)
    PAID = "PAID"              # o pagador em moeda local marcou "paguei"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    EXPIRED = "EXPIRED"
    DISPUTED = "DISPUTED"


class DisputeStatus(StrEnum):
    OPEN = "OPEN"
    RESOLVED = "RESOLVED"


class DisputeResolution(StrEnum):
    RELEASE = "RELEASE"        # conclui a ordem (USDC segue para o comprador)
    REFUND = "REFUND"          # cancela e devolve o USDC retido
