"use server";

import { redirect } from "next/navigation";

import { createOrganization } from "@/lib/api/organization";
import { explain, NAME_NEEDED } from "@/lib/explain-problem";

export interface WelcomeState {
  // Shown again after a failed attempt.
  name: string;
  error?: string;
}

export async function nameCompany(
  _previous: WelcomeState,
  form: FormData,
): Promise<WelcomeState> {
  const name = String(form.get("name") ?? "");
  const result = await createOrganization(name);
  // An earlier attempt may have worked although its answer never arrived.
  const alreadyDone =
    result.status === "refused" && result.code === "already_has_organization";
  if (result.status !== "ok" && !alreadyDone) {
    return { name, error: explain(result, NAME_NEEDED) };
  }
  redirect("/dashboard");
}
