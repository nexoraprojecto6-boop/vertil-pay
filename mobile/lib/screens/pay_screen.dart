import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/idempotency.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

final RegExp _uuidRe = RegExp(r'^[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{4}-[0-9a-fA-F]{12}$');

class PayScreen extends StatefulWidget {
  const PayScreen({super.key});
  @override
  State<PayScreen> createState() => _PayScreenState();
}

class _PayScreenState extends State<PayScreen> {
  late Future<List<Wallet>> _wallets;
  final _to = TextEditingController();
  final _amount = TextEditingController();
  final _desc = TextEditingController();
  String? _from;
  String _key = newIdempotencyKey();
  bool _busy = false;
  String? _error, _info;

  @override
  void initState() {
    super.initState();
    _wallets = context.read<AuthState>().api.wallets();
  }

  @override
  void dispose() {
    _to.dispose();
    _amount.dispose();
    _desc.dispose();
    super.dispose();
  }

  Future<void> _submit(String from) async {
    final amount = parseAmount(_amount.text);
    final to = _to.text.trim();
    if (!_uuidRe.hasMatch(to)) return setState(() => _error = 'ID de carteira inválido.');
    if (amount == null) return setState(() => _error = 'Montante inválido.');
    setState(() {
      _busy = true;
      _error = null;
      _info = null;
    });
    try {
      final p = await context.read<AuthState>().api.createPayment({
        'from_wallet_id': from,
        'to_wallet_id': to,
        'amount': amount,
        if (_desc.text.trim().isNotEmpty) 'description': _desc.text.trim(),
      }, _key);
      _key = newIdempotencyKey();
      _to.clear();
      _amount.clear();
      _desc.clear();
      _info = p.status == 'COMPLETED'
          ? 'Pagamento de ${formatMoney(p.amount, p.currency)} concluído. Ref. ${p.reference}'
          : 'Pagamento em revisão manual por segurança; ainda não foi debitado. Ref. ${p.reference}';
      _wallets = context.read<AuthState>().api.wallets();
    } catch (e) {
      _error = errorText(e);
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) {
    final verified = context.watch<AuthState>().user?.identityVerified ?? false;
    return ListView(padding: const EdgeInsets.all(16), children: [
      Text('Pagar', style: Theme.of(context).textTheme.headlineSmall),
      const Text('Pagamentos entre carteiras VERTIL PAY na mesma moeda. Peça ao destinatário o ID da carteira.'),
      if (!verified) const Banner2('Precisa de verificar a identidade (Conta → Identidade).', kind: BannerKind.warn),
      if (_error != null) Banner2(_error!, kind: BannerKind.error),
      if (_info != null) Banner2(_info!, kind: BannerKind.success),
      AsyncBody<List<Wallet>>(
        future: _wallets,
        onRetry: () => setState(() => _wallets = context.read<AuthState>().api.wallets()),
        builder: (wallets) {
          final from = _from ?? (wallets.isNotEmpty ? wallets.first.id : null);
          return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
            gap(),
            WalletDropdown(wallets: wallets, value: from, labelText: 'Pagar a partir de', onChanged: (v) => setState(() {
                  _from = v;
                  _key = newIdempotencyKey();
                })),
            gap(),
            TextField(controller: _to, autocorrect: false, decoration: const InputDecoration(labelText: 'ID da carteira do destinatário'), onChanged: (_) => _key = newIdempotencyKey()),
            gap(),
            TextField(controller: _amount, keyboardType: const TextInputType.numberWithOptions(decimal: true), decoration: const InputDecoration(labelText: 'Montante'), onChanged: (_) => _key = newIdempotencyKey()),
            gap(),
            TextField(controller: _desc, maxLength: 140, decoration: const InputDecoration(labelText: 'Descrição (opcional)'), onChanged: (_) => _key = newIdempotencyKey()),
            gap(8),
            BusyButton(text: 'Pagar', busy: _busy, onPressed: (!verified || from == null) ? null : () => _submit(from)),
          ]);
        },
      ),
    ]);
  }
}
