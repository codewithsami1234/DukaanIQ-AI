import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { AssistantPage } from "../pages/AssistantPage";
import { AuthProvider } from "../hooks/useAuth";
import { getCustomers, getProducts, parseUtterance } from "../services/api";
import type { Draft } from "../types";

vi.mock("../services/api", () => ({
  TOKEN_KEY: "dukaaniq_token",
  me: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  logoutSession: vi.fn(async () => undefined),
  getProducts: vi.fn(),
  getCustomers: vi.fn(),
  parseUtterance: vi.fn(),
  createTransaction: vi.fn(),
  createProduct: vi.fn(),
  createCustomer: vi.fn(),
  discardSuggestion: vi.fn(),
}));

const clarification = "Quantity and selling price are missing for Cheeni.";

const draft: Draft = {
  recognized: false,
  needs_clarification: true,
  clarification,
  type: "sale",
  customer_name: null,
  customer_id: null,
  occurred_on: "2026-11-28",
  date_assumed: false,
  description: "Today sale of sugar?",
  items: [],
  amount_paisa: null,
  notes: [],
  language: "english",
};

describe("assistant clarification", () => {
  beforeEach(() => {
    vi.mocked(getProducts).mockResolvedValue({ items: [] });
    vi.mocked(getCustomers).mockResolvedValue({ items: [] });
  });

  it("shows a missing-field question once", async () => {
    vi.mocked(parseUtterance).mockResolvedValue({
      conversation_id: 1,
      suggestion_id: null,
      message: clarification,
      draft,
    });
    render(
      <MemoryRouter>
        <AuthProvider>
          <AssistantPage />
        </AuthProvider>
      </MemoryRouter>,
    );
    const user = userEvent.setup();
    await user.type(screen.getByPlaceholderText(/roman urdu/i), "Today sale of sugar?");
    await user.click(screen.getByRole("button", { name: /extract transaction/i }));
    expect(await screen.findByText(clarification)).toBeInTheDocument();
    expect(screen.getAllByText(clarification)).toHaveLength(1);
    expect(screen.queryByRole("button", { name: /confirm/i })).not.toBeInTheDocument();
  });
});
