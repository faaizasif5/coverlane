/** Keep it on the page while it is empty, so screen readers announce the text. */
export function Saved({ children }: { children: string | null }) {
  return (
    <p role="status" className="text-sm text-muted-foreground empty:hidden">
      {children}
    </p>
  );
}
