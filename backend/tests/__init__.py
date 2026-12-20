"""Ambiente de testes: mantém os limites e a moeda legados (AOA) para os testes existentes.

Este ficheiro corre antes do conftest.py, por isso as variáveis já estão definidas quando
as definições são lidas. Em produção valem os valores por defeito de app/core/config.py (USDC).
"""
import os

_TEST_ENV = {
    "SUPPORTED_CURRENCIES": '["AOA","USD","USDC"]',
    "DEFAULT_CURRENCY": "AOA",
    "DEPOSIT_MIN": "100.00",
    "DEPOSIT_MAX": "5000000.00",
    "WITHDRAWAL_MIN": "500.00",
    "WITHDRAWAL_MAX": "2000000.00",
    "WITHDRAWAL_DAILY_LIMIT": "3000000.00",
    "WITHDRAWAL_APPROVAL_THRESHOLD": "1000000.00",
    "PAYMENT_MIN": "1.00",
    "PAYMENT_MAX": "2000000.00",
    "FRAUD_LARGE_AMOUNT": '{"AOA":"500000","USD":"1000","USDC":"1000"}',
}
for _k, _v in _TEST_ENV.items():
    os.environ.setdefault(_k, _v)
