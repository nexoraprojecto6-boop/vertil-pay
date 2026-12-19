import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/idempotency.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

class WithdrawalsScreen extends StatefulWidget {
  const WithdrawalsScreen({super.key});
  @override
  State<WithdrawalsScreen> createState() => _WithdrawalsScreenState();
}

class _WithdrawalsScreenState extends State<WithdrawalsScreen> {
  late Future<(List<Wallet>, PageResult<Withdrawal>)> _future;
  final _amount = TextEditingController();
  final _iban = TextEditingController();
  final _holder = TextEditingController();
  String? _walletId;
  String _key = newIdempotencyKey();
  bool _busy = false;
  String? _error, _info;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<(List<Wallet>, PageResult<Withdrawal>)> _load() async {
    final api = context.read<AuthState>().api;
    return (await api.wallets(), await api.withdrawals(1));
  }

  void _reload() => setState(() => _future = _load());

  @override
  void dispose() {
    _amount.dispose();
    _iban.dispose();
    _holder.dispose();
    super.dispose();
  }

  Future<void> _submit(String walletId) async {
    final amount = parseAmount(_amount.text);
    if (amount == null) return setState(() => _error = 'Montante inválido.');
    setState(() {
      _busy = true;
      _error = null;
      _info = null;
    });
    try {
      final w = await context.read<AuthState>().api.createWithdrawal(
          {'wallet_id': walletId, 'amount': amount, 'iban': _iban.text.trim(), 'holder_name': _holder.text.trim()}, _key);
      _key = newIdempotencyKey();
      _amount.clear();
      _iban.clear();
      _holder.clear();
      _info = w.status == 'PENDING_REVIEW'
          ? 'Pedido em revisão manual por segurança. Os fundos ficam reservados até à decisão. Ref. ${w.reference}'
          : 'Pedido enviado para processamento. Ref. ${w.reference}';
      _reload();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  Future<void> _act(Future<void> Function() fn, String ok) async {
    try {
      await fn();
      if (mounted) snack(context, ok);
      _reload();
    } catch (e) {
      if (mounted) snack(context, errorText(e));
    }
  }

  Future<void> _contest(Withdrawal w) async {
    final ctrl = TextEditingController();
    final reason = await showDialog<String>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Contestar recusa'),
        content: TextField(controller: ctrl, maxLines: 3, decoration: const InputDecoration(labelText: 'Motivo')),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx), child: const Text('Fechar')),
          FilledButton(onPressed: () => Navigator.pop(ctx, ctrl.text.trim()), child: const Text('Enviar')),
        ],
      ),
    );
    ctrl.dispose();
    if (reason != null && reason.length >= 3 && mounted) {
      await _act(() => context.read<AuthState>().api.contestWithdrawal(w.id, reason), 'Contestação enviada para revisão.');
    }
  }

  Future<void> _cancel(Withdrawal w) async {
    final ok = await showDialog<bool>(
      context: context,
      builder: (ctx) => AlertDialog(
        title: const Text('Cancelar levantamento?'),
        content: const Text('Os fundos reservados serão libertados.'),
        actions: [
          TextButton(onPressed: () => Navigator.pop(ctx, false), child: const Text('Não')),
          FilledButton(onPressed: () => Navigator.pop(ctx, true), child: const Text('Cancelar levantamento')),
        ],
      ),
    );
    if (ok == true && mounted) {
      await _act(() => context.read<AuthState>().api.cancelWithdrawal(w.id), 'Levantamento cancelado.');
    }
  }

  @override
  Widget build(BuildContext context) {
    final verified = context.watch<AuthState>().user?.identityVerified ?? false;
    return Scaffold(
      appBar: AppBar(title: const Text('Levantamentos')),
      body: ListView(padding: const EdgeInsets.all(16), children: [
        if (!verified) const Banner2('Precisa de verificar a identidade antes de levantar (separador Conta → Identidade).', kind: BannerKind.warn),
        AsyncBody<(List<Wallet>, PageResult<Withdrawal>)>(
          future: _future,
          onRetry: _reload,
          builder: (data) {
            final (wallets, page) = data;
            final wid = _walletId ?? (wallets.isNotEmpty ? wallets.first.id : null);
            return Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
              SectionCard(
                title: 'Novo levantamento',
                child: Column(crossAxisAlignment: CrossAxisAlignment.stretch, children: [
                  if (_error != null) Banner2(_error!, kind: BannerKind.error),
                  if (_info != null) Banner2(_info!, kind: BannerKind.success),
                  WalletDropdown(wallets: wallets, value: wid, onChanged: (v) => setState(() {
                        _walletId = v;
                        _key = newIdempotencyKey();
                      })),
                  gap(),
                  TextField(controller: _amount, keyboardType: const TextInputType.numberWithOptions(decimal: true), decoration: const InputDecoration(labelText: 'Montante'), onChanged: (_) => _key = newIdempotencyKey()),
                  gap(),
                  TextField(controller: _iban, autocorrect: false, textCapitalization: TextCapitalization.characters, decoration: const InputDecoration(labelText: 'IBAN de destino'), onChanged: (_) => _key = newIdempotencyKey()),
                  gap(),
                  TextField(controller: _holder, textCapitalization: TextCapitalization.words, decoration: const InputDecoration(labelText: 'Titular da conta'), onChanged: (_) => _key = newIdempotencyKey()),
                  gap(16),
                  BusyButton(text: 'Pedir levantamento', busy: _busy, onPressed: (!verified || wid == null) ? null : () => _submit(wid)),
                ]),
              ),
              Text('Histórico', style: Theme.of(context).textTheme.titleMedium),
              if (page.items.isEmpty) const Padding(padding: EdgeInsets.all(12), child: Text('Sem levantamentos.')),
              for (final w in page.items)
                Card(
                  child: ListTile(
                    title: Text('${formatMoney(w.amount, w.currency)}  ·  ${w.destinationMasked}'),
                    subtitle: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(formatDate(w.createdAt)),
                      if (w.rejectionReason != null) Text(w.rejectionReason!),
                    ]),
                    trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                      StatusChip(w.status),
                      if (w.status == 'PENDING_REVIEW') GestureDetector(onTap: () => _cancel(w), child: const Text('Cancelar', style: TextStyle(color: Colors.blue))),
                      if (w.status == 'REJECTED' && w.contestedAt == null) GestureDetector(onTap: () => _contest(w), child: const Text('Contestar', style: TextStyle(color: Colors.blue))),
                      if (w.contestedAt != null) const Text('Contestado', style: TextStyle(fontSize: 11)),
                    ]),
                  ),
                ),
            ]);
          },
        ),
      ]),
    );
  }
}
