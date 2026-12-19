import 'api_client.dart';
import 'models.dart';

/// Fachada tipada sobre a API /api/v1 do backend.
class VertilApi {
  VertilApi(this.c);
  final ApiClient c;

  Map<String, dynamic> _m(dynamic v) => v as Map<String, dynamic>;

  // ---- auth
  Future<void> register(Map<String, dynamic> body) => c.post('/auth/register', body: body, auth: false);
  Future<void> verifyEmail(String token) => c.post('/auth/verify-email', body: {'token': token}, auth: false);
  Future<Map<String, dynamic>> login(String email, String password, {String? mfa}) async => _m(await c.post(
      '/auth/login',
      body: {'email': email, 'password': password, if (mfa != null && mfa.isNotEmpty) 'mfa_code': mfa},
      auth: false));
  Future<void> logout() => c.post('/auth/logout');
  Future<void> forgot(String email) => c.post('/auth/password/forgot', body: {'email': email}, auth: false);
  Future<void> reset(String token, String pwd) =>
      c.post('/auth/password/reset', body: {'token': token, 'new_password': pwd}, auth: false);
  Future<void> changePassword(String cur, String next) =>
      c.post('/auth/password/change', body: {'current_password': cur, 'new_password': next});
  Future<Map<String, dynamic>> mfaSetup() async => _m(await c.post('/auth/mfa/setup'));
  Future<void> mfaEnable(String code) => c.post('/auth/mfa/enable', body: {'code': code});

  // ---- utilizador
  Future<AppUser> me() async => AppUser.fromJson(_m(await c.get('/users/me')));
  Future<void> updateProfile(String name, String? phone) =>
      c.patch('/users/me', body: {'full_name': name, if (phone != null && phone.isNotEmpty) 'phone': phone});
  Future<List<SessionInfo>> sessions() async =>
      (await c.get('/users/me/sessions') as List).map((e) => SessionInfo.fromJson(_m(e))).toList();
  Future<void> revokeSession(String id) => c.delete('/users/me/sessions/$id');

  // ---- carteiras / operações
  Future<List<Wallet>> wallets() async =>
      (await c.get('/wallets') as List).map((e) => Wallet.fromJson(_m(e))).toList();
  Future<Wallet> createWallet(String currency) async =>
      Wallet.fromJson(_m(await c.post('/wallets', body: {'currency': currency})));
  Future<Deposit> createDeposit(String walletId, String amount, String key) async => Deposit.fromJson(
      _m(await c.post('/deposits', body: {'wallet_id': walletId, 'amount': amount}, idempotencyKey: key)));
  Future<Deposit> deposit(String id) async => Deposit.fromJson(_m(await c.get('/deposits/$id')));
  Future<Withdrawal> createWithdrawal(Map<String, dynamic> body, String key) async =>
      Withdrawal.fromJson(_m(await c.post('/withdrawals', body: body, idempotencyKey: key)));
  Future<PageResult<Withdrawal>> withdrawals(int page) async => PageResult.fromJson(
      _m(await c.get('/withdrawals', query: {'page': '$page', 'page_size': '10'})), Withdrawal.fromJson);
  Future<void> cancelWithdrawal(String id) => c.post('/withdrawals/$id/cancel');
  Future<void> contestWithdrawal(String id, String reason) =>
      c.post('/withdrawals/$id/contest', body: {'reason': reason});
  Future<Payment> createPayment(Map<String, dynamic> body, String key) async =>
      Payment.fromJson(_m(await c.post('/payments', body: body, idempotencyKey: key)));
  Future<PageResult<Txn>> transactions({int page = 1, String? walletId, String? type}) async =>
      PageResult.fromJson(
          _m(await c.get('/transactions', query: {
            'page': '$page',
            'page_size': '15',
            if (walletId != null) 'wallet_id': walletId,
            if (type != null) 'type': type,
          })),
          Txn.fromJson);

  // ---- identidade
  Future<IdentityInfo?> identityStatus() async {
    final r = await c.get('/identity/status');
    return r == null ? null : IdentityInfo.fromJson(_m(r));
  }

  Future<void> identityConsent() => c.post('/identity/consent', body: {'accepted': true});
  Future<void> identityUpload(String kind, String docType, String path) =>
      c.uploadFile('/identity/documents', {'kind': kind, 'document_type': docType}, 'file', path);
  Future<void> identitySubmit() => c.post('/identity/submit');
}
