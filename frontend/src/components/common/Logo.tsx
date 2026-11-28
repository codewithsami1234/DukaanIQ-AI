export function Logo({ light = false }: { light?: boolean }) {
  return (
    <div className="flex items-center gap-3">
      <svg viewBox="0 0 48 48" className="h-10 w-10 shrink-0" aria-hidden="true">
        <rect width="48" height="48" rx="14" fill={light ? "#E6F4EF" : "#124E4A"} />
        <path d="M10 20.5 24 12l14 8.5V20H10v.5Z" fill={light ? "#176B63" : "#C5E5D8"} />
        <path d="M14 22h20v12.5a2 2 0 0 1-2 2H16a2 2 0 0 1-2-2V22Z" fill={light ? "#124E4A" : "#E6F4EF"} />
        <path d="M22 28.5h4V36h-4v-7.5Z" fill={light ? "#C5E5D8" : "#176B63"} />
        <circle cx="34.5" cy="14.5" r="3.2" fill="#C9A24A" />
      </svg>
      <div>
        <div className={`text-lg font-extrabold leading-none tracking-tight ${light ? "text-white" : "text-forest"}`}>
          Dukaan<span className="text-gold">IQ</span>
          <span className="ml-1 text-[11px] font-bold uppercase tracking-[0.16em]">AI</span>
        </div>
        <p className={`mt-1 text-[11px] ${light ? "text-sea-soft" : "text-muted"}`}>Your shop. Your numbers.</p>
      </div>
    </div>
  );
}
