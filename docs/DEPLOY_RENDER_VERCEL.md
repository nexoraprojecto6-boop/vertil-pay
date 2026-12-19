# Hospedagem: Render (backend + Postgres) e Vercel (frontend + admin)

## 1. Render
1. Faz push destes ficheiros para o GitHub.
2. Render > New > Blueprint > escolhe o repositório `vertil-pay`.
3. Em Environment do serviço `vertil-api`, preenche as variáveis de `backend/.env.example`
   (segredos JWT, chave de cifra, webhook, etc.). Mantém o fornecedor de pagamentos em `mock`.
4. Espera o deploy. O endereço será `https://vertil-api.onrender.com`
   (se o nome estiver ocupado, a Render acrescenta um sufixo: usa o endereço real).

## 2. Vercel (dois projectos)
1. Add New > Project > repositório `vertil-pay`, **Root Directory = `frontend`**.
2. Repete com **Root Directory = `admin`**.
3. Em `frontend/vercel.json` e `admin/vercel.json`, confirma que o destino aponta para o
   endereço real da Render.

## 3. Testar
    bash scripts/test-hosting.sh https://vertil-api.onrender.com https://O-TEU-FRONTEND.vercel.app

Esperado: 5 OK. Depois, no browser: registo, login e um depósito de teste.

## Limites do plano grátis
- Render: o serviço adormece após 15 min sem tráfego (~1 min a acordar); o Postgres grátis
  expira ao fim de 30 dias e não tem backups; não envia email por SMTP (portas 25/465/587);
  não há worker, por isso o Celery não corre.
- Vercel Hobby: só para uso pessoal e não comercial. Para operar o VERTIL PAY a sério, usa Pro.
- Não coloques segredos no Git.
