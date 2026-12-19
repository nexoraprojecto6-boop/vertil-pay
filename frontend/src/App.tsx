import { Route, Routes } from "react-router-dom";
import { ProtectedLayout, PublicLayout } from "./components/Layout";
import { Dashboard } from "./pages/Dashboard";
import { DepositPage } from "./pages/Deposit";
import { IdentityPage } from "./pages/Identity";
import { PayPage } from "./pages/Pay";
import { ForgotPage, LoginPage, RegisterPage, ResetPage, VerifyEmailPage } from "./pages/PublicPages";
import { SecurityPage } from "./pages/Security";
import { TransactionsPage } from "./pages/Transactions";
import { WalletsPage } from "./pages/Wallets";
import { WithdrawalsPage } from "./pages/Withdrawals";

export default function App() {
  return (
    <Routes>
      <Route element={<PublicLayout />}>
        <Route path="/login" element={<LoginPage />} />
        <Route path="/register" element={<RegisterPage />} />
        <Route path="/verify-email" element={<VerifyEmailPage />} />
        <Route path="/forgot" element={<ForgotPage />} />
        <Route path="/reset" element={<ResetPage />} />
      </Route>
      <Route element={<ProtectedLayout />}>
        <Route index element={<Dashboard />} />
        <Route path="/wallets" element={<WalletsPage />} />
        <Route path="/deposit" element={<DepositPage />} />
        <Route path="/withdrawals" element={<WithdrawalsPage />} />
        <Route path="/pay" element={<PayPage />} />
        <Route path="/transactions" element={<TransactionsPage />} />
        <Route path="/identity" element={<IdentityPage />} />
        <Route path="/security" element={<SecurityPage />} />
        <Route path="*" element={<p>Página não encontrada.</p>} />
      </Route>
    </Routes>
  );
}
