import { forwardRef, type InputHTMLAttributes } from "react";
import { cn } from "../../utils/cn";

export const Input = forwardRef<HTMLInputElement, InputHTMLAttributes<HTMLInputElement>>(function Input(
  { className, ...props },
  ref,
) {
  return (
    <input
      ref={ref}
      className={cn(
        "flex h-11 w-full rounded-xl border border-sea-soft bg-white px-3 text-sm text-forest outline-none transition placeholder:text-muted focus:border-sea focus:ring-2 focus:ring-sea/20",
        className,
      )}
      {...props}
    />
  );
});
