import { Badge } from "@/components/ui/badge";
import type { Finding } from "@/lib/api/checks";

import { ShowEvidenceButton } from "./evidence";

export function Findings({ findings }: { findings: Finding[] }) {
  const issues = findings.filter(({ outcome }) => outcome === "issue");
  const passes = findings.filter(({ outcome }) => outcome === "pass");
  return (
    <section aria-labelledby="findings" className="space-y-3">
      <h2 id="findings" className="font-medium">
        {issues.length === 0
          ? "No issues found, please review"
          : `${issues.length} ${issues.length === 1 ? "issue" : "issues"} found`}
      </h2>
      <ul className="divide-y rounded-lg border bg-card text-sm">
        {[...issues, ...passes].map((finding) => (
          <li key={finding.rule} className="flex items-start gap-3 px-5 py-3">
            <Badge
              variant={finding.outcome === "issue" ? "destructive" : "outline"}
              className="mt-px w-14"
            >
              {finding.outcome === "issue" ? "Issue" : "Met"}
            </Badge>
            <div className="min-w-0">
              <p className="break-words">{finding.reason}</p>
              <ShowEvidenceButton
                names={finding.fields}
                about={finding.reason}
              />
            </div>
          </li>
        ))}
      </ul>
    </section>
  );
}
