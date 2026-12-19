import 'package:flutter/foundation.dart';

class AppConfig {
  /// Definir no build: --dart-define=API_BASE_URL=https://api.exemplo.ao/api/v1
  /// Por defeito: emulador Android -> backend na máquina anfitriã.
  static const String apiBase =
      String.fromEnvironment('API_BASE_URL', defaultValue: 'http://10.0.2.2:8000/api/v1');

  /// Em release a ligação TEM de ser HTTPS.
  static void assertSecure() {
    if (kReleaseMode && !apiBase.startsWith('https://')) {
      throw StateError('API_BASE_URL tem de usar HTTPS em builds de produção.');
    }
  }

  static const supportedCurrencies = ['AOA', 'USD']; // espelha SUPPORTED_CURRENCIES do backend
}
