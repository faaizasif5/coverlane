import type { Metadata } from "next";

import { ALL_VENDORS, Page } from "@/components/page";
import { SampleNote } from "@/components/sample-note";
import { LoadProblem } from "@/components/load-problem";
import { getRun } from "@/lib/api/checks";
import { getOrganization } from "@/lib/api/organization";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";

import { CheckProblem } from "../check-problem";
import { BreakIt } from "./break-it";
import { ForgetSent } from "../forget-sent";
import { LiveRun } from "./live-run";

export const metadata: Metadata = { title: `Steps | ${brand.name}` };

export default async function RunPage({
  params,
}: PageProps<"/checks/[checkId]/run">) {
  const { checkId } = await params;
  const [result, organization] = await Promise.all([
    getRun(checkId),
    getOrganization(),
  ]);
  if (result.status !== "ok") {
    return (
      <Page>
        <CheckProblem problem={result} />
      </Page>
    );
  }

  if (organization.status !== "ok") {
    return (
      <Page>
        <LoadProblem />
      </Page>
    );
  }

  const run = result.data;
  return (
    <Page
      crumbs={[
        ALL_VENDORS,
        { label: run.vendor.name, href: `/vendors/${run.vendor.id}` },
        {
          label: `Coverage on ${formatDate(run.as_of)}`,
          href: `/checks/${run.id}`,
          back: "Back to the check",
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
      {/* A check that was broken on purpose opens this page after each decision. */}
      <ForgetSent checkId={run.id} status={run.status} />
      {/* Breaking a check opens another run on this same page. */}
      <LiveRun
        key={run.id}
        loaded={run}
        isGuest={organization.data.demo_ends_at !== null}
      >
        {run.can_break && <BreakIt vendorId={run.vendor.id} />}
      </LiveRun>
    </Page>
  );
}
