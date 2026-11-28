import { useState } from "react";
import { Navigate, useLocation, useNavigate } from "react-router-dom";
import { AuthPanel } from "./AuthLayout";
import { LoginForm } from "../components/auth/AuthForms";
import { useAuth } from "../hooks/useAuth";
import { ApiError } from "../services/api";

export function LoginPage() {
  const { user, login } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const notice = typeof location.state === "object" && location.state && "notice" in location.state
    ? String((location.state as { notice?: string }).notice ?? "")
    : "";
  const [error, setError] = useState<string | null>(null);
  if (user) return <Navigate to="/" replace />;
  return (
    <AuthPanel title="Welcome back" text="Sign in to the shop ledger. Every figure on the dashboard comes from records you confirm.">
      <LoginForm
        notice={notice}
        serverError={error}
        onSubmit={async (values) => {
          setError(null);
          try {
            await login(values.email, values.password);
            navigate("/");
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "Could not sign in.");
          }
        }}
      />
    </AuthPanel>
  );
}
