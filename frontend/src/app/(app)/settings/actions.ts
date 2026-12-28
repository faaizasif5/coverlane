"use server";

import { refresh } from "next/cache";
import { redirect } from "next/navigation";

import { deleteOrganization, renameOrganization } from "@/lib/api/organization";
import {
  changeRequirements,
  getRequirements,
  type Requirements,
} from "@/lib/api/requirements";
import {
  type ActionResult,
  explain,
  isInvalid,
  NAME_NEEDED,
} from "@/lib/explain-problem";
import { endSession } from "@/lib/supabase/server";

import {
  type LimitName,
  LIMITS,
  readDollars,
  toForm,
  type TypedRequirements,
} from "./limits";

export interface CompanyState {
  name: string;
  /** What is wrong with the name. */
  nameError?: string;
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
    return isInvalid(result)
      ? { name, nameError: NAME_NEEDED }
      : { name, error: explain(result) };
  }
  // The header shows it too.
  refresh();
  return { name: result.data.name, isSaved: true };
}

export async function deleteEverything(): Promise<ActionResult> {
  const result = await deleteOrganization();
  if (result.status !== "ok") return { error: explain(result) };
  await endSession();
  redirect("/sign-in?reason=deleted");
}

export interface RequirementsState {
  // Shown again after a failed attempt, so nothing must be retyped.
  typed: TypedRequirements;
  version: number;
  /** The limits that could not be read. */
  wrong?: LimitName[];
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
  const wrong = LIMITS.flatMap(({ name }) =>
    Number.isNaN(limits[name]) ? [name] : [],
  );
  if (wrong.length > 0) return { typed, version, wrong };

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
  return { typed, version, error: explain(result) };
}

function shown(requirements: Requirements) {
  return { typed: toForm(requirements), version: requirements.version };
}
