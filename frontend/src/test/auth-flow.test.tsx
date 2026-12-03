import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import App from "../App";
import { AuthProvider } from "../hooks/useAuth";
import { ApiError, getDashboard, login, me, register, TOKEN_KEY } from "../services/api";
import type { Dashboard } from "../types";

vi.mock("../services/api", () => {
  class ApiError extends Error {
    status: number;
    constructor(status: number, message: string) {
      super(message);
      this.name = "ApiError";
      this.status = status;
    }
  }
  return {
    ApiError,
    TOKEN_KEY: "dukaaniq_token",
    me: vi.fn(),
    login: vi.fn(),
    register: vi.fn(),
    logoutSession: vi.fn(async () => undefined),
    getDashboard: vi.fn(),
  };
});

const account = {
  user: { id: 1, email: "owner@example.com", created_at: "2026-11-28T00:00:00Z" },
  shop: {
    id: 1,
    name: "Noor General Store",
    owner_name: "Noor Ahmed",
    phone: "03001234567",
    category: "Grocery",
    currency: "PKR",
  },
};

const emptyDashboard = {
  as_of: "2026-11-28",
  currency: "PKR",
  sales_paisa: 0,
  expenses_paisa: 0,
  cogs_paisa: 0,
  profit_paisa: 0,
  purchases_paisa: 0,
  outstanding_paisa: 0,
  product_count: 0,
  low_stock_count: 0,
  sales_count: 0,
  profit_warning: null,
  has_any_transactions: false,
  weekly: [],
  monthly: [],
  recent: [],
  top_products: [],
  low_stock: [],
  payments: [],
  credit_customers: [],
} satisfies Dashboard;

function renderAt(path: string) {
  return render(
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <App />
      </AuthProvider>
    </MemoryRouter>,
  );
}

async function fillRegistration() {
  const user = userEvent.setup();
  await screen.findByLabelText("Shop name");
  await user.type(screen.getByLabelText("Shop name"), "Noor General Store");
  await user.type(screen.getByLabelText("Owner name"), "Noor Ahmed");
  await user.type(screen.getByLabelText("Email"), "owner@example.com");
  await user.type(screen.getByLabelText("Phone"), "03001234567");
  await user.type(screen.getByLabelText("Password"), "password123");
  await user.click(screen.getByRole("button", { name: /create shop/i }));
  return user;
}

describe("registration and sign in", () => {
  beforeEach(() => {
    vi.mocked(me).mockReset();
    vi.mocked(login).mockReset();
    vi.mocked(register).mockReset();
    vi.mocked(getDashboard).mockReset();
    vi.mocked(getDashboard).mockResolvedValue(emptyDashboard);
  });

  it("creates an account, stays signed out, and asks the user to sign in", async () => {
    localStorage.setItem(TOKEN_KEY, "previous-session");
    vi.mocked(me).mockReturnValue(new Promise(() => undefined));
    vi.mocked(register).mockResolvedValue(account);
    renderAt("/register");
    await fillRegistration();

    expect(register).toHaveBeenCalledTimes(1);
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
    expect(await screen.findByRole("status")).toHaveTextContent("Account created successfully. Please sign in.");
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(screen.queryByRole("heading", { name: "Dashboard" })).not.toBeInTheDocument();
    expect(getDashboard).not.toHaveBeenCalled();
  });

  it("signs in after registration and opens the dashboard", async () => {
    vi.mocked(register).mockResolvedValue(account);
    vi.mocked(login).mockResolvedValue({ access_token: "fresh-token", token_type: "bearer", ...account });
    renderAt("/register");
    const user = await fillRegistration();
    await screen.findByRole("status");
    await user.type(screen.getByLabelText("Email"), "owner@example.com");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("heading", { name: "Dashboard" }, { timeout: 10000 })).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBe("fresh-token");
    expect(login).toHaveBeenCalledWith("owner@example.com", "password123");
  }, 15000);

  it("keeps a failed sign-in on the sign-in page", async () => {
    vi.mocked(login).mockRejectedValue(new ApiError(401, "Incorrect email or password."));
    renderAt("/login");
    const user = userEvent.setup();
    await user.type(await screen.findByLabelText("Email"), "owner@example.com");
    await user.type(screen.getByLabelText("Password"), "password123");
    await user.click(screen.getByRole("button", { name: /sign in/i }));

    expect(await screen.findByRole("alert")).toHaveTextContent("Incorrect email or password.");
    expect(screen.getByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
    expect(screen.queryByRole("heading", { name: "Dashboard" })).not.toBeInTheDocument();
  });

  it("blocks protected pages until a session exists", async () => {
    renderAt("/");
    expect(await screen.findByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(getDashboard).not.toHaveBeenCalled();
  });

  it("restores a saved session and logs out", async () => {
    localStorage.setItem(TOKEN_KEY, "saved-token");
    vi.mocked(me).mockResolvedValue(account);
    renderAt("/");
    expect(await screen.findByRole("heading", { name: "Dashboard" }, { timeout: 10000 })).toBeInTheDocument();
    expect(me).toHaveBeenCalled();

    const user = userEvent.setup();
    await user.click(screen.getByRole("button", { name: "Noor Ahmed" }));
    await user.click(await screen.findByText("Log out"));

    expect(await screen.findByRole("button", { name: /sign in/i })).toBeInTheDocument();
    expect(localStorage.getItem(TOKEN_KEY)).toBeNull();
  });
});
