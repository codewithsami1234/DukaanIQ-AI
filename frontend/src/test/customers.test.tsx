import { render, screen, within } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CustomersPage } from "../pages/CustomersPage";
import { ApiError, createCustomer, getCustomers } from "../services/api";

vi.mock("../services/api", () => {
  class ApiError extends Error {
    status: number;
    matches?: { id: number; name: string; phone: string }[];

    constructor(status: number, message: string, matches?: { id: number; name: string; phone: string }[]) {
      super(message);
      this.name = "ApiError";
      this.status = status;
      this.matches = matches;
    }
  }
  return {
    ApiError,
    getCustomers: vi.fn(async () => ({ items: [] })),
    createCustomer: vi.fn(),
    updateCustomer: vi.fn(),
    deleteCustomer: vi.fn(),
  };
});

describe("duplicate customer confirmation", () => {
  it("asks before saving a second person with the same name", async () => {
    const user = userEvent.setup();
    vi.mocked(createCustomer)
      .mockRejectedValueOnce(
        new ApiError(409, "A customer with this name already exists in this shop. Confirm if this is a different person.", [
          { id: 1, name: "Ali", phone: "03001112233" },
        ]),
      )
      .mockResolvedValueOnce({
        id: 2,
        name: "Ali",
        phone: "",
        notes: "",
        outstanding_paisa: 0,
        created_at: "2026-12-02T00:00:00Z",
      });
    render(<CustomersPage />);
    await user.click(await screen.findByRole("button", { name: "Add customer" }));
    const form = screen.getByTestId("customer-form");
    await user.type(within(form).getByLabelText("Name"), "Ali");
    await user.click(within(form).getByRole("button", { name: "Add customer" }));
    expect(await screen.findByText(/Histories are not merged/)).toBeInTheDocument();
    expect(screen.getByText(/Ali · 03001112233/)).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Save as a different person" }));
    expect(createCustomer).toHaveBeenLastCalledWith(expect.objectContaining({ name: "Ali", confirm_duplicate: true }));
    expect(getCustomers).toHaveBeenCalled();
  });
});
