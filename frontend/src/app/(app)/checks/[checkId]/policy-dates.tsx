import {
  CoverageTimeline,
  type PolicyDates as Dates,
} from "@/components/coverage-timeline";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { ReviewedField } from "@/lib/api/checks";
import { FIELD_GROUPS } from "@/lib/fields";

/** The dates that a person confirmed, against the day that the check is about. */
export function PolicyDates({
  fields,
  day,
}: {
  fields: ReviewedField[];
  day: string;
}) {
  const policies = FIELD_GROUPS.flatMap(({ title, fields: names }): Dates[] => {
    // A policy that is not on the certificate has nothing to draw.
    const confirmed = fields.filter(
      ({ name, confirmed_value: value }) =>
        value !== null && names.some((field) => field.name === name),
    );
    const isPolicy = names.some(({ name }) => name.endsWith("_expiry_date"));
    if (!isPolicy || confirmed.length === 0) return [];
    const dateOf = (end: string) =>
      confirmed.find(({ name }) => name.endsWith(end))?.confirmed_value ?? null;
    return [
      {
        name: title,
        from: dateOf("_effective_date"),
        until: dateOf("_expiry_date"),
      },
    ];
  });
  if (policies.length === 0) return null;
  return (
    <section aria-labelledby="policy-dates">
      <Card>
        <CardHeader>
          <CardTitle id="policy-dates">Policy dates</CardTitle>
          <CardDescription>
            The confirmed dates against the day you asked about.
          </CardDescription>
        </CardHeader>
        <CardContent>
          <CoverageTimeline
            policies={policies}
            day={day}
            dayLabel="Checked for"
          />
        </CardContent>
      </Card>
    </section>
  );
}
