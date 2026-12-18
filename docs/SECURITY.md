# Segurança

## Implementado
| Ameaça | Medida |
|---|---|
| Palavras-passe | Argon2id; política (≥10, maiúscula, minúscula, dígito); *rehash* automático |
| Sessões/tokens | JWT HS256 de 15 min (algoritmo fixo, `exp/iat/iss/aud/sub/sid/jti/typ` obrigatórios) + verificação da sessão na BD a cada pedido; refresh token opaco guardado só como SHA-256, **rotação** e **deteção de reutilização** (revoga a sessão) |
| Brute force / stuffing | Bloqueio da conta (5 falhas/15 min), rate limit por IP (mais estrito em `/auth`), resposta genérica, `Argon2` fictício para igualar tempos |
| Enumeração de utilizadores | Registo e recuperação respondem sempre 202 genérico; login com erro único; recursos de outros utilizadores devolvem **404** |
| IDOR/BOLA | Todos os acessos filtram por posse (`get_owned`); transações filtradas por `user_id`; testado em `tests/security` |
| Mass assignment | Schemas de entrada com `extra="forbid"`; perfil só aceita `full_name`/`phone` |
| RBAC | Funções/permissões em BD (USER/OPERATOR/ADMIN); `require_permission` no servidor; aprovação própria proibida; admin não altera a própria função |
| SQL injection | ORM com parâmetros; filtros com `ilike` parametrizado |
| XSS | API só devolve JSON; CSP restritiva; cabeçalhos de segurança |
| CSRF | N/A para Bearer token em cabeçalho (sem cookies de sessão); CORS por lista explícita, sem credenciais |
| SSRF | A API não faz pedidos a URLs fornecidas pelo utilizador; fornecedores só por configuração |
| Replay de webhooks | HMAC-SHA256 sobre `timestamp.corpo`, tolerância 300 s, `compare_digest`, deduplicação por `(provider,event_id)` |
| Uploads | Tipo detetado por *magic bytes* (JPEG/PNG), limite de tamanho, resolução mínima, nome gerado (UUID), cifrados em disco (Fernet), sem path traversal |
| Dados sensíveis | Destino de levantamento cifrado e mascarado; segredo MFA cifrado; logs com redação automática; auditoria de acesso a imagens biométricas |
| Configuração | Em `production/staging` a app **recusa arrancar** com segredos por defeito, MOCK ativo, `*` em hosts, etc. |
| Ledger | Imutável (eventos ORM + *triggers* PostgreSQL na migração 0002) |

## Limites conhecidos (não esconder)
- TOTP sem proteção contra reutilização do mesmo código dentro da janela; sem códigos de recuperação MFA.
- Rate limit em memória quando não há Redis (por processo). Limite de corpo por `Content-Length`; corpos *chunked* devem ser limitados pelo Nginx.
- Não há *refresh-token binding* a dispositivo, nem deteção de dispositivo/geolocalização.
- Chave JWT simétrica única (sem rotação automática de `SECRET_KEY`; as chaves de cifra de dados suportam rotação).
- Sem scan antivírus de uploads; sem deteção real de adulteração de documentos.
- Cloudflare WAF, TLS, *backups* e gestão de segredos (Vault/KMS) são responsabilidade da infraestrutura (ver DEPLOYMENT.md).
- Dependências não auditadas (`pip-audit`) nesta entrega.
