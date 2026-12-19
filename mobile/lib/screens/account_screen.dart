import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';
import 'identity_screen.dart';

class AccountScreen extends StatefulWidget {
  const AccountScreen({super.key});
  @override
  State<AccountScreen> createState() => _AccountScreenState();
}

class _AccountScreenState extends State<AccountScreen> {
  late TextEditingController _name;
  late TextEditingController _phone;
  final _cur = TextEditingController();
  final _next = TextEditingController();
  final _mfaCode = TextEditingController();
  late Future<List<SessionInfo>> _sessions;
  String? _mfaSecret;
  String? _error, _info;
  bool _busy = false;

  @override
  void initState() {
    super.initState();
    final u = context.read<AuthState>().user!;
    _name = TextEditingController(text: u.fullName);
    _phone = TextEditingController(text: u.phone ?? '');
    _sessions = context.read<AuthState>().api.sessions();
  }

  @override
  void dispose() {
    _name.dispose();
    _phone.dispose();
    _cur.dispose();
    _next.dispose();
    _mfaCode.dispose();
    super.dispose();
  }

  Future<void> _run(Future<void> Function() fn, String ok) async {
    setState(() {
      _busy = true;
      _error = null;
      _info = null;
    });
    try {
      await fn();
      _info = ok;
    } catch (e) {
      _error = errorText(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  void _reloadSessions() => setState(() => _sessions = context.read<AuthState>().api.sessions());

  @override
  Widget build(BuildContext context) {
    final auth = context.watch<AuthState>();
    final api = auth.api;
    final user = auth.user!;
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Conta e segurança', style: Theme.of(context).textTheme.headlineSmall),
      Text(user.email),
      if (_error != null) Banner2(_error!, kind: BannerKind.error),
      if (_info != null) Banner2(_info!, kind: BannerKind.success),
      SectionCard(
        title: 'Identidade',
        child: Row(children: [
          Expanded(child: Text(user.identityVerified ? 'Verificada' : 'Por verificar (${user.identityStatus})')),
          OutlinedButton(onPressed: () => Navigator.push(context, MaterialPageRoute(builder: (_) => const IdentityScreen())), child: const Text('Abrir')),
        ]),
      ),
      SectionCard(
        title: 'Perfil',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(controller: _name, decoration: const InputDecoration(labelText: 'Nome completo')),
          gap(),
          TextField(controller: _phone, keyboardType: TextInputType.phone, decoration: const InputDecoration(labelText: 'Telefone')),
          gap(),
          BusyButton(text: 'Guardar', busy: _busy, onPressed: () => _run(() async {
                await api.updateProfile(_name.text.trim(), _phone.text.trim());
                await auth.reloadUser();
              }, 'Perfil atualizado.')),
        ]),
      ),
      SectionCard(
        title: 'Alterar palavra-passe',
        child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
          TextField(controller: _cur, obscureText: true, decoration: const InputDecoration(labelText: 'Palavra-passe atual')),
          gap(),
          TextField(controller: _next, obscureText: true, decoration: const InputDecoration(labelText: 'Nova palavra-passe', helperText: 'Mínimo 10 caracteres, com maiúscula, minúscula e dígito.')),
          gap(),
          BusyButton(text: 'Alterar', busy: _busy, onPressed: () async {
            await _run(() => api.changePassword(_cur.text, _next.text), 'Palavra-passe alterada. As outras sessões foram terminadas.');
            _cur.clear();
            _next.clear();
            _reloadSessions();
          }),
        ]),
      ),
      SectionCard(
        title: 'Autenticação em dois passos (MFA)',
        child: user.mfaEnabled
            ? const Text('MFA ativo.')
            : (_mfaSecret == null
                ? BusyButton(text: 'Configurar MFA', busy: _busy, onPressed: () async {
                    try {
                      final r = await api.mfaSetup();
                      setState(() => _mfaSecret = r['secret'] as String);
                    } catch (e) {
                      setState(() => _error = errorText(e));
                    }
                  })
                : Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                    const Text('Adicione esta chave à sua aplicação de autenticação e introduza o código gerado.'),
                    SelectableText(_mfaSecret!, style: const TextStyle(fontFamily: 'monospace', fontSize: 16)),
                    const Text('Guarde-a em segurança; não será mostrada novamente.'),
                    TextField(controller: _mfaCode, keyboardType: TextInputType.number, maxLength: 6, decoration: const InputDecoration(labelText: 'Código de 6 dígitos')),
                    BusyButton(text: 'Ativar', busy: _busy, onPressed: () async {
                      await _run(() async {
                        await api.mfaEnable(_mfaCode.text.trim());
                        await auth.reloadUser();
                      }, 'MFA ativado.');
                      if (mounted && context.read<AuthState>().user!.mfaEnabled) setState(() => _mfaSecret = null);
                    }),
                  ])),
      ),
      SectionCard(
        title: 'Sessões ativas',
        child: AsyncBody<List<SessionInfo>>(
          future: _sessions,
          onRetry: _reloadSessions,
          builder: (list) => Column(children: [
            for (final s in list)
              ListTile(
                contentPadding: EdgeInsets.zero,
                title: Text(s.current ? 'Esta sessão' : (s.userAgent ?? 'Dispositivo desconhecido')),
                subtitle: Text('IP ${s.ip ?? '—'} · ${formatDate(s.lastSeenAt)}'),
                trailing: s.current
                    ? null
                    : TextButton(
                        onPressed: () async {
                          await _run(() => api.revokeSession(s.id), 'Sessão terminada.');
                          _reloadSessions();
                        },
                        child: const Text('Terminar')),
              ),
          ]),
        ),
      ),
      gap(),
      OutlinedButton.icon(icon: const Icon(Icons.logout), label: const Text('Terminar sessão'), onPressed: () => auth.logout()),
    ]);
  }
}
