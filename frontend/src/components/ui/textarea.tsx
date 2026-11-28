import { forwardRef, type TextareaHTMLAttributes } from "react";
import { cn } from "../../utils/cn";

export const Textarea = forwardRef<HTMLTextAreaElement, TextareaHTMLAttributes<HTMLTextAreaElement>>(function Textarea(
  { className, ...props },
  ref,
) {
  return (
    <textarea
      ref={ref}
      className={cn(
        "min-h-28 w-full rounded-2xl border border-sea-soft bg-white px-4 py-3 text-sm text-forest outline-none transition placeholder:text-muted focus:border-sea focus:ring-2 focus:ring-sea/20",
        className,
      )}
      {...props}
    />
  );
});
