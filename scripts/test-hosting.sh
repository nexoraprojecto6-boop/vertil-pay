#!/usr/bin/env bash
# Teste rápido da hospedagem.
# Uso: bash scripts/test-hosting.sh https://vertil-api.onrender.com https://o-teu-frontend.vercel.app
API="${1:?uso: bash scripts/test-hosting.sh URL_DA_API URL_DO_WEB}"
WEB="${2:?uso: bash scripts/test-hosting.sh URL_DA_API URL_DO_WEB}"
ok=0; falhas=0

code() { curl -s -o /dev/null --max-time 120 -w "%{http_code}" "$1"; }

check() {  # nome esperado obtido
  if [ "$2" = "$3" ]; then echo "OK     $1 ($3)"; ok=$((ok+1))
  else echo "FALHA  $1 (esperado $2, obtido $3)"; falhas=$((falhas+1)); fi
}

echo "A acordar a API (o primeiro pedido pode demorar ~1 minuto)..."
check "API directa /api/v1/health"      200 "$(code "$API/api/v1/health")"
check "Proxy Vercel -> API"             200 "$(code "$WEB/api/v1/health")"
check "SPA: rota do frontend"           200 "$(code "$WEB/dashboard")"
check "Rota privada sem login"          401 "$(code "$WEB/api/v1/users/me")"

cc="$(curl -sI --max-time 60 "$WEB/api/v1/users/me" | tr -d '\r' | grep -i '^cache-control' || true)"
if echo "$cc" | grep -qi "no-store"; then
  echo "OK     Cache-Control no-store"; ok=$((ok+1))
else
  echo "FALHA  Cache-Control sem no-store (${cc:-ausente})"; falhas=$((falhas+1))
fi

echo "---"; echo "$ok OK, $falhas falhas"
[ "$falhas" -eq 0 ]
