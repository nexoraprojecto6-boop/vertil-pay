import { Route, Routes } from "react-router-dom";
import { ProtectedLayout } from "./components/Layout";
import { AlertsPage, AuditPage, ReconciliationPage } from "./pages/Monitoring";
import { IdentityPage } from "./pages/IdentityReview";
import { LoginPage } from "./pages/Login";
import { Overview } from "./pages/Overview";
import { PaymentsPage, WithdrawalsPage } from "./pages/Operations";
import { UsersPage } from "./pages/Users";

export default function App() {
  return (
    <Routes>
      <Route path="/login" element={<LoginPage />} />
      <Route element={<ProtectedLayout />}>
        <Route index element={<Overview />} />
        <Route path="/identity" element={<IdentityPage />} />
        <Route path="/withdrawals" element={<WithdrawalsPage />} />
        <Route path="/payments" element={<PaymentsPage />} />
        <Route path="/alerts" element={<AlertsPage />} />
        <Route path="/users" element={<UsersPage />} />
        <Route path="/audit" element={<AuditPage />} />
        <Route path="/reconciliation" element={<ReconciliationPage />} />
        <Route path="*" element={<p>Página não encontrada.</p>} />
      </Route>
    </Routes>
  );
}
