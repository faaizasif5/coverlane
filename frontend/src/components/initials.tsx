import { cn } from "cn";

/** Two letters that help to find a company again. Its name always stands next to them. */
export function Initials({
  name,
  className,
}: {
  name: string;
  className?: string;
}) {
  const [first = "", second = ""] = name.split(/\s+/).filter(Boolean);
  return (
    <span
      aria-hidden
      className={cn(
        "grid size-9 shrink-0 place-items-center rounded-md bg-accent text-xs font-semibold text-link uppercase select-none",
        className,
      )}
    >
      {[...first].slice(0, 1)}
      {[...second].slice(0, 1)}
    </span>
  );
}
