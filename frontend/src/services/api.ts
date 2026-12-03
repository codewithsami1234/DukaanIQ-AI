import type {
  AuthResponse,
  Customer,
  Dashboard,
  Insight,
  LedgerEntry,
  Movement,
  ParseResult,
  Product,
  Report,
  Shop,
  Transaction,
  TransactionInput,
} from "../types";

const BASE = (import.meta.env.VITE_API_URL ?? "").replace(/\/$/, "");
export const TOKEN_KEY = "dukaaniq_token";

export class ApiError extends Error {
  status: number;
  matches?: { id: number; name: string; phone: string }[];

  constructor(status: number, message: string, matches?: { id: number; name: string; phone: string }[]) {
    super(message);
    this.name = "ApiError";
    this.status = status;
    this.matches = matches;
  }
}

export async function api<T>(path: string, options: RequestInit = {}): Promise<T> {
  const headers = new Headers(options.headers);
  if (options.body && !headers.has("Content-Type")) headers.set("Content-Type", "application/json");
  const token = localStorage.getItem(TOKEN_KEY);
  if (token) headers.set("Authorization", `Bearer ${token}`);
  const response = await fetch(`${BASE}${path}`, { ...options, headers });
  if (response.status === 204) return undefined as T;
  const text = await response.text();
  const data = text ? JSON.parse(text) : null;
  if (!response.ok) {
    const detail = data?.detail;
    const message = typeof detail === "string" ? detail : "Request failed";
    const matches = Array.isArray(data?.matches) ? data.matches : undefined;
    throw new ApiError(response.status, message, matches);
  }
  return data as T;
}

export const login = (email: string, password: string) =>
  api<AuthResponse>("/api/auth/login", { method: "POST", body: JSON.stringify({ email, password }) });

export const register = (body: Record<string, string>) =>
  api<{ user: AuthResponse["user"]; shop: Shop }>("/api/auth/register", {
    method: "POST",
    body: JSON.stringify({ ...body, currency: "PKR" }),
  });

export const me = () => api<{ user: AuthResponse["user"]; shop: Shop }>("/api/auth/me");

export const logoutSession = () => api<void>("/api/auth/logout", { method: "POST" });

export const updateShop = (body: Pick<Shop, "name" | "owner_name" | "phone" | "category">) =>
  api<Shop>("/api/auth/shop", { method: "PATCH", body: JSON.stringify(body) });

export const getDashboard = (asOf?: string) => api<Dashboard>(`/api/dashboard/summary${asOf ? `?as_of=${asOf}` : ""}`);

export const getProducts = (q = "", lowStock = false) =>
  api<{ items: Product[] }>(`/api/products?q=${encodeURIComponent(q)}&low_stock=${lowStock}`);

export const createProduct = (body: Omit<Product, "id" | "low_stock" | "created_at">) =>
  api<Product>("/api/products", { method: "POST", body: JSON.stringify(body) });

export const updateProduct = (id: number, body: Partial<Omit<Product, "id" | "low_stock" | "created_at">>) =>
  api<Product>(`/api/products/${id}`, { method: "PATCH", body: JSON.stringify(body) });

export const deleteProduct = (id: number) => api(`/api/products/${id}`, { method: "DELETE" });

export const getMovements = (id: number) => api<{ items: Movement[] }>(`/api/products/${id}/movements`);

export const getCustomers = (q = "") => api<{ items: Customer[] }>(`/api/customers?q=${encodeURIComponent(q)}`);

export const createCustomer = (body: { name: string; phone?: string; notes?: string; confirm_duplicate?: boolean }) =>
  api<Customer>("/api/customers", { method: "POST", body: JSON.stringify(body) });

export const updateCustomer = (id: number, body: { name: string; phone?: string; notes?: string; confirm_duplicate?: boolean }) =>
  api<Customer>(`/api/customers/${id}`, { method: "PATCH", body: JSON.stringify(body) });

export const deleteCustomer = (id: number) => api(`/api/customers/${id}`, { method: "DELETE" });

export const getCustomer = (id: number) =>
  api<{ customer: Customer; transactions: Transaction[]; ledger: LedgerEntry[] }>(`/api/customers/${id}`);

export const getLedger = (id: number) =>
  api<{ outstanding_paisa: number; entries: LedgerEntry[] }>(`/api/customers/${id}/ledger`);

export const getTransactions = (params: URLSearchParams) =>
  api<{ items: Transaction[]; total: number; page: number; page_size: number }>(`/api/transactions?${params.toString()}`);

export const createTransaction = (body: TransactionInput) =>
  api<Transaction>("/api/transactions", { method: "POST", body: JSON.stringify(body) });

export const updateTransaction = (id: number, body: TransactionInput) =>
  api<Transaction>(`/api/transactions/${id}`, { method: "PATCH", body: JSON.stringify(body) });

export const deleteTransaction = (id: number) => api(`/api/transactions/${id}`, { method: "DELETE" });

export const postCredit = (body: { customer_id: number; direction: "given" | "repayment"; amount_paisa: number; occurred_on: string; note?: string }) =>
  api("/api/credits", { method: "POST", body: JSON.stringify(body) });

export const parseUtterance = (text: string, conversationId?: number | null) =>
  api<ParseResult>("/api/ai/parse", { method: "POST", body: JSON.stringify({ text, conversation_id: conversationId ?? null }) });

export const askInsight = (question: string, conversationId?: number | null) =>
  api<Insight>("/api/ai/ask", { method: "POST", body: JSON.stringify({ question, conversation_id: conversationId ?? null }) });

export const discardSuggestion = (id: number) => api(`/api/ai/suggestions/${id}/discard`, { method: "POST" });

export const getReport = (kind: "daily" | "weekly" | "monthly", query: string) =>
  api<Report>(`/api/reports/${kind}?${query}`);

export async function downloadReport(kind: "daily" | "weekly" | "monthly", query: string, format: "csv" | "pdf") {
  const token = localStorage.getItem(TOKEN_KEY);
  const response = await fetch(`${BASE}/api/reports/${kind}?${query}${query ? "&" : ""}format=${format}`, {
    headers: token ? { Authorization: `Bearer ${token}` } : {},
  });
  if (!response.ok) throw new ApiError(response.status, "Could not export the report.");
  const blob = await response.blob();
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.href = url;
  link.download = `${kind}-report.${format}`;
  link.click();
  URL.revokeObjectURL(url);
}
