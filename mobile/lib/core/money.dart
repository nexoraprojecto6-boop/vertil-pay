/// Dinheiro: valores chegam da API como strings Decimal e NUNCA são convertidos para double.
String formatMoney(String value, String currency) {
  final neg = value.startsWith('-');
  final parts = value.replaceFirst('-', '').split('.');
  final intPart = parts[0];
  final frac = parts.length > 1 ? parts[1] : '';
  final buf = StringBuffer();
  for (var i = 0; i < intPart.length; i++) {
    if (i > 0 && (intPart.length - i) % 3 == 0) buf.write(' ');
    buf.write(intPart[i]);
  }
  final f = '${frac}00'.substring(0, 2);
  return '${neg ? '-' : ''}$buf,$f $currency';
}

final RegExp _amountRe = RegExp(r'^\d{1,16}(\.\d{1,2})?$');

/// Aceita vírgula ou ponto. Devolve a string normalizada ou null se inválida/zero.
String? parseAmount(String raw) {
  final v = raw.trim().replaceAll(',', '.');
  if (!_amountRe.hasMatch(v)) return null;
  if (!RegExp(r'[1-9]').hasMatch(v)) return null;
  return v;
}

String formatDate(String? iso) {
  if (iso == null) return '—';
  final d = DateTime.tryParse(iso)?.toLocal();
  if (d == null) return '—';
  String p(int n) => n.toString().padLeft(2, '0');
  return '${p(d.day)}/${p(d.month)}/${d.year} ${p(d.hour)}:${p(d.minute)}';
}
