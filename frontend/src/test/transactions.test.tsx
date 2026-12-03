import { fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { beforeEach, describe, expect, it, vi } from "vitest";
import { TransactionsPage } from "../pages/TransactionsPage";
import { getCustomers, getDashboard, getProducts, getTransactions, updateTransaction } from "../services/api";
import type { Customer, Product, Transaction, TransactionInput, TxItem } from "../types";

vi.mock("../services/api", () => ({
  getDashboard: vi.fn(),
  getProducts: vi.fn(),
  getCustomers: vi.fn(),
  getTransactions: vi.fn(),
  createTransaction: vi.fn(),
  updateTransaction: vi.fn(),
  deleteTransaction: vi.fn(),
}));

const products: Product[] = [
  { id: 1, name: "Cheeni", category: "Grocery", unit: "kg", stock_millis: 10000, purchase_price_paisa: 10000, selling_price_paisa: 15000, low_stock_millis: 2000, low_stock: false, created_at: "2026-12-03T00:00:00Z" },
  { id: 2, name: "Oil", category: "Grocery", unit: "bottle", stock_millis: 8000, purchase_price_paisa: 20000, selling_price_paisa: 4000, low_stock_millis: 1000, low_stock: false, created_at: "2026-12-03T00:00:00Z" },
  { id: 3, name: "Rice", category: "Grocery", unit: "kg", stock_millis: 5000, purchase_price_paisa: 30000, selling_price_paisa: 4000, low_stock_millis: 1000, low_stock: false, created_at: "2026-12-03T00:00:00Z" },
];

const customer: Customer = {
  id: 7,
  name: "Ayesha",
  phone: "03001234567",
  notes: "",
  outstanding_paisa: 0,
  created_at: "2026-12-03T00:00:00Z",
};

function item(partial: Pick<TxItem, "id" | "product_id" | "product_name" | "unit" | "quantity_millis" | "line_total_paisa">): TxItem {
  return { ...partial, unit_price_paisa: 0, cost_paisa: 111 };
}

function transaction(items: TxItem[], description = "Counter sale"): Transaction {
  return {
    id: 40,
    type: "sale",
    status: "confirmed",
    customer_id: customer.id,
    customer_name: customer.name,
    occurred_on: "2026-12-03",
    description,
    total_paisa: items.reduce((sum, row) => sum + row.line_total_paisa, 0),
    items,
    created_at: "2026-12-03T00:00:00Z",
  };
}

const cheeni = item({ id: 1, product_id: 1, product_name: "Cheeni", unit: "kg", quantity_millis: 1000, line_total_paisa: 15000 });
const oil = item({ id: 2, product_id: 2, product_name: "Oil", unit: "bottle", quantity_millis: 2000, line_total_paisa: 8000 });
const rice = item({ id: 3, product_id: 3, product_name: "Rice", unit: "kg", quantity_millis: 1000, line_total_paisa: 4000 });

function pageOf(row: Transaction) {
  return { items: [row], total: 1, page: 1, page_size: 8 };
}

async function renderPage(row: Transaction) {
  vi.mocked(getDashboard).mockResolvedValue({ as_of: "2026-12-03" } as never);
  vi.mocked(getProducts).mockResolvedValue({ items: products });
  vi.mocked(getCustomers).mockResolvedValue({ items: [customer] });
  vi.mocked(getTransactions).mockResolvedValue(pageOf(row));
  render(<TransactionsPage />);
  expect(await screen.findAllByText(row.description)).not.toHaveLength(0);
}

function editButton() {
  return screen.getAllByRole("button", { name: "Edit" })[0];
}

async function openEditor(user: ReturnType<typeof userEvent.setup>) {
  await user.click(editButton());
  expect(await screen.findByRole("heading", { name: "Edit transaction" })).toBeInTheDocument();
  return screen.getByRole("dialog");
}

function savedItems(payload: TransactionInput) {
  return (payload.items ?? []).map((row) => ({
    product_id: row.product_id,
    product_name: row.product_name,
    unit: row.unit,
    quantity_millis: row.quantity_millis,
    line_total_paisa: row.line_total_paisa,
    cost_paisa: row.cost_paisa,
  }));
}

describe("transaction editor", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("saves a single-line edit with the original product, quantity and total", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni]));
    const dialog = await openEditor(user);
    expect(within(dialog).getByLabelText("Quantity 1")).toHaveValue("1");
    expect(within(dialog).getByLabelText("Line total 1")).toHaveValue("150");
    await user.clear(within(dialog).getByLabelText("Description"));
    await user.type(within(dialog).getByLabelText("Description"), "Corrected note");
    vi.mocked(updateTransaction).mockResolvedValue(transaction([cheeni], "Corrected note"));
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));

    expect(updateTransaction).toHaveBeenCalledTimes(1);
    const payload = vi.mocked(updateTransaction).mock.calls[0][1];
    expect(payload).toMatchObject({
      type: "sale",
      customer_id: 7,
      occurred_on: "2026-12-03",
      description: "Corrected note",
    });
    expect(savedItems(payload)).toEqual([
      { product_id: 1, product_name: "Cheeni", unit: "kg", quantity_millis: 1000, line_total_paisa: 15000, cost_paisa: undefined },
    ]);
  });

  it("keeps both lines of a two-line sale", async () => {
    const user = userEvent.setup();
    const row = transaction([cheeni, oil]);
    await renderPage(row);
    expect(screen.getAllByText("Oil 2 bottle · Rs 80.00").length).toBeGreaterThan(0);
    const dialog = await openEditor(user);
    expect(within(dialog).getByLabelText("Product 1")).toHaveValue("1");
    expect(within(dialog).getByLabelText("Product 2")).toHaveValue("2");
    vi.mocked(updateTransaction).mockResolvedValue(row);
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(savedItems(vi.mocked(updateTransaction).mock.calls[0][1])).toEqual([
      { product_id: 1, product_name: "Cheeni", unit: "kg", quantity_millis: 1000, line_total_paisa: 15000, cost_paisa: undefined },
      { product_id: 2, product_name: "Oil", unit: "bottle", quantity_millis: 2000, line_total_paisa: 8000, cost_paisa: undefined },
    ]);
  });

  it("keeps all three lines of a three-line sale", async () => {
    const user = userEvent.setup();
    const row = transaction([cheeni, oil, rice]);
    await renderPage(row);
    const dialog = await openEditor(user);
    expect(within(dialog).getByLabelText("Product 3")).toHaveValue("3");
    vi.mocked(updateTransaction).mockResolvedValue(row);
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(savedItems(vi.mocked(updateTransaction).mock.calls[0][1]).map((row) => row.product_id)).toEqual([1, 2, 3]);
  });

  it("changes one line and leaves the others untouched", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni, oil, rice]));
    const dialog = await openEditor(user);
    const quantity = within(dialog).getByLabelText("Quantity 2");
    await user.clear(quantity);
    await user.type(quantity, "1");
    vi.mocked(updateTransaction).mockResolvedValue(transaction([cheeni, oil, rice]));
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(savedItems(vi.mocked(updateTransaction).mock.calls[0][1])).toEqual([
      { product_id: 1, product_name: "Cheeni", unit: "kg", quantity_millis: 1000, line_total_paisa: 15000, cost_paisa: undefined },
      { product_id: 2, product_name: "Oil", unit: "bottle", quantity_millis: 1000, line_total_paisa: 8000, cost_paisa: undefined },
      { product_id: 3, product_name: "Rice", unit: "kg", quantity_millis: 1000, line_total_paisa: 4000, cost_paisa: undefined },
    ]);
  });

  it("adds a new line to the same request", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni, oil]));
    const dialog = await openEditor(user);
    await user.click(within(dialog).getByRole("button", { name: "Add line" }));
    await user.selectOptions(within(dialog).getByLabelText("Product 3"), "3");
    await user.clear(within(dialog).getByLabelText("Quantity 3"));
    await user.type(within(dialog).getByLabelText("Quantity 3"), "1");
    await user.type(within(dialog).getByLabelText("Line total 3"), "40");
    vi.mocked(updateTransaction).mockResolvedValue(transaction([cheeni, oil, rice]));
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(savedItems(vi.mocked(updateTransaction).mock.calls[0][1])).toEqual([
      { product_id: 1, product_name: "Cheeni", unit: "kg", quantity_millis: 1000, line_total_paisa: 15000, cost_paisa: undefined },
      { product_id: 2, product_name: "Oil", unit: "bottle", quantity_millis: 2000, line_total_paisa: 8000, cost_paisa: undefined },
      { product_id: 3, product_name: "Rice", unit: "kg", quantity_millis: 1000, line_total_paisa: 4000, cost_paisa: undefined },
    ]);
  });

  it("removes one line and keeps the others", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni, oil, rice]));
    const dialog = await openEditor(user);
    await user.click(within(dialog).getByRole("button", { name: "Remove line 2" }));
    expect(within(dialog).queryByLabelText("Product 3")).not.toBeInTheDocument();
    vi.mocked(updateTransaction).mockResolvedValue(transaction([cheeni, rice]));
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(savedItems(vi.mocked(updateTransaction).mock.calls[0][1]).map((row) => row.product_id)).toEqual([1, 3]);
  });

  it("shows every saved line again after the editor is reopened", async () => {
    const user = userEvent.setup();
    const original = transaction([cheeni, oil]);
    const reopened = transaction([cheeni, oil, rice], "Added rice");
    vi.mocked(getTransactions).mockResolvedValueOnce(pageOf(original)).mockResolvedValue(pageOf(reopened));
    vi.mocked(getDashboard).mockResolvedValue({ as_of: "2026-12-03" } as never);
    vi.mocked(getProducts).mockResolvedValue({ items: products });
    vi.mocked(getCustomers).mockResolvedValue({ items: [customer] });
    vi.mocked(updateTransaction).mockResolvedValue(reopened);
    render(<TransactionsPage />);
    expect(await screen.findAllByText("Counter sale")).not.toHaveLength(0);
    const dialog = await openEditor(user);
    await user.click(within(dialog).getByRole("button", { name: "Add line" }));
    await user.selectOptions(within(dialog).getByLabelText("Product 3"), "3");
    await user.clear(within(dialog).getByLabelText("Quantity 3"));
    await user.type(within(dialog).getByLabelText("Quantity 3"), "1");
    await user.type(within(dialog).getByLabelText("Line total 3"), "40");
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    const again = await openEditor(user);
    expect(within(again).getByLabelText("Product 1")).toHaveValue("1");
    expect(within(again).getByLabelText("Product 2")).toHaveValue("2");
    expect(within(again).getByLabelText("Product 3")).toHaveValue("3");
    expect(within(again).getByLabelText("Quantity 3")).toHaveValue("1");
    expect(within(again).getByLabelText("Line total 3")).toHaveValue("40");
  });

  it("keeps the lines on screen when the API rejects the edit", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni, oil]));
    const dialog = await openEditor(user);
    vi.mocked(updateTransaction).mockRejectedValue(new Error("This sale has more than one line for the same product, so the original cost cannot be kept safely."));
    await user.selectOptions(within(dialog).getByLabelText("Product 2"), "1");
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("original cost cannot be kept safely");
    expect(within(dialog).getByLabelText("Product 1")).toHaveValue("1");
    expect(within(dialog).getByLabelText("Product 2")).toHaveValue("1");
    expect(within(dialog).getByLabelText("Quantity 2")).toHaveValue("2");
    expect(screen.getByRole("heading", { name: "Edit transaction" })).toBeInTheDocument();
  });

  it("does not send a second request while the first save is still running", async () => {
    await renderPage(transaction([cheeni]));
    const dialog = await openEditor(userEvent.setup());
    let release: (value: Transaction) => void = () => undefined;
    vi.mocked(updateTransaction).mockReturnValue(new Promise((resolve) => {
      release = resolve;
    }));
    const form = within(dialog).getByRole("button", { name: "Save transaction" }).closest("form");
    expect(form).not.toBeNull();
    fireEvent.submit(form!);
    fireEvent.submit(form!);
    expect(updateTransaction).toHaveBeenCalledTimes(1);
    expect(within(dialog).getByRole("button", { name: "Saving…" })).toBeDisabled();
    release(transaction([cheeni]));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
  });

  it("leaves the saved transaction unchanged when editing is cancelled", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni, oil]));
    const dialog = await openEditor(user);
    const quantity = within(dialog).getByLabelText("Quantity 1");
    await user.clear(quantity);
    await user.type(quantity, "9");
    await user.click(within(dialog).getByRole("button", { name: "Close" }));
    await waitFor(() => expect(screen.queryByRole("dialog")).not.toBeInTheDocument());
    expect(updateTransaction).not.toHaveBeenCalled();
    const again = await openEditor(user);
    expect(within(again).getByLabelText("Quantity 1")).toHaveValue("1");
    expect(within(again).getByLabelText("Quantity 2")).toHaveValue("2");
    expect(within(again).getByLabelText("Line total 2")).toHaveValue("80");
    expect(within(again).getByLabelText("Description")).toHaveValue("Counter sale");
    expect(within(again).getByLabelText("Customer")).toHaveValue("7");
  });

  it("rejects an empty sale and an invalid quantity before calling the API", async () => {
    const user = userEvent.setup();
    await renderPage(transaction([cheeni]));
    const dialog = await openEditor(user);
    await user.click(within(dialog).getByRole("button", { name: "Remove line 1" }));
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Add at least one product line.");
    expect(updateTransaction).not.toHaveBeenCalled();

    await user.click(within(dialog).getByRole("button", { name: "Add line" }));
    await user.selectOptions(within(dialog).getByLabelText("Product 1"), "1");
    await user.clear(within(dialog).getByLabelText("Quantity 1"));
    await user.type(within(dialog).getByLabelText("Quantity 1"), "abc");
    await user.type(within(dialog).getByLabelText("Line total 1"), "150");
    await user.click(within(dialog).getByRole("button", { name: "Save transaction" }));
    expect(await within(dialog).findByRole("alert")).toHaveTextContent("Check quantity and line total. Use numbers only.");
    expect(updateTransaction).not.toHaveBeenCalled();
  });
});
