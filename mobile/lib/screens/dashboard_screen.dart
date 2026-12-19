import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/labels.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';
import 'deposit_screen.dart';
import 'identity_screen.dart';
import 'wallets_screen.dart';
import 'withdrawals_screen.dart';

class DashboardScreen extends StatefulWidget {
  const DashboardScreen({super.key});
  @override
  State<DashboardScreen> createState() => _DashboardScreenState();
}

class _DashboardScreenState extends State<DashboardScreen> {
  late Future<(List<Wallet>, PageResult<Txn>)> _future;

  @override
  void initState() {
    super.initState();
    _future = _load();
  }

  Future<(List<Wallet>, PageResult<Txn>)> _load() async {
    final api = context.read<AuthState>().api;
    final w = await api.wallets();
    final t = await api.transactions();
    return (w, t);
  }

  void _reload() => setState(() => _future = _load());

  Future<void> _push(Widget page) async {
    await Navigator.push(context, MaterialPageRoute(builder: (_) => page));
    _reload();
  }

  @override
  Widget build(BuildContext context) {
    final user = context.watch<AuthState>().user!;
    return RefreshIndicator(
      onRefresh: () async {
        _reload();
        await _future.catchError((_) => (<Wallet>[], PageResult<Txn>([], 0, 1, 0)));
      },
      child: ListView(padding: const EdgeInsets.all(16), children: [
        Text('Olá, ${user.fullName.split(' ').first}', style: Theme.of(context).textTheme.headlineSmall),
        if (!user.identityVerified)
          Card(
            color: Colors.amber.shade100,
            child: ListTile(
              title: Text('Identidade ${label(user.identityStatus).toLowerCase()}'),
              subtitle: const Text('Levantamentos e pagamentos exigem verificação.'),
              trailing: const Icon(Icons.chevron_right),
              onTap: () => _push(const IdentityScreen()),
            ),
          ),
        AsyncBody<(List<Wallet>, PageResult<Txn>)>(
          future: _future,
          onRetry: _reload,
          builder: (data) {
            final (wallets, txs) = data;
            return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
              for (final w in wallets)
                SectionCard(
                  title: 'Carteira ${w.currency}',
                  child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                    Text(formatMoney(w.available, w.currency), style: Theme.of(context).textTheme.headlineMedium),
                    Text('Reservado: ${formatMoney(w.reserved, w.currency)}'),
                  ]),
                ),
              gap(),
              Row(children: [
                Expanded(child: FilledButton(onPressed: () => _push(const DepositScreen()), child: const Text('Depositar'))),
                const SizedBox(width: 8),
                Expanded(child: OutlinedButton(onPressed: () => _push(const WithdrawalsScreen()), child: const Text('Levantar'))),
                const SizedBox(width: 8),
                Expanded(child: OutlinedButton(onPressed: () => _push(const WalletsScreen()), child: const Text('Carteiras'))),
              ]),
              gap(16),
              Text('Últimos movimentos', style: Theme.of(context).textTheme.titleMedium),
              if (txs.items.isEmpty) const Padding(padding: EdgeInsets.all(12), child: Text('Ainda sem movimentos.')),
              for (final t in txs.items.take(5))
                ListTile(
                  contentPadding: EdgeInsets.zero,
                  title: Text(label(t.type)),
                  subtitle: Text(formatDate(t.createdAt)),
                  trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                    Text(formatMoney(t.amount, t.currency)),
                    StatusChip(t.status),
                  ]),
                ),
            ]);
          },
        ),
      ]),
    );
  }
}
