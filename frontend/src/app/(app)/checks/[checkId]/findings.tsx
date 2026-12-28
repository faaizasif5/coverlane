import { Check, TriangleAlert } from "lucide-react";

import { Badge } from "@/components/ui/badge";
import {
  Card,
  CardDescription,
  CardHeader,
  CardTitle,
} from "@/components/ui/card";
import type { Finding } from "@/lib/api/checks";
import { withReadableDates } from "@/lib/dates";

import { ShowEvidenceButton } from "./evidence";

export function resultOf(findings: Finding[]): string {
  const issues = findings.filter(({ outcome }) => outcome === "issue").length;
  if (issues === 0) return "No issues found, please review";
  return `${issues} ${issues === 1 ? "issue" : "issues"} found`;
}

export function Findings({ findings }: { findings: Finding[] }) {
  const issues = findings.filter(({ outcome }) => outcome === "issue");
  const passes = findings.filter(({ outcome }) => outcome === "pass");
  return (
    <section aria-labelledby="findings">
      <Card>
        <CardHeader>
          <CardTitle id="findings" className="text-base">
            {resultOf(findings)}
          </CardTitle>
          <CardDescription>
            The confirmed fields, compared with your requirements.
          </CardDescription>
        </CardHeader>
        <ul className="divide-y text-sm">
          {issues.map((finding) => (
            <li
              key={finding.rule}
              className="flex items-start gap-3 bg-destructive-tint px-5 py-3.5"
            >
              <TriangleAlert
                aria-hidden
                className="mt-0.5 size-4 shrink-0 text-destructive"
              />
              <Explanation finding={finding} />
              <Badge variant="destructive" className="bg-card">
                Issue
              </Badge>
            </li>
          ))}
          {passes.map((finding) => (
            <li
              key={finding.rule}
              className="flex items-start gap-3 px-5 py-2.5"
            >
              <Check
                aria-hidden
                className="mt-0.5 size-4 shrink-0 text-muted-foreground"
              />
              <Explanation finding={finding} />
              <Badge variant="outline">Met</Badge>
            </li>
          ))}
        </ul>
      </Card>
    </section>
  );
}

function Explanation({ finding }: { finding: Finding }) {
  const reason = withReadableDates(finding.reason);
  return (
    <div className="min-w-0 flex-1">
      <p
        className={
          finding.outcome === "issue"
            ? "font-medium wrap-anywhere"
            : "wrap-anywhere"
        }
      >
        {reason}
      </p>
      <ShowEvidenceButton names={finding.fields} about={reason} />
    </div>
  );
}
