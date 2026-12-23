# Registo em etapas, Google, catálogo e depósito em passos

Extraia na raiz do repositório (substitui ficheiros existentes).

## 1. Variáveis no Render (nada no código)
| Variável | Valor |
|---|---|
| `GOOGLE_CLIENT_ID` | ID de cliente OAuth do Google (ver abaixo) |
| `PHONE_VERIFICATION_MODE` | `demo` (por defeito; sem SMS) |
| `PHONE_DEMO_CODE` | `123456` (ou outro código à sua escolha) |
| `BLOCKED_COUNTRIES` | opcional, JSON: `["CU","IR","KP","SY"]` (defeito). Acrescente países que não quer servir |

O frontend não precisa de variáveis: o ID de cliente do Google chega pelo backend (`GET /api/v1/onboarding/config`).

## 2. Google Cloud (uma vez)
1. console.cloud.google.com → novo projeto → "APIs e serviços" → "Ecrã de consentimento OAuth" (tipo externo, nome da app, email).
2. "Credenciais" → "Criar credenciais" → "ID de cliente OAuth" → tipo **Aplicação Web**.
3. Em "Origens JavaScript autorizadas" acrescente `https://vertil-pay.vercel.app` (e o domínio próprio, quando houver).
4. Copie o ID de cliente (termina em `.apps.googleusercontent.com`) para `GOOGLE_CLIENT_ID` no Render.
Enquanto a app Google estiver em modo "teste", só os emails que adicionar como utilizadores de teste conseguem entrar.

## 3. Depois do deploy (como admin, em "Câmbio e métodos")
1. Carregar catálogo inicial.
2. Definir o câmbio: AOA (por exemplo 1230), MZN, BRL, EUR, CVE e USDT (1.00). USDC é a base e não precisa de taxa.
3. Percorrer o registo com uma conta nova: email ou Google → país → dados → termos → depósito (o telefone é verificado com o código demo).

## O que mudou
- Backend: país de residência, nome/apelido, telefone, nascimento, país de nascimento e termos; login com Google (validado no servidor);
  verificação de telefone em modo demo (interface pronta para um fornecedor SMS); categorias e redes nos métodos; importação em lote.
- Migração `0004_onboarding` (colunas novas em `users`, `payment_methods` e `p2p_orders`, tabela `phone_verifications`).
- Frontend: registo e login com Google, página de onboarding, câmbio no canto (1 USDC = X na moeda do utilizador), depósito em passos,
  perfil com moeda de visualização, `vercel.json` com a política de segurança que o botão do Google exige.

## Não testado
Verificado com compilação Python e TypeScript, e com testes isolados do telefone e da validação do token. Não foi executado contra a base de dados nem no browser.
