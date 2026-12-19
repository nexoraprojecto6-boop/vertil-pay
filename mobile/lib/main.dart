import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import 'core/api_client.dart';
import 'core/config.dart';
import 'screens/auth_screens.dart';
import 'screens/home_shell.dart';
import 'state/auth_state.dart';

void main() {
  WidgetsFlutterBinding.ensureInitialized();
  AppConfig.assertSecure();
  runApp(ChangeNotifierProvider(
    create: (_) => AuthState(ApiClient())..init(),
    child: const VertilApp(),
  ));
}

class VertilApp extends StatelessWidget {
  const VertilApp({super.key});

  @override
  Widget build(BuildContext context) {
    const seed = Color(0xFF0B5FFF);
    return MaterialApp(
      title: 'VERTIL PAY',
      debugShowCheckedModeBanner: false,
      theme: ThemeData(useMaterial3: true, colorSchemeSeed: seed, inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder())),
      darkTheme: ThemeData(useMaterial3: true, colorSchemeSeed: seed, brightness: Brightness.dark, inputDecorationTheme: const InputDecorationTheme(border: OutlineInputBorder())),
      home: Consumer<AuthState>(
        builder: (context, auth, _) => switch (auth.status) {
          AuthStatus.loading => const Scaffold(body: Center(child: CircularProgressIndicator())),
          AuthStatus.unauthenticated => const LoginScreen(),
          AuthStatus.authenticated => const HomeShell(),
        },
      ),
    );
  }
}
