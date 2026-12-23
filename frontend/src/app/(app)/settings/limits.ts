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
