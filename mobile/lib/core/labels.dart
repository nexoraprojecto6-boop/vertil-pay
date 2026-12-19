const Map<String, String> _labels = {
  'PENDING': 'Pendente',
  'COMPLETED': 'Concluído',
  'FAILED': 'Falhado',
  'EXPIRED': 'Expirado',
  'PENDING_REVIEW': 'Em revisão',
  'PROCESSING': 'A processar',
  'REJECTED': 'Recusado',
  'CANCELLED': 'Cancelado',
  'REVERSED': 'Revertido',
  'ACTIVE': 'Ativa',
  'VERIFIED': 'Verificada',
  'NOT_STARTED': 'Não iniciada',
  'NEEDS_REVIEW': 'Em revisão manual',
  'FROZEN': 'Congelada',
  'DEPOSIT': 'Depósito',
  'WITHDRAWAL': 'Levantamento',
  'PAYMENT_SENT': 'Pagamento enviado',
  'PAYMENT_RECEIVED': 'Pagamento recebido',
};

String label(String s) => _labels[s] ?? s;

/// 0 = positivo, 1 = negativo, 2 = em espera
int tone(String s) {
  if (const ['COMPLETED', 'VERIFIED', 'ACTIVE'].contains(s)) return 0;
  if (const ['FAILED', 'REJECTED', 'EXPIRED', 'CANCELLED', 'REVERSED'].contains(s)) return 1;
  return 2;
}
