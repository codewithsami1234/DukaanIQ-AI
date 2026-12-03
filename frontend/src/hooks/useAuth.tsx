import { createContext, useContext, useEffect, useMemo, useState, type ReactNode } from "react";
import { login as loginRequest, logoutSession, me, register as registerRequest, TOKEN_KEY } from "../services/api";
import type { Shop, User } from "../types";

type AuthState = {
  user: User | null;
  shop: Shop | null;
  loading: boolean;
  login: (email: string, password: string) => Promise<void>;
  register: (body: Record<string, string>) => Promise<void>;
  logout: () => void;
  setShop: (shop: Shop) => void;
};

const AuthContext = createContext<AuthState | null>(null);

export function AuthProvider({ children }: { children: ReactNode }) {
  const [user, setUser] = useState<User | null>(null);
  const [shop, setShop] = useState<Shop | null>(null);
  const [loading, setLoading] = useState(true);

  useEffect(() => {
    const token = localStorage.getItem(TOKEN_KEY);
    if (!token) {
      setLoading(false);
      return;
    }
    me()
      .then((result) => {
        setUser(result.user);
        setShop(result.shop);
      })
      .catch(() => localStorage.removeItem(TOKEN_KEY))
      .finally(() => setLoading(false));
  }, []);

  const value = useMemo<AuthState>(
    () => ({
      user,
      shop,
      loading,
      setShop,
      async login(email, password) {
        const result = await loginRequest(email, password);
        localStorage.setItem(TOKEN_KEY, result.access_token);
        setUser(result.user);
        setShop(result.shop);
      },
      async register(body) {
        localStorage.removeItem(TOKEN_KEY);
        setUser(null);
        setShop(null);
        await registerRequest(body);
      },
      logout() {
        const pending = logoutSession().catch(() => undefined);
        localStorage.removeItem(TOKEN_KEY);
        setUser(null);
        setShop(null);
        void pending;
      },
    }),
    [user, shop, loading],
  );

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const context = useContext(AuthContext);
  if (!context) throw new Error("AuthProvider is missing.");
  return context;
}
