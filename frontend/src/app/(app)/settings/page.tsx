import type { Metadata } from "next";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { Loading } from "@/components/notice";
import { getOrganization } from "@/lib/api/organization";
import { getRequirements } from "@/lib/api/requirements";
import { brand } from "@/lib/brand";

import { CompanyForm } from "./company-form";
import { RequirementsForm } from "./requirements-form";

export const metadata: Metadata = { title: `Settings | ${brand.name}` };

export default function SettingsPage() {
  return (
    <div className="space-y-6">
      <h1 className="text-2xl font-semibold tracking-tight">Settings</h1>
      <Suspense fallback={<Loading />}>
        <Settings />
      </Suspense>
    </div>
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
    <div className="max-w-lg space-y-6">
      <CompanyForm name={organization.data.name} />
      <RequirementsForm requirements={requirements.data} />
    </div>
  );
}
