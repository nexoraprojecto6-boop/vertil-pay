# VERTIL PAY — App móvel (Fase 3)

Flutter (Dart 3, Material 3) para Android e iOS. Consome a mesma API `/api/v1` do backend (ver `docs/API.md`). Paridade funcional com o frontend Web, **exceto o painel administrativo** (fase seguinte).

## Funcionalidades
Registo, confirmação de email, login com MFA, recuperação de palavra-passe · Início (saldos, últimos movimentos, aviso de identidade) · Carteiras (criar USD/AOA, copiar ID para receber) · Depósito (acompanha o estado) · Levantamentos (pedido, histórico, cancelar, contestar) · Pagamentos entre carteiras · Movimentos (filtro por tipo, "carregar mais") · Verificação de identidade com **câmara** (documento e selfie com câmara frontal) · Conta e segurança (perfil, palavra-passe, MFA TOTP, sessões ativas).

## ⚠️ Estado de verificação
**Este código NUNCA foi compilado, analisado nem executado.** O ambiente onde foi escrito não tem Flutter/Dart (e não consegue descarregar o SDK). Espere erros de compilação ou de `flutter analyze` a corrigir na primeira execução. O teste `test/money_test.dart` também não foi corrido. Não existem as pastas `android/` e `ios/` (são geradas por `flutter create`).

## Primeira execução
```bash
cd mobile
flutter create --org ao.vertil --project-name vertil_pay --platforms android,ios .   # gera android/ e ios/ SEM tocar em lib/ e pubspec.yaml
# aplicar os ajustes de platform_setup/ (permissões de câmara, minSdk 23, HTTP só em debug)
flutter pub get
flutter analyze && flutter test
flutter run --dart-define=API_BASE_URL=http://10.0.2.2:8000/api/v1      # emulador Android → backend local
# iOS simulador: --dart-define=API_BASE_URL=http://localhost:8000/api/v1
# dispositivo físico: use o IP da máquina ou um túnel HTTPS
```
Se `flutter create` sobrescrever `test/widget_test.dart`, apague-o (referencia um `MyApp` que não existe). Se criar `lib/main.dart` de exemplo, mantenha o nosso (use `git checkout`/restaure do ZIP).

## Build de produção
```bash
flutter build appbundle --release --obfuscate --split-debug-info=build/symbols --dart-define=API_BASE_URL=https://api.exemplo.ao/api/v1
flutter build ipa --release --obfuscate --split-debug-info=build/symbols --dart-define=API_BASE_URL=https://api.exemplo.ao/api/v1
```
Em release a app **recusa arrancar** se `API_BASE_URL` não for HTTPS.

## Segurança
- Refresh token no **Keychain (iOS) / Keystore cifrado (Android)** via `flutter_secure_storage`; access token só em memória. Renovação automática com *single-flight* (a rotação do backend revoga a sessão se um refresh token for reutilizado).
- Dinheiro sempre como `String` (nunca `double`). `Idempotency-Key` UUID v4 por operação, renovada quando os dados mudam ou após sucesso.
- HTTPS obrigatório em release; cleartext só em debug (ver `platform_setup/`).
- Mensagens de erro mostram o `request_id` para suporte. Nada sensível é registado em logs (sem `print`).
- Fotografias de identidade: não são guardadas pela app (enviadas e descartadas pelo `image_picker` cache do SO — limpeza explícita por fazer).

## Limitações conhecidas / por fazer
- Sem *certificate pinning*, sem deteção de root/jailbreak, sem bloqueio por biometria local (`local_auth`) nem proteção contra capturas de ecrã nos ecrãs sensíveis (`FLAG_SECURE`).
- Sem notificações push (o backend ainda não as envia), sem modo offline, sem i18n além de português (pt-AO), sem QR code para MFA (mostra a chave), sem ícone/splash personalizados.
- A camada de liveness real depende do fornecedor de identidade (hoje MOCK); a app só captura imagens.
- Testes: apenas `money_test.dart`; faltam testes de widgets e de integração.
- Atrás de proxy, definir `TRUST_PROXY_HEADERS=true` no backend (rate limit por IP).
