import 'dart:async';

import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/idempotency.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

class DepositScreen extends StatefulWidget {
  const DepositScreen({super.key});
  @override
  State<DepositScreen> createState() => _DepositScreenState();
}

class _DepositScreenState extends State<DepositScreen> {
  late Future<List<Wallet>> _wallets;
  final _amount = TextEditingController();
  String? _walletId;
  String _key = newIdempotencyKey();
  Deposit? _deposit;
  Timer? _poll;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _wallets = context.read<AuthState>().api.wallets();
  }

  @override
  void dispose() {
    _poll?.cancel();
    _amount.dispose();
    super.dispose();
  }

  void _startPolling() {
    _poll?.cancel();
    _poll = Timer.periodic(const Duration(seconds: 5), (t) async {
      final d = _deposit;
      if (d == null || d.status != 'PENDING' || !mounted) return t.cancel();
      try {
        final fresh = await context.read<AuthState>().api.deposit(d.id);
        if (mounted) setState(() => _deposit = fresh);
      } catch (_) {/* tenta no próximo ciclo */}
    });
  }

  Future<void> _submit(String walletId) async {
    final amount = parseAmount(_amount.text);
    if (amount == null) return setState(() => _error = 'Introduza um valor positivo com até 2 casas decimais.');
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      final d = await context.read<AuthState>().api.createDeposit(walletId, amount, _key);
      setState(() {
        _deposit = d;
        _key = newIdempotencyKey();
      });
      _amount.clear();
      _startPolling();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Depositar')),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          AsyncBody<List<Wallet>>(
            future: _wallets,
            onRetry: () => setState(() => _wallets = context.read<AuthState>().api.wallets()),
            builder: (wallets) {
              final wid = _walletId ?? (wallets.isNotEmpty ? wallets.first.id : null);
              return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                if (_error != null) Banner2(_error!, kind: BannerKind.error),
                WalletDropdown(wallets: wallets, value: wid, onChanged: (v) => setState(() {
                      _walletId = v;
                      _key = newIdempotencyKey();
                    })),
                gap(),
                TextField(
                  controller: _amount,
                  keyboardType: const TextInputType.numberWithOptions(decimal: true),
                  decoration: const InputDecoration(labelText: 'Montante'),
                  onChanged: (_) => _key = newIdempotencyKey(),
                ),
                gap(16),
                BusyButton(text: 'Criar depósito', busy: _busy, onPressed: wid == null ? null : () => _submit(wid)),
                if (_deposit != null) _result(_deposit!),
              ]);
            },
          ),
        ]),
      );

  Widget _result(Deposit d) => SectionCard(
        title: 'Pedido de depósito',
        child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
          SelectableText('Referência: ${d.reference}'),
          Text('Montante: ${formatMoney(d.amount, d.currency)}'),
          Row(children: [const Text('Estado: '), StatusChip(d.status)]),
          Text('Válido até ${formatDate(d.expiresAt)}'),
          if (d.simulated)
            const Banner2('Ambiente de SIMULAÇÃO (fornecedor MOCK): nenhum pagamento real. O saldo só é creditado quando o fornecedor confirmar.', kind: BannerKind.warn),
          if (d.status == 'COMPLETED') const Banner2('Depósito creditado na sua carteira.', kind: BannerKind.success),
        ]),
      );
}
