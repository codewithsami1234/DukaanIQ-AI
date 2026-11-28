import type { ReactNode } from "react";
import { PackageOpen } from "lucide-react";

export function ErrorBanner({ message }: { message?: string | null }) {
  if (!message) return null;
  return (
    <div role="alert" className="rounded-xl border border-clay/20 bg-clay/10 px-3 py-2 text-sm text-clay">
      {message}
    </div>
  );
}

export function EmptyState({ title, body, action }: { title: string; body: string; action?: ReactNode }) {
  return (
    <div className="rounded-2xl border border-dashed border-sea-soft bg-sea-pale/40 px-5 py-8 text-center">
      <PackageOpen className="mx-auto mb-3 text-sea" size={28} />
      <h3 className="font-bold text-forest">{title}</h3>
      <p className="mx-auto mt-1 max-w-md text-sm text-muted">{body}</p>
      {action ? <div className="mt-4">{action}</div> : null}
    </div>
  );
}

export function Field({ label, error, children }: { label: string; error?: string; children: ReactNode }) {
  return (
    <label className="block space-y-1.5">
      <span className="text-sm font-semibold text-forest">{label}</span>
      {children}
      {error ? <span className="block text-xs text-clay">{error}</span> : null}
    </label>
  );
}
