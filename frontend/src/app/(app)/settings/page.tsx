import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { Loading } from "@/components/notice";
import { Page } from "@/components/page";
import { getOrganization } from "@/lib/api/organization";
import { getRequirements } from "@/lib/api/requirements";
import { brand } from "@/lib/brand";

import { CompanyForm } from "./company-form";
import { DeleteAccount } from "./delete-account";
import { RequirementsForm } from "./requirements-form";

export const metadata: Metadata = { title: `Settings | ${brand.name}` };

export default function SettingsPage() {
  return (
    <Page
      title="Settings"
      description="What we check every certificate against."
    >
      <Suspense fallback={<Loading />}>
        <Settings />
      </Suspense>
    </Page>
  );
}

async function Settings() {
  const [organization, requirements] = await Promise.all([
    getOrganization(),
    getRequirements(),
  ]);
  if (organization.status !== "ok") {
    return <LoadProblem />;
  }
  if (requirements.status !== "ok") {
    return <LoadProblem />;
  }
  return (
    <div className="space-y-8 divide-y *:not-last:pb-8">
      <CompanyForm name={organization.data.name} />
      <RequirementsForm requirements={requirements.data} />
      {/* A demo is deleted by itself. */}
      {!organization.data.demo_ends_at && (
        <DeleteAccount name={organization.data.name} />
      )}
    </div>
  );
}
