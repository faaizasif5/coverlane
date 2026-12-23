import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { Loading } from "@/components/notice";
import { SampleNote } from "@/components/sample-note";
import { getRun } from "@/lib/api/checks";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";

import { CheckProblem } from "../check-problem";
import { BreakIt } from "./break-it";
import { LiveRun } from "./live-run";

export const metadata: Metadata = { title: `Steps | ${brand.name}` };

export default function RunPage({
  params,
}: PageProps<"/checks/[checkId]/run">) {
  return (
    <Suspense fallback={<Loading />}>
      <Run params={params} />
    </Suspense>
  );
}

async function Run({
  params,
}: Pick<PageProps<"/checks/[checkId]/run">, "params">) {
  const { checkId } = await params;
  const result = await getRun(checkId);
  if (result.status !== "ok") return <CheckProblem problem={result} />;

  const run = result.data;
  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <Link
          href={`/checks/${run.id}`}
          className="text-sm text-primary underline-offset-4 hover:underline"
        >
          Back to the check
        </Link>
        <div>
          <h1 className="text-2xl font-semibold tracking-tight">Steps</h1>
          <p className="break-words text-muted-foreground">
            {run.vendor.name}, coverage on {formatDate(run.as_of)}
          </p>
          {run.sample && <SampleNote />}
        </div>
      </div>
      {/* Breaking a check opens another run on this same page. */}
      <LiveRun key={run.id} loaded={run} />
      {run.can_break && <BreakIt vendorId={run.vendor.id} />}
    </div>
  );
}
