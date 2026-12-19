import 'package:flutter/material.dart';
import 'package:provider/provider.dart';

import '../core/api_client.dart';
import '../core/labels.dart';
import '../core/models.dart';
import '../core/money.dart';
import '../state/auth_state.dart';
import '../widgets/common.dart';

class TransactionsScreen extends StatefulWidget {
  const TransactionsScreen({super.key});
  @override
  State<TransactionsScreen> createState() => _TransactionsScreenState();
}

class _TransactionsScreenState extends State<TransactionsScreen> {
  final List<Txn> _items = [];
  int _page = 0, _pages = 1, _total = 0;
  bool _loading = false;
  String? _error, _type;

  @override
  void initState() {
    super.initState();
    _loadMore();
  }

  Future<void> _loadMore({bool reset = false}) async {
    if (_loading) return;
    if (reset) {
      _items.clear();
      _page = 0;
      _pages = 1;
    }
    if (_page >= _pages) return;
    setState(() {
      _loading = true;
      _error = null;
    });
    try {
      final r = await context.read<AuthState>().api.transactions(page: _page + 1, type: _type);
      _items.addAll(r.items);
      _page = r.page;
      _pages = r.pages;
      _total = r.total;
    } catch (e) {
      _error = errorText(e);
    } finally {
      if (mounted) setState(() => _loading = false);
    }
  }

  @override
  Widget build(BuildContext context) => RefreshIndicator(
        onRefresh: () => _loadMore(reset: true),
        child: ListView(padding: const EdgeInsets.all(16), children: [
          Text('Movimentos', style: Theme.of(context).textTheme.headlineSmall),
          gap(8),
          DropdownButtonFormField<String?>(
            value: _type,
            decoration: const InputDecoration(labelText: 'Tipo'),
            items: [
              const DropdownMenuItem<String?>(value: null, child: Text('Todos')),
              for (final t in const ['DEPOSIT', 'WITHDRAWAL', 'PAYMENT_SENT', 'PAYMENT_RECEIVED'])
                DropdownMenuItem<String?>(value: t, child: Text(label(t))),
            ],
            onChanged: (v) {
              _type = v;
              _loadMore(reset: true);
            },
          ),
          if (_error != null) Banner2(_error!, kind: BannerKind.error),
          if (_items.isEmpty && !_loading && _error == null) const Padding(padding: EdgeInsets.all(24), child: Text('Sem resultados.')),
          for (final t in _items)
            ListTile(
              contentPadding: EdgeInsets.zero,
              title: Text(label(t.type)),
              subtitle: Text('${formatDate(t.createdAt)}\n${t.reference}'),
              isThreeLine: true,
              trailing: Column(mainAxisAlignment: MainAxisAlignment.center, crossAxisAlignment: CrossAxisAlignment.end, children: [
                Text(formatMoney(t.amount, t.currency)),
                StatusChip(t.status),
              ]),
            ),
          if (_loading) const Padding(padding: EdgeInsets.all(16), child: Center(child: CircularProgressIndicator())),
          if (!_loading && _page < _pages) TextButton(onPressed: _loadMore, child: const Text('Carregar mais')),
          if (_items.isNotEmpty) Center(child: Text('$_total movimento(s)')),
        ]),
      );
}
