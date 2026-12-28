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
  const shown = displayValue(field.name, field.value).replace(/\s/g, " ");
  return [field.value, shown].includes(quote) ? null : quote;
}

/** Where the certificate states a field, and how, if that differs from the value. */
export function sourceOf(field: ReviewedField): string | null {
  if (!field.evidence) return null;
  const { page } = field.evidence;
  const quote = quoteIfDifferent(field);
  if (!quote) return `Page ${page}`;
  // The form has a narrow column with one letter for some answers.
  return kindOf(field.name) === "answer" && /^[a-z]$/i.test(quote)
    ? `Marked “${quote.toUpperCase()}” on page ${page}`
    : `Page ${page}: “${quote}”`;
}

/** The text of a field's input before a person changes it. */
export function editable(name: FieldName, value: string | null): string {
  if (value === null) return "";
  return kindOf(name) === "dollars" ? groupDigits(value) : value;
}

/** The key of the question about the remarks, among the errors. */
export const REMARKS = "remarks";

/** A person's answer about text with a date or an amount that nothing explains (ADR 32). */
export interface RemarksAnswer {
  /** Fields that wait only for this answer. */
  fields: FieldName[];
  /** Whether the text is about something else, or null without an answer. */
  changeNothing: boolean | null;
}

export interface Answers {
  /** What each field's input says. */
  texts: Record<string, string>;
  /** Names of fields, and titles of groups for their missing fields. */
  absent: ReadonlySet<string>;
  /** Unconfirmed values that the person says they compared with the document. */
  compared: ReadonlySet<string>;
  /** Null if there is nothing to ask about. */
  remarks: RemarksAnswer | null;
}

export interface Reading {
  values: Record<string, string | null>;
  notOnCertificate: FieldName[];
  compared: FieldName[];
  remarksChangeNothing: boolean;
  /** What stops the confirmation, by the name of a field, the title of a group, or REMARKS. */
  errors: Record<string, string>;
  /** How many fields the errors are about, and the question about the remarks. */
  open: number;
}

/** The fields as they count after the answer. The API decides the same way. */
export function settle(
  fields: ReviewedField[],
  remarks: RemarksAnswer | null,
): ReviewedField[] {
  if (!remarks?.changeNothing) return fields;
  return fields.map((field) => {
    if (!remarks.fields.includes(field.name)) return field;
    return {
      ...field,
      status: field.status === "unconfirmed" ? "found" : "missing",
    };
  });
}

/**
 * Whether the field still has a value that nothing else on the certificate confirms. Writing the
 * same value differently, such as 1000000 for 1,000,000, does not change it.
 */
export function mustCompare(
  { name, status, value }: ReviewedField,
  text: string,
): boolean {
  if (status !== "unconfirmed") return false;
  const typed = readTyped(name, text);
  return "value" in typed && typed.value === value;
}

/**
 * Reads a person's answers. A field can only stay empty if they say that it is not on the
 * certificate: one by one, or together for the ones reported as missing. An unconfirmed value can
 * only stay as it is if they say that they compared it.
 */
export function readAnswers(
  fields: ReviewedField[],
  { texts, absent, compared, remarks }: Answers,
): Reading {
  const byName = new Map(
    settle(fields, remarks).map((field) => [field.name, field]),
  );
  const reading: Reading = {
    values: {},
    notOnCertificate: [],
    compared: [],
    remarksChangeNothing: remarks?.changeNothing ?? false,
    errors: {},
    open: 0,
  };
  if (remarks?.changeNothing === null) {
    reading.errors[REMARKS] =
      "Look at the text on the certificate, then choose an answer.";
    reading.open += 1;
  }
  for (const group of FIELD_GROUPS) {
    for (const { name } of group.fields) {
      const text = texts[name] ?? "";
      const field = byName.get(name);
      if (field && mustCompare(field, text)) {
        if (!compared.has(name)) {
          reading.errors[name] =
            "Compare it with the certificate. Correct it, or tick this box.";
          reading.open += 1;
          continue;
        }
        reading.compared.push(name);
      }
      if (text.trim()) {
        const typed = readTyped(name, text);
        if ("error" in typed) {
          reading.errors[name] = typed.error;
          reading.open += 1;
        } else {
          reading.values[name] = typed.value;
        }
        continue;
      }
      const isMissing = field?.status === "missing";
      const key = isMissing ? group.title : name;
      if (absent.has(key)) {
        reading.values[name] = null;
        reading.notOnCertificate.push(name);
      } else {
        reading.errors[key] = isMissing
          ? "Look for these on the certificate. Fill them in, or tick this box."
          : "Enter a value, or tick the box.";
        reading.open += 1;
      }
    }
  }
  return reading;
}

/** Counts answers. It never says that a person has compared them with the document. */
export function progressOf({
  values,
  notOnCertificate,
  errors,
  open,
}: Reading): string {
  const absent = notOnCertificate.length;
  const answered = Object.keys(values).length;
  // The question is not a field.
  const openFields = errors[REMARKS] ? open - 1 : open;
  return [
    `${answered - absent} of ${answered + openFields} filled in`,
    absent > 0 && `${absent} not on the certificate`,
    open > 0 && `${open} ${open === 1 ? "needs" : "need"} you`,
  ]
    .filter(Boolean)
    .join(", ");
}
