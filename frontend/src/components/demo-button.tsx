"use client";

import { useActionState, useRef } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { passBotCheck } from "@/lib/bot-check";
import { type ActionResult, BOT_CHECK_FAILED } from "@/lib/explain-problem";
import type { DemoResult } from "@/lib/demo";
import { useApiStatus, wakeApi } from "@/lib/wake-api";

/** Opens the demo after the API has woken up and, if our server asks for it, after the bot check. */
export function DemoButton({
  open,
  children,
}: {
  open: (botCheckToken: string | null) => Promise<DemoResult>;
  children: string;
}) {
  const botCheck = useRef<HTMLDivElement>(null);
  const status = useApiStatus();
  const [result, action, pending] = useActionState<ActionResult>(async () => {
    if (!(await wakeApi())) {
      return { error: "The demo is not available right now." };
    }
    const { siteKey, error } = await open(null);
    if (!siteKey) return { error };
    const token =
      botCheck.current && (await passBotCheck(siteKey, botCheck.current));
    const checked: DemoResult = token ? await open(token) : { siteKey };
    return { error: checked.siteKey ? BOT_CHECK_FAILED : checked.error };
  }, {});

  return (
    <form action={action} className="space-y-3">
      <Button type="submit" size="lg" disabled={pending}>
        {pending
          ? status === "waking"
            ? "Waking up…"
            : "Opening the demo…"
          : children}
      </Button>
      <div ref={botCheck} className="empty:hidden" />
      <FormError>{pending ? null : result.error}</FormError>
    </form>
  );
}
