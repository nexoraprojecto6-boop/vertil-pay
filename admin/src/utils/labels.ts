const L: Record<string, string> = {
  PENDING: "Pendente", COMPLETED: "Concluído", FAILED: "Falhado", EXPIRED: "Expirado", PENDING_REVIEW: "Em revisão",
  PROCESSING: "A processar", REJECTED: "Recusado", CANCELLED: "Cancelado", REVERSED: "Revertido", ACTIVE: "Ativa",
  SUSPENDED: "Suspensa", CLOSED: "Encerrada", PENDING_VERIFICATION: "Email por confirmar", VERIFIED: "Verificada",
  NOT_STARTED: "Não iniciada", NEEDS_REVIEW: "Revisão manual", OPEN: "Aberto", RESOLVED: "Resolvido", CONTESTED: "Contestado",
  APPROVED: "Aprovado", REVIEW: "Revisão", HOLD: "Retido", ALLOW: "Permitido",
};
export const label = (s: string) => L[s] ?? s;
