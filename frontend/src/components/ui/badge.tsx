import type { HTMLAttributes } from "react";
import { cn } from "../../utils/cn";

const tones: Record<string, string> = {
  sale: "bg-sea-pale text-sea-deep",
  purchase: "bg-mint text-sea-deep",
  expense: "bg-gold/20 text-forest",
  credit: "bg-gold/30 text-forest",
  repayment: "bg-sea-soft text-sea-deep",
  void: "bg-clay/10 text-clay",
  neutral: "bg-sea-pale text-muted",
};

export function Badge({ className, tone = "neutral", ...props }: HTMLAttributes<HTMLSpanElement> & { tone?: string }) {
  return <span className={cn("inline-flex rounded-full px-2.5 py-1 text-xs font-semibold capitalize", tones[tone] ?? tones.neutral, className)} {...props} />;
}
