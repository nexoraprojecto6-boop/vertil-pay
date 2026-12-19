import 'package:flutter/foundation.dart';

import '../core/api_client.dart';
import '../core/models.dart';
import '../core/services.dart';

enum AuthStatus { loading, unauthenticated, authenticated }

class AuthState extends ChangeNotifier {
  AuthState(this.client) : api = VertilApi(client) {
    client.onSessionExpired = _expired;
  }
  final ApiClient client;
  final VertilApi api;
  AppUser? user;
  AuthStatus status = AuthStatus.loading;

  Future<void> init() async {
    try {
      if (await client.hasRefresh() && await client.refresh()) {
        user = await api.me();
        status = AuthStatus.authenticated;
      } else {
        status = AuthStatus.unauthenticated;
      }
    } catch (_) {
      status = AuthStatus.unauthenticated;
    }
    notifyListeners();
  }

  Future<void> login(String email, String password, {String? mfa}) async {
    final r = await api.login(email, password, mfa: mfa);
    await client.setTokens(r['access_token'] as String, r['refresh_token'] as String);
    user = await api.me();
    status = AuthStatus.authenticated;
    notifyListeners();
  }

  Future<void> logout() async {
    try {
      await api.logout();
    } catch (_) {/* sessão pode já ter expirado */}
    await client.clearTokens();
    user = null;
    status = AuthStatus.unauthenticated;
    notifyListeners();
  }

  Future<void> reloadUser() async {
    user = await api.me();
    notifyListeners();
  }

  void _expired() {
    client.clearTokens();
    user = null;
    status = AuthStatus.unauthenticated;
    notifyListeners();
  }
}
