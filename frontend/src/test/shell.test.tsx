import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { MemoryRouter, Route, Routes } from "react-router-dom";
import { AppShell } from "../components/layout/AppShell";
import { AuthProvider } from "../hooks/useAuth";

vi.mock("../services/api", () => ({
  TOKEN_KEY: "dukaaniq_token",
  me: vi.fn(),
  login: vi.fn(),
  register: vi.fn(),
  logoutSession: vi.fn(async () => undefined),
}));

const pages = ["/", "/inventory", "/transactions", "/reports"] as const;

function ShellAt({ path }: { path: string }) {
  return (
    <MemoryRouter initialEntries={[path]}>
      <AuthProvider>
        <Routes>
          <Route element={<AppShell />}>
            <Route path="/" element={<article style={{ height: 2400 }}>Dashboard ledger</article>} />
            <Route path="/inventory" element={<article style={{ height: 2400 }}>Inventory ledger</article>} />
            <Route path="/transactions" element={<article style={{ height: 2400 }}>Transactions ledger</article>} />
            <Route path="/reports" element={<article style={{ height: 2400 }}>Reports ledger</article>} />
          </Route>
        </Routes>
      </AuthProvider>
    </MemoryRouter>
  );
}

describe("fixed desktop sidebar", () => {
  it.each(pages)("keeps the sidebar fixed while %s content is the scroller", (path) => {
    const { unmount } = render(<ShellAt path={path} />);
    const shell = screen.getByTestId("desktop-sidebar").parentElement;
    const sidebar = screen.getByTestId("desktop-sidebar");
    const scroller = screen.getByTestId("app-scroll");

    expect(shell?.className).toContain("lg:h-dvh");
    expect(shell?.className).toContain("lg:overflow-hidden");
    expect(shell?.className).toContain("overflow-x-hidden");
    expect(sidebar.className).toContain("h-dvh");
    expect(sidebar.className).toContain("lg:flex");
    expect(sidebar.className).not.toContain("lg:hidden");
    expect(scroller.className).toContain("lg:h-dvh");
    expect(scroller.className).toContain("lg:overflow-y-auto");
    expect(scroller.className).toContain("min-w-0");
    expect(sidebar.querySelector("nav")?.className).toContain("overflow-y-auto");
    expect(screen.getByRole("link", { name: "Inventory" })).toBeInTheDocument();
    expect(screen.getByRole("link", { name: "Reports" })).toBeInTheDocument();
    unmount();
  });

  it("changes the page without removing the sidebar", async () => {
    const user = userEvent.setup();
    render(<ShellAt path="/" />);
    const sidebar = screen.getByTestId("desktop-sidebar");
    expect(screen.getByText("Dashboard ledger")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Inventory" }));
    expect(screen.getByText("Inventory ledger")).toBeInTheDocument();
    expect(sidebar.isConnected).toBe(true);
    await user.click(screen.getByRole("link", { name: "Transactions" }));
    expect(screen.getByText("Transactions ledger")).toBeInTheDocument();
    await user.click(screen.getByRole("link", { name: "Reports" }));
    expect(screen.getByText("Reports ledger")).toBeInTheDocument();
    expect(screen.getByTestId("desktop-sidebar")).toBe(sidebar);
  });

  it("opens the mobile drawer and does not turn it into a permanent sidebar", async () => {
    const user = userEvent.setup();
    render(<ShellAt path="/" />);
    const opener = screen.getByRole("button", { name: "Open menu" });
    expect(opener.className).toContain("lg:hidden");
    expect(screen.getByTestId("desktop-sidebar").className).toContain("hidden");
    await user.click(opener);
    expect(screen.getByRole("button", { name: "Close menu" })).toBeInTheDocument();
    expect(screen.getByRole("button", { name: "Close" })).toBeInTheDocument();
    await user.click(screen.getByRole("button", { name: "Close menu" }));
    expect(screen.queryByRole("button", { name: "Close menu" })).not.toBeInTheDocument();
  });
});
