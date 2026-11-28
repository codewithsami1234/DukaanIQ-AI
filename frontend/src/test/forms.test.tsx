import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter } from "react-router-dom";
import { LoginForm } from "../components/auth/AuthForms";
import { PreviewCard } from "../components/assistant/PreviewCard";
import { CustomerForm } from "../components/customers/CustomerForm";
import { ProductForm } from "../components/inventory/ProductForm";
import { ErrorBanner } from "../components/common/States";
import type { Draft } from "../types";

const draft: Draft = {
  recognized: true,
  needs_clarification: false,
  clarification: null,
  type: "sale",
  customer_name: null,
  customer_id: null,
  occurred_on: "2026-11-27",
  date_assumed: false,
  description: "Cheeni sale",
  items: [
    { product_name: "Cheeni", product_id: 1, matched: true, quantity_millis: 5000, unit: "kg", line_total_paisa: 75000 },
  ],
  amount_paisa: 75000,
  notes: [],
  language: "roman_urdu",
};

describe("authentication forms", () => {
  it("shows validation errors and a server error", async () => {
    const user = userEvent.setup();
    const onSubmit = vi.fn();
    const { rerender } = render(
      <MemoryRouter>
        <LoginForm onSubmit={onSubmit} />
      </MemoryRouter>,
    );
    await user.click(screen.getByRole("button", { name: /sign in/i }));
    expect(await screen.findByText("Enter a valid email.")).toBeInTheDocument();
    expect(onSubmit).not.toHaveBeenCalled();
    rerender(
      <MemoryRouter>
        <LoginForm onSubmit={onSubmit} serverError="Incorrect email or password." />
      </MemoryRouter>,
    );
    expect(screen.getByRole("alert")).toHaveTextContent("Incorrect email or password.");
  });
});

describe("transaction confirmation", () => {
  it("sends the edited quantity only after confirm", async () => {
    const user = userEvent.setup();
    const onConfirm = vi.fn();
    const onDiscard = vi.fn();
    render(
      <PreviewCard draft={draft} products={[]} customers={[]} onConfirm={onConfirm} onDiscard={onDiscard} />,
    );
    const quantity = screen.getByLabelText("Quantity");
    await user.clear(quantity);
    await user.type(quantity, "4");
    await user.click(screen.getByRole("button", { name: /confirm/i }));
    expect(onConfirm).toHaveBeenCalledTimes(1);
    expect(onConfirm).toHaveBeenCalledWith(expect.objectContaining({
      items: [expect.objectContaining({ quantity_millis: 4000, line_total_paisa: 75000 })],
    }));
  });

  it("does not offer confirm when the parser needs clarification", () => {
    render(
      <PreviewCard
        draft={{ ...draft, recognized: false, needs_clarification: true, clarification: "Price is missing.", items: [], amount_paisa: null }}
        products={[]}
        customers={[]}
        onConfirm={vi.fn()}
        onDiscard={vi.fn()}
      />,
    );
    expect(screen.queryByRole("button", { name: /confirm/i })).not.toBeInTheDocument();
    expect(screen.getByText("Price is missing.")).toBeInTheDocument();
  });
});

describe("inventory and customer forms", () => {
  it("requires a product name", async () => {
    const user = userEvent.setup();
    render(<ProductForm submitLabel="Add product" onSubmit={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: /add product/i }));
    expect(await screen.findByText("Name is required.")).toBeInTheDocument();
  });

  it("requires a customer name", async () => {
    const user = userEvent.setup();
    render(<CustomerForm submitLabel="Add customer" onSubmit={vi.fn()} />);
    await user.click(screen.getByRole("button", { name: /add customer/i }));
    expect(await screen.findByText("Name is required.")).toBeInTheDocument();
  });
});

describe("error handling", () => {
  it("renders an alert", () => {
    render(<ErrorBanner message="Not enough stock for Cheeni." />);
    expect(screen.getByRole("alert")).toHaveTextContent("Not enough stock");
  });
});
