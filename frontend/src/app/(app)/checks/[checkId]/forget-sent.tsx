"use client";

import { useEffect } from "react";

import { useKeptValues } from "@/components/keep-typed";
import type { Review } from "@/lib/api/checks";

/** Where the forms of a check keep what was typed. */
export const typedFields = (checkId: string) => `fields/${checkId}`;
/** For an email that is no step of the check, so nothing says when it is over. */
export const typedDraft = (checkId: string) => `draft/${checkId}`;
export const typedEmails = (checkId: string) => `email/${checkId}/`;

/** Forgets all that was typed for a check. */
export function forgetTyped(
  kept: ReturnType<typeof useKeptValues>,
  checkId: string,
) {
  kept.delete(typedFields(checkId));
  kept.delete(typedDraft(checkId));
  forgetEmails(kept, checkId);
}

function forgetEmails(kept: ReturnType<typeof useKeptValues>, checkId: string) {
  for (const key of [...kept.keys()]) {
    if (key.startsWith(typedEmails(checkId))) kept.delete(key);
  }
}

/**
 * Forgets what was typed for a step that is over. The forms cannot do this themselves, because the
 * answer can get lost although the step is done, and somebody else can have done it.
 */
export function ForgetSent({
  checkId,
  status,
}: {
  checkId: string;
  status: Review["status"];
}) {
  const kept = useKeptValues();

  useEffect(() => {
    if (status !== "awaiting_confirmation") kept.delete(typedFields(checkId));
    if (status !== "awaiting_approval") forgetEmails(kept, checkId);
  }, [kept, checkId, status]);

  return null;
}
