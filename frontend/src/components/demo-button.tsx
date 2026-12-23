"use client";

import { useActionState, useRef } from "react";

import { FormError } from "@/components/form-error";
import { Button } from "@/components/ui/button";
import { passBotCheck } from "@/lib/bot-check";
import { type ActionResult, BOT_CHECK_FAILED } from "@/lib/explain-problem";
import { useApiStatus, wakeApi } from "@/lib/wake-api";

/** Opens the demo after the API has woken up and, with a site key, after the bot check. */
export function DemoButton({
  open,
  siteKey,
  children,
}: {
  open: (botCheckToken: string | null) => Promise<ActionResult>;
  siteKey: string | null;
  children: string;
}) {
  const botCheck = useRef<HTMLDivElement>(null);
  const status = useApiStatus();
  const [result, action, pending] = useActionState<ActionResult>(async () => {
    if (!(await wakeApi())) {
      return { error: "The demo is not available right now." };
    }
    if (!siteKey) return open(null);
    if (!botCheck.current) return { error: BOT_CHECK_FAILED };
    const token = await passBotCheck(siteKey, botCheck.current);
    return token === null ? { error: BOT_CHECK_FAILED } : open(token);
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
