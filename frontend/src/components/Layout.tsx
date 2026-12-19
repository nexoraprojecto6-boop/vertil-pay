import { NavLink, Navigate, Outlet, useLocation } from "react-router-dom";
import { useAuth } from "../auth/AuthContext";
import { Loading } from "./ui";

const NAV = [
  ["/", "Painel"], ["/wallets", "Carteiras"], ["/deposit", "Depositar"], ["/withdrawals", "Levantar"],
  ["/pay", "Pagar"], ["/transactions", "Movimentos"], ["/identity", "Identidade"], ["/security", "Conta e segurança"],
] as const;

export function ProtectedLayout() {
  const { user, loading, logout } = useAuth();
  const loc = useLocation();
  if (loading) return <main className="center"><Loading /></main>;
  if (!user) return <Navigate to="/login" replace state={{ from: loc.pathname }} />;
  return (
    <div className="shell">
      <aside>
        <div className="brand">VERTIL <b>PAY</b></div>
        <nav>
          {NAV.map(([to, text]) => (
            <NavLink key={to} to={to} end={to === "/"} className={({ isActive }) => (isActive ? "active" : "")}>{text}</NavLink>
          ))}
        </nav>
        <div className="who">
          <span>{user.full_name}</span>
          <button className="ghost" onClick={() => void logout()}>Terminar sessão</button>
        </div>
      </aside>
      <main><Outlet /></main>
    </div>
  );
}

export function PublicLayout() {
  const { user, loading } = useAuth();
  if (loading) return <main className="center"><Loading /></main>;
  if (user) return <Navigate to="/" replace />;
  return (
    <main className="center">
      <div className="auth-box">
        <div className="brand big">VERTIL <b>PAY</b></div>
        <Outlet />
      </div>
    </main>
  );
}
