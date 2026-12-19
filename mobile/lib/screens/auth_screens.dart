import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

class _AuthScaffold extends StatelessWidget {
  const _AuthScaffold({required this.title, required this.children});
  final String title;
  final List<Widget> children;
  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: Text(title)),
        body: SafeArea(
          child: Center(
            child: SingleChildScrollView(
              padding: const EdgeInsets.all(20),
              child: ConstrainedBox(
                constraints: const BoxConstraints(maxWidth: 420),
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: children),
              ),
            ),
          ),
        ),
      );
}

class LoginScreen extends StatefulWidget {
  const LoginScreen({super.key});
  @override
  State<LoginScreen> createState() => _LoginScreenState();
}

class _LoginScreenState extends State<LoginScreen> {
  final _email = TextEditingController();
  final _pwd = TextEditingController();
  final _mfa = TextEditingController();
  bool _needMfa = false, _busy = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().login(_email.text.trim(), _pwd.text, mfa: _mfa.text.trim());
    } on ApiException catch (e) {
      if (e.code == 'MFA_REQUIRED') {
        setState(() => _needMfa = true);
      } else {
        setState(() => _error = e.display);
      }
    } finally {
      _pwd.clear();
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  void dispose() {
    _email.dispose();
    _pwd.dispose();
    _mfa.dispose();
    super.dispose();
  }

  @override
  Widget build(BuildContext context) => _AuthScaffold(title: 'VERTIL PAY', children: [
        Text('Entrar', style: Theme.of(context).textTheme.headlineSmall),
        gap(),
        if (_error != null) Banner2(_error!, kind: BannerKind.error),
        if (_needMfa) const Banner2('Introduza o código de 6 dígitos da sua aplicação de autenticação.'),
        TextField(controller: _email, keyboardType: TextInputType.emailAddress, autofillHints: const [AutofillHints.username], decoration: const InputDecoration(labelText: 'Email')),
        gap(),
        TextField(controller: _pwd, obscureText: true, autofillHints: const [AutofillHints.password], decoration: const InputDecoration(labelText: 'Palavra-passe')),
        if (_needMfa) ...[
          gap(),
          TextField(controller: _mfa, keyboardType: TextInputType.number, maxLength: 6, decoration: const InputDecoration(labelText: 'Código MFA')),
        ],
        gap(20),
        BusyButton(text: 'Entrar', busy: _busy, onPressed: _submit),
        TextButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const ForgotScreen())), child: const Text('Esqueci-me da palavra-passe')),
        TextButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const RegisterScreen())), child: const Text('Criar conta')),
      ]);
}

class RegisterScreen extends StatefulWidget {
  const RegisterScreen({super.key});
  @override
  State<RegisterScreen> createState() => _RegisterScreenState();
}

class _RegisterScreenState extends State<RegisterScreen> {
  final _name = TextEditingController();
  final _email = TextEditingController();
  final _phone = TextEditingController();
  final _pwd = TextEditingController();
  final _pwd2 = TextEditingController();
  bool _busy = false, _sent = false;
  String? _error;

  Future<void> _submit() async {
    if (_pwd.text != _pwd2.text) return setState(() => _error = 'As palavras-passe não coincidem.');
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().api.register({
        'email': _email.text.trim(),
        'password': _pwd.text,
        'full_name': _name.text.trim(),
        'country': 'AO',
        if (_phone.text.trim().isNotEmpty) 'phone': _phone.text.trim(),
      });
      setState(() => _sent = true);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    if (_sent) {
      return _AuthScaffold(title: 'Verifique o email', children: [
        Banner2('Se os dados forem válidos, enviámos um código de confirmação para ${_email.text.trim()}.', kind: BannerKind.success),
        gap(),
        BusyButton(text: 'Introduzir código', onPressed: () => Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const VerifyEmailScreen()))),
      ]);
    }
    return _AuthScaffold(title: 'Criar conta', children: [
      if (_error != null) Banner2(_error!, kind: BannerKind.error),
      TextField(controller: _name, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Nome completo')),
      gap(),
      TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: 'Email')),
      gap(),
      TextField(controller: _phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Telefone (opcional)')),
      gap(),
      TextField(controller: _pwd, obscureText: true, decoration: const InputDecoration(labelText: 'Palavra-passe', helperText: 'Mínimo 10 caracteres, com maiúscula, minúscula e dígito.')),
      gap(),
      TextField(controller: _pwd2, obscureText: true, decoration: const InputDecoration(labelText: 'Confirmar palavra-passe')),
      gap(20),
      BusyButton(text: 'Criar conta', busy: _busy, onPressed: _submit),
    ]);
  }
}

