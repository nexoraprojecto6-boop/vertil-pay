import 'dart:async';
import 'dart:convert';
import 'dart:io';

import 'package:flutter_secure_storage/flutter_secure_storage.dart';
import 'package:http/http.dart' as http;
import 'package:http_parser/http_parser.dart';

import 'config.dart';

class ApiException implements Exception {
  final int status;
  final String code;
  final String message;
  final dynamic details;
  final String? requestId;
  ApiException(this.status, this.code, this.message, {this.details, this.requestId});

  /// Texto para o utilizador (inclui a referência do pedido para o suporte).
  String get display {
    var extra = '';
    if (code == 'WEAK_PASSWORD' && details is List) {
      extra = ' Requisitos em falta: ${(details as List).join(', ')}.';
    }
    final ref = requestId == null ? '' : ' (ref. ${requestId!.substring(0, requestId!.length < 8 ? requestId!.length : 8)})';
    return '$message$extra$ref';
  }

  @override
  String toString() => 'ApiException($status, $code)';
}

String errorText(Object e) => e is ApiException ? e.display : 'Ocorreu um erro inesperado.';

/// Cliente HTTP. Access token só em memória; refresh token no Keychain/Keystore (flutter_secure_storage).
class ApiClient {
  ApiClient({http.Client? client, FlutterSecureStorage? storage})
      : _client = client ?? http.Client(),
        _storage = storage ??
            const FlutterSecureStorage(
              aOptions: AndroidOptions(encryptedSharedPreferences: true),
              iOptions: IOSOptions(accessibility: KeychainAccessibility.first_unlock_this_device),
            );

  static const _rtKey = 'vertil.rt';
  static const _timeout = Duration(seconds: 20);
  final http.Client _client;
  final FlutterSecureStorage _storage;
  String? _access;
  Future<bool>? _refreshing;
  void Function()? onSessionExpired;

  Future<bool> hasRefresh() async => (await _storage.read(key: _rtKey)) != null;

  Future<void> setTokens(String access, String refresh) async {
    _access = access;
    await _storage.write(key: _rtKey, value: refresh);
  }

  Future<void> clearTokens() async {
    _access = null;
    await _storage.delete(key: _rtKey);
  }

  /// Um único refresh em simultâneo (o refresh token roda a cada uso; reutilização revoga a sessão).
  Future<bool> refresh() => _refreshing ??= _doRefresh().whenComplete(() => _refreshing = null);

  Future<bool> _doRefresh() async {
    final rt = await _storage.read(key: _rtKey);
    if (rt == null) return false;
    try {
      final res = await _client
          .post(Uri.parse('${AppConfig.apiBase}/auth/refresh'),
              headers: {'Content-Type': 'application/json'}, body: jsonEncode({'refresh_token': rt}))
          .timeout(_timeout);
      if (res.statusCode != 200) {
        await clearTokens();
        return false;
      }
      final j = jsonDecode(utf8.decode(res.bodyBytes)) as Map<String, dynamic>;
      await setTokens(j['access_token'] as String, j['refresh_token'] as String);
      return true;
    } catch (_) {
      return false; // erro de rede: mantém o token para tentar mais tarde
    }
  }

  Future<dynamic> get(String path, {Map<String, String>? query}) => request('GET', path, query: query);
  Future<dynamic> post(String path, {Object? body, String? idempotencyKey, bool auth = true}) =>
      request('POST', path, body: body, idempotencyKey: idempotencyKey, auth: auth);
  Future<dynamic> patch(String path, {Object? body}) => request('PATCH', path, body: body);
  Future<dynamic> delete(String path) => request('DELETE', path);

  Future<dynamic> request(String method, String path,
      {Object? body, Map<String, String>? query, String? idempotencyKey, bool auth = true, bool retried = false}) async {
    var uri = Uri.parse('${AppConfig.apiBase}$path');
    if (query != null && query.isNotEmpty) uri = uri.replace(queryParameters: query);
    final req = http.Request(method, uri)..headers['Accept'] = 'application/json';
    if (body != null) {
      req.headers['Content-Type'] = 'application/json';
      req.body = jsonEncode(body);
    }
    if (idempotencyKey != null) req.headers['Idempotency-Key'] = idempotencyKey;
    if (auth && _access != null) req.headers['Authorization'] = 'Bearer $_access';
    final res = await _send(req);
    if (res.statusCode == 401 && auth && !retried && await hasRefresh()) {
      if (await refresh()) {
        return request(method, path,
            body: body, query: query, idempotencyKey: idempotencyKey, auth: auth, retried: true);
      }
      onSessionExpired?.call();
    }
    return _decode(res);
  }

  /// Upload de imagem (multipart) para /identity/documents.
  Future<dynamic> uploadFile(String path, Map<String, String> fields, String fileField, String filePath,
      {bool retried = false}) async {
    final req = http.MultipartRequest('POST', Uri.parse('${AppConfig.apiBase}$path'))
      ..headers['Accept'] = 'application/json'
      ..fields.addAll(fields);
    if (_access != null) req.headers['Authorization'] = 'Bearer $_access';
    final lower = filePath.toLowerCase();
    final type = lower.endsWith('.png') ? MediaType('image', 'png') : MediaType('image', 'jpeg');
    req.files.add(await http.MultipartFile.fromPath(fileField, filePath, contentType: type));
    final res = await _send(req);
    if (res.statusCode == 401 && !retried && await hasRefresh()) {
      if (await refresh()) return uploadFile(path, fields, fileField, filePath, retried: true);
      onSessionExpired?.call();
    }
    return _decode(res);
  }

  Future<http.Response> _send(http.BaseRequest req) async {
    try {
      final streamed = await _client.send(req).timeout(_timeout);
      return await http.Response.fromStream(streamed);
    } on TimeoutException {
      throw ApiException(0, 'NETWORK_ERROR', 'O servidor demorou demasiado a responder.');
    } on SocketException {
      throw ApiException(0, 'NETWORK_ERROR', 'Sem ligação ao servidor. Verifique a sua rede.');
    } on http.ClientException {
      throw ApiException(0, 'NETWORK_ERROR', 'Sem ligação ao servidor. Verifique a sua rede.');
    }
  }

  dynamic _decode(http.Response res) {
    final text = utf8.decode(res.bodyBytes);
    dynamic data;
    if (text.isNotEmpty) {
      try {
        data = jsonDecode(text);
      } catch (_) {
        data = null;
      }
    }
    if (res.statusCode >= 200 && res.statusCode < 300) return data;
    final err = (data is Map ? data['error'] : null) as Map?;
    throw ApiException(res.statusCode, (err?['code'] ?? 'HTTP_ERROR').toString(),
        (err?['message'] ?? 'Erro ${res.statusCode}').toString(),
        details: err?['details'], requestId: err?['request_id'] as String?);
  }
}
