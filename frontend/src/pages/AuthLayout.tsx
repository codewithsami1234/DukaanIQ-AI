import type { ReactNode } from "react";
import { Logo } from "../components/common/Logo";

export function AuthPanel({ title, text, children }: { title: string; text: string; children: ReactNode }) {
  return (
    <div className="grid min-h-screen lg:grid-cols-2">
      <section className="hidden bg-brand px-12 py-12 text-white lg:flex lg:flex-col lg:justify-between">
        <Logo light />
        <div>
          <p className="text-sm uppercase tracking-[0.2em] text-sea-soft">National Hackathon 2026</p>
          <h1 className="mt-4 max-w-md text-4xl font-extrabold leading-tight">Your Shop. Your Numbers. Your Intelligence.</h1>
          <p className="mt-4 max-w-md text-sea-soft">A ledger for grocery stores, wholesalers, and home businesses in Pakistan. The assistant reads Roman Urdu, then waits for you to confirm.</p>
        </div>
        <p className="text-xs text-sea-soft">COMSATS Sahiwal × ILC × Devsinc · Runs locally without a paid AI key</p>
      </section>
      <section className="flex items-center justify-center px-4 py-10">
        <div className="w-full max-w-xl">
          <div className="mb-6 lg:hidden"><Logo /></div>
          <h2 className="text-2xl font-extrabold text-forest">{title}</h2>
          <p className="mt-2 text-sm text-muted">{text}</p>
          <div className="mt-6 rounded-3xl border border-sea-pale bg-white p-5 shadow-soft sm:p-7">{children}</div>
        </div>
      </section>
    </div>
  );
}
