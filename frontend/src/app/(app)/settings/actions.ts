"use server";

import { refresh } from "next/cache";

import { renameOrganization } from "@/lib/api/organization";
import {
  changeRequirements,
  getRequirements,
  type Requirements,
} from "@/lib/api/requirements";
import { explain, NAME_NEEDED } from "@/lib/explain-problem";

import {
  type LimitName,
  LIMITS,
  toForm,
  type TypedRequirements,
} from "./limits";

export interface CompanyState {
  name: string;
  error?: string;
  isSaved?: boolean;
}

export async function saveCompany(
  _previous: CompanyState,
  form: FormData,
): Promise<CompanyState> {
  const name = String(form.get("name") ?? "");
  const result = await renameOrganization(name);
  if (result.status !== "ok") {
    return { name, error: explain(result, NAME_NEEDED) };
  }
  // The header shows it too.
  refresh();
  return { name: result.data.name, isSaved: true };
}

export interface RequirementsState {
  // Shown again after a failed attempt, so nothing must be retyped.
  typed: TypedRequirements;
  version: number;
  error?: string;
  /** Someone else saved first. */
  hasConflict?: boolean;
  isSaved?: boolean;
}

export async function saveRequirements(
  { version }: RequirementsState,
  form: FormData,
): Promise<RequirementsState> {
  const typed: TypedRequirements = {
    limits: Object.fromEntries(
      LIMITS.map(({ name }) => [name, String(form.get(name) ?? "")]),
    ) as Record<LimitName, string>,
    additionalInsured: form.get("additional_insured") !== null,
  };
  const limits = Object.fromEntries(
    LIMITS.map(({ name }) => [name, readDollars(typed.limits[name])]),
  ) as Record<LimitName, number>;
  if (Object.values(limits).some(Number.isNaN)) {
    return { typed, version, error: LIMITS_NEEDED };
  }

  const result = await changeRequirements({
    ...limits,
    additional_insured: typed.additionalInsured,
    based_on_version: version,
  });
  if (result.status === "ok") {
    // Otherwise the browser's Back button shows the old ones.
    refresh();
    return { ...shown(result.data), isSaved: true };
  }
  if (result.status === "refused" && result.code === "requirements_changed") {
    const current = await getRequirements();
    if (current.status === "ok") {
      refresh();
      return {
        ...shown(current.data),
        hasConflict: true,
        error:
          "These have changed since you opened this page, so yours were not saved. Here are the current ones.",
      };
    }
  }
  return { typed, version, error: explain(result, LIMITS_NEEDED) };
}

function shown(requirements: Requirements) {
  return { typed: toForm(requirements), version: requirements.version };
}

/** Accepts "$1,000,000" as well as "1000000". */
function readDollars(text: string): number {
  const digits = text.replace(/[$,\s]/g, "");
  return /^\d+$/.test(digits) ? Number(digits) : NaN;
}

const LIMITS_NEEDED =
  "Enter each limit as a whole number of dollars, up to $1,000,000,000.";
