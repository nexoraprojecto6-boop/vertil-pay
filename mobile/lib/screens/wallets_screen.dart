import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/config.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';
import 'package:flutter/services.dart';

class WalletsScreen extends StatefulWidget {
  const WalletsScreen({super.key});
  @override
  State<WalletsScreen> createState() => _WalletsScreenState();
}

class _WalletsScreenState extends State<WalletsScreen> {
  late Future<List<Wallet>> _future;
  bool _busy = false;
  String? _error;

  @override
  void initState() {
    super.initState();
    _future = context.read<AuthState>().api.wallets();
  }

  void _reload() => setState(() => _future = context.read<AuthState>().api.wallets());

  Future<void> _create(String currency) async {
    setState(() {
      _busy = true;
      _error = null;
    });
    try {
      await context.read<AuthState>().api.createWallet(currency);
      _reload();
    } catch (e) {
      setState(() => _error = errorText(e));
    } finally {
      if (mounted) setState(() => _busy = false);
    }
  }

  @override
  Widget build(BuildContext context) => Scaffold(
        appBar: AppBar(title: const Text('Carteiras')),
        body: ListView(padding: const EdgeInsets.all(16), children: [
          if (_error != null) Banner2(_error!, kind: BannerKind.error),
          AsyncBody<List<Wallet>>(
            future: _future,
            onRetry: _reload,
            builder: (wallets) {
              final free = AppConfig.supportedCurrencies.where((c) => !wallets.any((w) => w.currency == c)).toList();
              return Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                for (final w in wallets)
                  SectionCard(
                    title: w.currency,
                    child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
                      Text(formatMoney(w.available, w.currency), style: Theme.of(context).textTheme.headlineSmall),
                      Text('Reservado: ${formatMoney(w.reserved, w.currency)}'),
                      gap(),
                      const Text('ID para receber pagamentos:'),
                      SelectableText(w.id, style: const TextStyle(fontFamily: 'monospace', fontSize: 12)),
                      TextButton.icon(
                        icon: const Icon(Icons.copy, size: 16),
                        label: const Text('Copiar ID'),
                        onPressed: () async {
                          await Clipboard.setData(ClipboardData(text: w.id));
                          if (context.mounted) snack(context, 'ID copiado');
                        },
                      ),
                    ]),
                  ),
                for (final c in free)
                  OutlinedButton(onPressed: _busy ? null : () => _create(c), child: Text('Abrir carteira $c')),
              ]);
            },
          ),
        ]),
      );
}
