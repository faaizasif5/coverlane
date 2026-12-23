import type { Rule } from "@/lib/api/vendors";

const LABELS: Record<Rule, string> = {
  general_liability_in_force: "General liability in force",
  general_liability_each_occurrence: "General liability limit per occurrence",
  general_liability_aggregate: "General liability aggregate limit",
  workers_compensation_in_force: "Workers’ compensation in force",
  auto_liability: "Auto liability",
  insured_name: "Insured name",
  certificate_holder: "Certificate holder",
  additional_insured: "Additional insured",
};

export function listRules(rules: Rule[]): string {
  return rules.map((rule) => LABELS[rule]).join(", ");
}
