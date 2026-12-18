# Antifraude

Regras determinísticas (`app/antifraud/rules.py`), pontos somados (máx. 100):

| Regra | Pontos | Condição |
|---|---|---|
| VELOCITY | 40 | ≥ 5 operações em 10 min |
| LARGE_AMOUNT | 40 | montante ≥ limite por moeda (`FRAUD_LARGE_AMOUNT`) |
| NEW_ACCOUNT | 25 | conta com < 24 h (levantamentos/pagamentos) |
| NEW_DESTINATION | 15 | IBAN nunca usado com sucesso (levantamentos) |
| RECENT_SECURITY_CHANGE | 30 | palavra-passe/MFA alterados nas últimas 24 h |

Decisão: `< 40` ALLOW · `≥ 40` REVIEW · `≥ 80` HOLD. **HOLD/REVIEW = suspensão temporária** com alerta (`fraud_alerts`) e motivos; só operadores libertam ou rejeitam. Não existe bloqueio definitivo automático. O utilizador pode cancelar (pendente) ou **contestar** uma recusa (`/withdrawals/{id}/contest`), reabrindo o caso para revisão humana. Limiares e pesos são configuráveis por ambiente/código; não há ainda sinais de dispositivo/IP/geolocalização nem aprendizagem automática.
