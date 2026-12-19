import 'package:flutter/material.dart';

import '../core/api_client.dart';
import '../core/labels.dart';

enum BannerKind { error, success, info, warn }

class Banner2 extends StatelessWidget {
  const Banner2(this.text, {super.key, this.kind = BannerKind.info});
  final String text;
  final BannerKind kind;

  @override
  Widget build(BuildContext context) {
    final cs = Theme.of(context).colorScheme;
    final (bg, fg) = switch (kind) {
      BannerKind.error => (cs.errorContainer, cs.onErrorContainer),
      BannerKind.success => (Colors.green.shade100, Colors.green.shade900),
      BannerKind.warn => (Colors.amber.shade100, Colors.brown.shade900),
      BannerKind.info => (cs.primaryContainer, cs.onPrimaryContainer),
    };
    return Container(
      width: double.infinity,
      margin: const EdgeInsets.symmetric(vertical: 6),
      padding: const EdgeInsets.all(12),
      decoration: BoxDecoration(color: bg, borderRadius: BorderRadius.circular(10)),
      child: Text(text, style: TextStyle(color: fg)),
    );
  }
}

class StatusChip extends StatelessWidget {
  const StatusChip(this.status, {super.key});
  final String status;
  @override
  Widget build(BuildContext context) {
    final t = tone(status);
    final color = t == 0 ? Colors.green.shade700 : (t == 1 ? Colors.red.shade700 : Colors.orange.shade800);
    return Container(
      padding: const EdgeInsets.symmetric(horizontal: 8, vertical: 2),
      decoration: BoxDecoration(color: color.withOpacity(0.12), borderRadius: BorderRadius.circular(99)),
      child: Text(label(status), style: TextStyle(color: color, fontSize: 12, fontWeight: FontWeight.w600)),
    );
  }
}

class BusyButton extends StatelessWidget {
  const BusyButton({super.key, required this.text, required this.onPressed, this.busy = false});
  final String text;
  final VoidCallback? onPressed;
  final bool busy;
  @override
  Widget build(BuildContext context) => SizedBox(
        width: double.infinity,
        child: FilledButton(
          onPressed: busy ? null : onPressed,
          child: busy
              ? const SizedBox(height: 18, width: 18, child: CircularProgressIndicator(strokeWidth: 2))
              : Text(text),
        ),
      );
}

/// Carrega um Future e mostra carregamento/erro (com "Tentar de novo")/conteúdo.
class AsyncBody<T> extends StatelessWidget {
  const AsyncBody({super.key, required this.future, required this.builder, required this.onRetry});
  final Future<T> future;
  final Widget Function(T data) builder;
  final VoidCallback onRetry;

  @override
  Widget build(BuildContext context) => FutureBuilder<T>(
        future: future,
        builder: (context, snap) {
          if (snap.connectionState != ConnectionState.done) {
            return const Padding(padding: EdgeInsets.all(32), child: Center(child: CircularProgressIndicator()));
          }
          if (snap.hasError) {
            return Column(children: [
              Banner2(errorText(snap.error!), kind: BannerKind.error),
              TextButton(onPressed: onRetry, child: const Text('Tentar de novo')),
            ]);
          }
          return builder(snap.data as T);
        },
      );
}

Widget gap([double h = 12]) => SizedBox(height: h);

class SectionCard extends StatelessWidget {
  const SectionCard({super.key, this.title, required this.child});
  final String? title;
  final Widget child;
  @override
  Widget build(BuildContext context) => Card(
        margin: const EdgeInsets.symmetric(vertical: 8),
        child: Padding(
          padding: const EdgeInsets.all(16),
          child: Column(crossAxisAlignment: CrossAxisAlignment.start, children: [
            if (title != null) Text(title!, style: Theme.of(context).textTheme.titleMedium),
            if (title != null) gap(8),
            child,
          ]),
        ),
      );
}

/// Seletor de carteira reutilizável.
class WalletDropdown extends StatelessWidget {
  const WalletDropdown({super.key, required this.wallets, required this.value, required this.onChanged, this.labelText = 'Carteira'});
  final List<dynamic> wallets; // List<Wallet>
  final String? value;
  final ValueChanged<String?> onChanged;
  final String labelText;
  @override
  Widget build(BuildContext context) => DropdownButtonFormField<String>(
        value: value,
        decoration: InputDecoration(labelText: labelText),
        items: [for (final w in wallets) DropdownMenuItem<String>(value: w.id as String, child: Text('${w.currency} — ${w.available}'))],
        onChanged: onChanged,
      );
}

void snack(BuildContext context, String text) =>
    ScaffoldMessenger.of(context).showSnackBar(SnackBar(content: Text(text)));
