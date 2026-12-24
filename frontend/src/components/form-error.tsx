import { CircleAlert } from "lucide-react";
import { cn } from "cn";

/** Keep it on the page while there is no error, so screen readers announce a new one. */
export function FormError({
  tone = "error",
  children,
}: {
  /** A warning is for something that nobody did wrong. */
  tone?: "error" | "warning";
  children?: string | null | undefined;
}) {
  return (
    <p
      role="alert"
      className={cn(
        "flex items-start gap-2 rounded-md px-3 py-2 text-sm font-medium empty:hidden",
        tone === "warning"
          ? "bg-warning-tint text-warning-text"
          : "bg-destructive-tint text-destructive-text",
      )}
    >
      {children && (
        <>
          <CircleAlert aria-hidden className="mt-0.5 size-4 shrink-0" />
          <span>{children}</span>
        </>
      )}
    </p>
  );
}
