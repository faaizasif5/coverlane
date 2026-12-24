import { CircleCheck } from "lucide-react";

/** Keep it on the page while it is empty, so screen readers announce the text. */
export function Saved({ children }: { children: string | null }) {
  return (
    <p
      role="status"
      className="flex items-center gap-2 text-sm font-medium text-success-text empty:hidden"
    >
      {children && (
        <>
          <CircleCheck aria-hidden className="size-4 shrink-0 text-success" />
          {children}
        </>
      )}
    </p>
  );
}
