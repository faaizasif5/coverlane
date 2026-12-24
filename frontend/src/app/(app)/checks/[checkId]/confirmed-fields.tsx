import { Card, CardHeader, CardTitle } from "@/components/ui/card";
import type { ReviewedField } from "@/lib/api/checks";
import { displayValue, FIELD_GROUPS } from "@/lib/fields";

import { ShowEvidenceButton } from "./evidence";

/** What a person confirmed. The rules used only these values. */
export function ConfirmedFields({ fields }: { fields: ReviewedField[] }) {
  const byName = new Map(fields.map((field) => [field.name, field]));
  return (
    <section aria-labelledby="confirmed">
      <Card className="divide-y">
        <CardHeader className="border-b-0">
          <CardTitle id="confirmed">Confirmed fields</CardTitle>
        </CardHeader>
        {FIELD_GROUPS.map((group) => (
          <div key={group.title} className="px-5 py-4">
            <h3 className="text-sm font-semibold">{group.title}</h3>
            <dl className="mt-2 space-y-2 text-sm">
              {group.fields.map(({ name, label }) => {
                const field = byName.get(name);
                return field ? (
                  <Row key={name} field={field} label={label} />
                ) : null;
              })}
            </dl>
          </div>
        ))}
      </Card>
    </section>
  );
}

function Row({ field, label }: { field: ReviewedField; label: string }) {
  const { name, value, confirmed_value: confirmed } = field;
  return (
    <div className="grid grid-cols-[minmax(0,2fr)_minmax(0,3fr)] gap-x-4">
      <dt className="text-muted-foreground">{label.replace(" ($)", "")}</dt>
      <dd className="wrap-anywhere">
        {confirmed === null
          ? "Not on the certificate"
          : displayValue(name, confirmed)}
        {confirmed !== value && (
          <p className="text-muted-foreground">
            {value === null
              ? "Added by a person"
              : `Corrected. The AI read “${displayValue(name, value)}”`}
          </p>
        )}
        <div>
          <ShowEvidenceButton names={[name]} about={label} />
        </div>
      </dd>
    </div>
  );
}
