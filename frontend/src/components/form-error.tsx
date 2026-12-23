/** Keep it on the page while there is no error, so screen readers announce a new one. */
export function FormError({ children }: { children?: string | null }) {
  return (
    <p
      role="alert"
      className="text-sm font-medium text-destructive empty:hidden"
    >
      {children}
    </p>
  );
}
