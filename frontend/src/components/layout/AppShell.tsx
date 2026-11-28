import * as DropdownMenu from "@radix-ui/react-dropdown-menu";
import {
  BarChart3,
  LayoutDashboard,
  Lightbulb,
  LogOut,
  Menu,
  Package,
  Receipt,
  Settings,
  Sparkles,
  Store,
  Users,
  Wallet,
  X,
} from "lucide-react";
import { useState } from "react";
import { NavLink, Outlet, useNavigate } from "react-router-dom";
import { useAuth } from "../../hooks/useAuth";
import { Logo } from "../common/Logo";

const links = [
  { to: "/", label: "Dashboard", icon: LayoutDashboard },
  { to: "/assistant", label: "AI Assistant", icon: Sparkles },
  { to: "/transactions", label: "Transactions", icon: Receipt },
  { to: "/inventory", label: "Inventory", icon: Package },
  { to: "/customers", label: "Customers", icon: Users },
  { to: "/udhaar", label: "Udhaar Ledger", icon: Wallet },
  { to: "/reports", label: "Reports", icon: BarChart3 },
  { to: "/insights", label: "Business Insights", icon: Lightbulb },
  { to: "/settings", label: "Settings", icon: Settings },
];

export function AppShell() {
  const { shop, user, logout } = useAuth();
  const navigate = useNavigate();
  const [open, setOpen] = useState(false);

  const nav = (
    <nav className="mt-8 min-h-0 flex-1 space-y-1 overflow-y-auto">
      {links.map((link) => (
        <NavLink
          key={link.to}
          to={link.to}
          end={link.to === "/"}
          onClick={() => setOpen(false)}
          className={({ isActive }) =>
            `flex items-center gap-3 rounded-xl px-3 py-2.5 text-sm font-semibold transition ${
              isActive ? "bg-white/15 text-white shadow-inner" : "text-sea-soft hover:bg-white/10 hover:text-white"
            }`
          }
        >
          <link.icon size={18} />
          {link.label}
        </NavLink>
      ))}
    </nav>
  );

  return (
    <div className="min-h-screen overflow-x-hidden bg-cream lg:grid lg:h-dvh lg:grid-cols-[260px_1fr] lg:overflow-hidden">
      <aside data-testid="desktop-sidebar" className="hidden h-dvh min-h-0 flex-col overflow-hidden bg-brand px-4 py-6 text-white lg:flex">
        <Logo light />
        {nav}
      </aside>
      {open ? (
        <div className="fixed inset-0 z-40 lg:hidden">
          <button className="absolute inset-0 bg-forest/50" aria-label="Close menu" onClick={() => setOpen(false)} />
          <aside className="relative flex h-full w-[min(84vw,280px)] flex-col overflow-hidden bg-brand px-4 py-6 text-white">
            <div className="flex items-start justify-between">
              <Logo light />
              <button className="rounded-lg p-1 text-white" aria-label="Close" onClick={() => setOpen(false)}>
                <X size={18} />
              </button>
            </div>
            {nav}
          </aside>
        </div>
      ) : null}
      <div data-testid="app-scroll" className="min-w-0 lg:h-dvh lg:overflow-y-auto">
        <header className="sticky top-0 z-30 flex items-center justify-between gap-3 border-b border-sea-pale bg-cream/90 px-4 py-3 backdrop-blur md:px-8">
          <button className="rounded-xl border border-sea-pale bg-white p-2 lg:hidden" aria-label="Open menu" onClick={() => setOpen(true)}>
            <Menu size={18} />
          </button>
          <div className="min-w-0">
            <p className="truncate text-sm font-bold text-forest">{shop?.name ?? "DukaanIQ AI"}</p>
            <p className="truncate text-xs text-muted">{shop?.category} · {shop?.currency}</p>
          </div>
          <DropdownMenu.Root>
            <DropdownMenu.Trigger className="flex items-center gap-2 rounded-xl border border-sea-pale bg-white px-3 py-2 text-sm font-semibold text-forest">
              <Store size={16} className="text-sea" />
              <span className="max-w-32 truncate">{shop?.owner_name ?? "Account"}</span>
            </DropdownMenu.Trigger>
            <DropdownMenu.Portal>
              <DropdownMenu.Content className="z-50 w-56 rounded-xl border border-sea-pale bg-white p-2 shadow-soft" align="end">
                <div className="px-2 py-1.5 text-xs text-muted">{user?.email}</div>
                <DropdownMenu.Item className="cursor-pointer rounded-lg px-2 py-2 text-sm outline-none hover:bg-sea-pale" onSelect={() => navigate("/settings")}>
                  Settings
                </DropdownMenu.Item>
                <DropdownMenu.Item
                  className="flex cursor-pointer items-center gap-2 rounded-lg px-2 py-2 text-sm text-clay outline-none hover:bg-clay/10"
                  onSelect={() => {
                    logout();
                    navigate("/login");
                  }}
                >
                  <LogOut size={14} /> Log out
                </DropdownMenu.Item>
              </DropdownMenu.Content>
            </DropdownMenu.Portal>
          </DropdownMenu.Root>
        </header>
        <main className="min-w-0 px-4 py-6 md:px-8 md:py-8">
          <Outlet />
        </main>
      </div>
    </div>
  );
}