class VerifyEmailScreen extends StatefulWidget {
  const VerifyEmailScreen({super.key});
  @override
  State<VerifyEmailScreen> createState() => _VerifyEmailScreenState();
}

class _VerifyEmailScreenState extends State<VerifyEmailScreen> {
  final _token = TextEditingController();
  bool _busy = false, _done = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().api.verifyEmail(_token.text.trim());
      setState(() => _done = true);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => _AuthScaffold(title: 'Confirmar email', children: [
        if (_error != null) Banner2(_error!, kind: BannerKind.error),
        if (_done) const Banner2('Email confirmado. Já pode entrar.', kind: BannerKind.success),
        TextField(controller: _token, decoration: const InputDecoration(labelText: 'Código recebido por email')),
        gap(20),
        if (_done)
          BusyButton(text: 'Ir para o login', onPressed: () => Navigator.popUntil(context, (r) => r.isFirst))
        else
          BusyButton(text: 'Confirmar', busy: _busy, onPressed: _submit),
      ]);
}

class ForgotScreen extends StatefulWidget {
  const ForgotScreen({super.key});
  @override
  State<ForgotScreen> createState() => _ForgotScreenState();
}

class _ForgotScreenState extends State<ForgotScreen> {
  final _email = TextEditingController();
  bool _busy = false, _sent = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().api.forgot(_email.text.trim());
      setState(() => _sent = true);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => _AuthScaffold(title: 'Recuperar palavra-passe', children: [
        if (_error != null) Banner2(_error!, kind: BannerKind.error),
        if (_sent) const Banner2('Se o email existir, enviámos instruções de recuperação.', kind: BannerKind.success),
        TextField(controller: _email, keyboardType: TextInputType.emailAddress, decoration: const InputDecoration(labelText: 'Email')),
        gap(20),
        BusyButton(text: 'Enviar', busy: _busy, onPressed: _submit),
        if (_sent) TextButton(onPressed: () => Navigator.pushReplacement(context, MaterialPageRoute(builder: (_) => const ResetScreen())), child: const Text('Já tenho o código')),
      ]);
}

class ResetScreen extends StatefulWidget {
  const ResetScreen({super.key});
  @override
  State<ResetScreen> createState() => _ResetScreenState();
}

class _ResetScreenState extends State<ResetScreen> {
  final _token = TextEditingController();
  final _pwd = TextEditingController();
  bool _busy = false, _done = false;
  String? _error;

  Future<void> _submit() async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().api.reset(_token.text.trim(), _pwd.text);
      setState(() => _done = true);
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      _pwd.clear();
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => _AuthScaffold(title: 'Nova palavra-passe', children: [
        if (_error != null) Banner2(_error!, kind: BannerKind.error),
        if (_done) const Banner2('Palavra-passe alterada. Já pode entrar.', kind: BannerKind.success),
        TextField(controller: _token, decoration: const InputDecoration(labelText: 'Código recebido por email')),
        gap(),
        TextField(controller: _pwd, obscureText: true, decoration: const InputDecoration(labelText: 'Nova palavra-passe')),
        gap(20),
        if (_done)
          BusyButton(text: 'Ir para o login', onPressed: () => Navigator.popUntil(context, (r) => r.isFirst))
        else
          BusyButton(text: 'Alterar', busy: _busy, onPressed: _submit),
      ]);
}
