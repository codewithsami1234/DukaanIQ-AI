import { render, screen } from "@testing-library/react";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { DashboardPage } from "../pages/DashboardPage";
import { AuthProvider } from "../hooks/useAuth";
import { getDashboard } from "../services/api";
import type { Dashboard } from "../types";

vi.mock("../services/api", () => ({
  TOKEN_KEY: "dukaaniq_token",
  me: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  logoutSession: vi.fn(async () => undefined),
  getDashboard: vi.fn(),
}));

const empty: Dashboard = {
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
};

describe("dashboard loading", () => {
  beforeEach(() => {
    vi.mocked(getDashboard).mockReset();
  });

  it("shows a loading state and then real zero totals", async () => {
    let resolveDashboard: (value: Dashboard) => void = () => undefined;
    vi.mocked(getDashboard).mockReturnValue(new Promise((resolve) => {
      resolveDashboard = resolve;
    }));
    render(
      <MemoryRouter>
        <AuthProvider>
          <DashboardPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    expect(screen.getByText(/loading your shop numbers/i)).toBeInTheDocument();
    resolveDashboard(empty);
    expect(await screen.findByText("No sales recorded for this day.")).toBeInTheDocument();
    expect(screen.getAllByText("Rs 0.00").length).toBeGreaterThan(0);
    expect(screen.getByText("Your ledger is ready")).toBeInTheDocument();
  });
});
