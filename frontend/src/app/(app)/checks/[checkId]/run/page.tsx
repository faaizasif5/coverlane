import type { Metadata } from "next";
import { Suspense } from "react";

import { Loading } from "@/components/notice";
import { Page } from "@/components/page";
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
    <Suspense
      fallback={
        <Page>
          <Loading />
        </Page>
      }
    >
      <Run params={params} />
    </Suspense>
  );
}

async function Run({
  params,
}: Pick<PageProps<"/checks/[checkId]/run">, "params">) {
  const { checkId } = await params;
  const result = await getRun(checkId);
  if (result.status !== "ok") {
    return (
      <Page>
        <CheckProblem problem={result} />
      </Page>
    );
  }

  const run = result.data;
  return (
    <Page
      crumbs={[
        { label: "Vendors", href: "/vendors" },
        { label: run.vendor.name, href: `/vendors/${run.vendor.id}` },
        {
          label: `Coverage on ${formatDate(run.as_of)}`,
          href: `/checks/${run.id}`,
        },
      ]}
      title="Steps"
      description={
        <>
          <p>
            {run.vendor.name}, coverage on {formatDate(run.as_of)}
          </p>
          {run.sample && <SampleNote />}
        </>
      }
    >
      {/* Breaking a check opens another run on this same page. */}
      <LiveRun key={run.id} loaded={run}>
        {run.can_break && <BreakIt vendorId={run.vendor.id} />}
      </LiveRun>
    </Page>
  );
}
