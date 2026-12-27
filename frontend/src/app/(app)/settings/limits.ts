import type { Requirements } from "@/lib/api/requirements";

export const LIMITS = [
  {
    name: "general_liability_each_occurrence",
    label: "General liability limit per occurrence",
  },
  {
    name: "general_liability_aggregate",
    label: "General liability aggregate limit",
  },
  { name: "auto_liability", label: "Auto liability limit" },
] as const;

export type LimitName = (typeof LIMITS)[number]["name"];

export interface TypedRequirements {
  limits: Record<LimitName, string>;
  additionalInsured: boolean;
}

// The API has the same limit.
const MAX_DOLLARS = 1_000_000_000;

export const LIMIT_NEEDED =
  "Enter a whole number of dollars, up to $1,000,000,000.";

/** Accepts "$1,000,000" as well as "1000000". Anything else is `NaN`. */
export function readDollars(text: string): number {
  const digits = text.replace(/[$,\s]/g, "");
  return /^\d+$/.test(digits) && Number(digits) <= MAX_DOLLARS
    ? Number(digits)
    : NaN;
}

/** The requirements as a person reads and types them. */
export function toForm(requirements: Requirements): TypedRequirements {
  return {
    limits: Object.fromEntries(
      LIMITS.map(({ name }) => [
        name,
        `$${requirements[name].toLocaleString("en-US")}`,
      ]),
    ) as Record<LimitName, string>,
    additionalInsured: requirements.additional_insured,
  };
}
