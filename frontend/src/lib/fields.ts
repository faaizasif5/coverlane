import type { FieldName, ReviewedField } from "@/lib/api/checks";
import { formatDate } from "@/lib/dates";

type Kind = "text" | "date" | "dollars" | "answer";

export interface FieldGroup {
  title: string;
  /** Shown when every field of the group is missing. */
  noneLabel: string;
  fields: { name: FieldName; label: string }[];
}

export const FIELD_GROUPS: FieldGroup[] = [
  {
    title: "Names",
    noneLabel: "The certificate states neither name",
    fields: [
      { name: "insured_name", label: "Insured" },
      { name: "certificate_holder", label: "Certificate holder" },
    ],
  },
  {
    title: "General liability",
    noneLabel: "The certificate has no general liability policy",
    fields: [
      { name: "general_liability_insurer", label: "Insurer" },
      { name: "general_liability_policy_number", label: "Policy number" },
      { name: "general_liability_effective_date", label: "Effective date" },
      { name: "general_liability_expiry_date", label: "Expiry date" },
      {
        name: "general_liability_each_occurrence_limit",
        label: "Limit per occurrence ($)",
      },
      {
        name: "general_liability_aggregate_limit",
        label: "Aggregate limit ($)",
      },
    ],
  },
  {
    title: "Auto liability",
    noneLabel: "The certificate has no auto liability policy",
    fields: [
      { name: "auto_liability_insurer", label: "Insurer" },
      { name: "auto_liability_policy_number", label: "Policy number" },
      { name: "auto_liability_effective_date", label: "Effective date" },
      { name: "auto_liability_expiry_date", label: "Expiry date" },
      { name: "auto_liability_limit", label: "Limit ($)" },
    ],
  },
  {
    title: "Workers’ compensation",
    noneLabel: "The certificate has no workers’ compensation policy",
    fields: [
      { name: "workers_compensation_insurer", label: "Insurer" },
      { name: "workers_compensation_policy_number", label: "Policy number" },
      { name: "workers_compensation_effective_date", label: "Effective date" },
      { name: "workers_compensation_expiry_date", label: "Expiry date" },
    ],
  },
  {
    title: "Umbrella",
    noneLabel: "The certificate has no umbrella policy",
    fields: [
      { name: "umbrella_insurer", label: "Insurer" },
      { name: "umbrella_policy_number", label: "Policy number" },
      { name: "umbrella_effective_date", label: "Effective date" },
      { name: "umbrella_expiry_date", label: "Expiry date" },
      { name: "umbrella_limit", label: "Limit ($)" },
    ],
  },
  {
    title: "Other terms",
    noneLabel: "The certificate states neither term",
    fields: [
      { name: "additional_insured", label: "Holder is an additional insured" },
      { name: "waiver_of_subrogation", label: "Waiver of subrogation" },
    ],
  },
];

export function kindOf(name: FieldName): Kind {
  if (name.endsWith("_date")) return "date";
  if (name.endsWith("_limit")) return "dollars";
  return name === "additional_insured" || name === "waiver_of_subrogation"
    ? "answer"
    : "text";
}

/** Shows a value that the API wrote. */
export function displayValue(name: FieldName, value: string): string {
  switch (kindOf(name)) {
    case "date":
      return formatDate(value);
    case "dollars":
      return `$${groupDigits(value)}`;
    case "answer":
      return value === "yes" ? "Yes" : "No";
    case "text":
      return value;
  }
}

/** Writes 1000000 as 1,000,000. Leaves anything that is not a whole number as it is. */
export function groupDigits(value: string): string {
  return /^\d+$/.test(value) ? value.replace(/\B(?=(\d{3})+$)/g, ",") : value;
}

/** Reads what a person typed, written as the API expects, or says what is wrong. */
export function readTyped(
  name: FieldName,
  typed: string,
): { value: string } | { error: string } {
  const text = typed.trim();
  if (kindOf(name) === "dollars") {
    const digits = text.replace(/[$,\s]/g, "").replace(/^0+(?=\d)/, "");
    return /^\d{1,12}$/.test(digits)
      ? { value: digits }
      : { error: "Enter whole dollars, such as 1,000,000." };
  }
  if (kindOf(name) === "date" && text < "1900") {
    return { error: "Enter a date after 1900." };
  }
  return text.length > 200
    ? { error: "Enter at most 200 characters." }
    : { value: text };
}

/** The quote, unless it says exactly what the value does. */
export function quoteIfDifferent(field: ReviewedField): string | null {
  if (!field.evidence || field.value === null) return null;
  const { quote } = field.evidence;
  const shown = displayValue(field.name, field.value);
  return [field.value, shown].includes(quote) ? null : quote;
}
