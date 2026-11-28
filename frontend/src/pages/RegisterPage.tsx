import { useState } from "react";
import { Navigate, useNavigate } from "react-router-dom";
import { RegisterForm } from "../components/auth/AuthForms";
import { useAuth } from "../hooks/useAuth";
import { ApiError } from "../services/api";
import { AuthPanel } from "./AuthLayout";

export function RegisterPage() {
  const { user, register } = useAuth();
  const navigate = useNavigate();
  const [error, setError] = useState<string | null>(null);
  if (user) return <Navigate to="/" replace />;
  return (
    <AuthPanel title="Open your shop ledger" text="Create the business profile once. After that, record sales in Roman Urdu or English and confirm them before anything is saved.">
      <RegisterForm
        serverError={error}
        onSubmit={async (values) => {
          setError(null);
          try {
            await register(values);
            navigate("/login", { replace: true, state: { notice: "Account created successfully. Please sign in." } });
          } catch (err) {
            setError(err instanceof ApiError ? err.message : "Could not create the shop.");
          }
        }}
      />
    </AuthPanel>
  );
}
