"use client";

import { type ComponentProps, useActionState, useRef, useState } from "react";

import { FormError } from "@/components/form-error";
import { SubmitButton } from "@/components/submit-button";
import { passBotCheck } from "@/lib/bot-check";
import { type ActionResult, BOT_CHECK_FAILED } from "@/lib/explain-problem";
import type { DemoResult } from "@/lib/demo";
import { useApiStatus, wakeApi } from "@/lib/wake-api";

const SLOW_CHECK_MS = 3_000;

/** Opens the demo after the API has woken up and, if our server asks for it, after the bot check. */
export function DemoButton({
  open,
  variant,
  size = "xl",
  children,
}: {
  open: (botCheckToken: string | null) => Promise<DemoResult>;
  children: string;
} & Pick<ComponentProps<typeof SubmitButton>, "variant" | "size">) {
  const botCheck = useRef<HTMLDivElement>(null);
  const [isCheckSlow, setIsCheckSlow] = useState(false);
  const status = useApiStatus();
  const [result, action, pending] = useActionState<ActionResult>(async () => {
    if (!(await wakeApi())) {
      return { error: "The demo is not available right now." };
    }
    const { siteKey, error } = await open(null);
    if (!siteKey) return { error };
    const timer = setTimeout(() => setIsCheckSlow(true), SLOW_CHECK_MS);
    const token =
      botCheck.current && (await passBotCheck(siteKey, botCheck.current));
    clearTimeout(timer);
    setIsCheckSlow(false);
    const checked: DemoResult = token ? await open(token) : { siteKey };
    return { error: checked.siteKey ? BOT_CHECK_FAILED : checked.error };
  }, {});

  return (
    <form action={action} className="space-y-3">
      <SubmitButton
        variant={variant}
        size={size}
        className="max-sm:w-full"
        pending={pending}
      >
        {pending
          ? status === "waking"
            ? "Waking up…"
            : "Opening the demo…"
          : children}
      </SubmitButton>
      <p role="status" className="text-sm text-muted-foreground empty:hidden">
        {isCheckSlow &&
          "Checking that you are not a bot. This can take a minute. If a box appears here, please tick it."}
      </p>
      <div ref={botCheck} className="empty:hidden" />
      <FormError>{pending ? null : result.error}</FormError>
    </form>
  );
}
