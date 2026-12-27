"use server";

import { redirect } from "next/navigation";

import { createOrganization } from "@/lib/api/organization";
import { explain, isInvalid, NAME_NEEDED } from "@/lib/explain-problem";

export interface WelcomeState {
  // Shown again after a failed attempt.
  name: string;
  /** What is wrong with the name. */
  nameError?: string;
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
    return isInvalid(result)
      ? { name, nameError: NAME_NEEDED }
      : { name, error: explain(result) };
  }
  redirect("/dashboard");
}
