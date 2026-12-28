"use client";

import { Copy, Mail } from "lucide-react";
import { useState } from "react";

import { Button } from "@/components/ui/button";
import { useHydrated } from "@/lib/use-hydrated";

import type { EmailText } from "./email-fields";

// Windows and some email apps cut off a longer one without a word.
const LONGEST_LINK = 2000;

/** Hands an email over to the person's own email app. */
export function SendYourself({
  email,
  onUsed,
}: {
  email: EmailText;
  /** Once it was copied or opened. */
  onUsed?: () => void;
}) {
  const [said, setSaid] = useState("");
  const hydrated = useHydrated();
  const link = mailLink(email);
  const canOpen = link.length <= LONGEST_LINK;

  async function copy() {
    try {
      await navigator.clipboard.writeText(email.body);
      setSaid("Copied.");
      onUsed?.();
    } catch {
      setSaid("Copying did not work. Please select the text above.");
    }
  }

  return (
    <div className="flex flex-wrap items-center gap-3 rounded-b-lg border-t bg-muted/60 px-5 py-3">
      {canOpen && (
        <Button asChild>
          <a href={link} onClick={onUsed}>
            <Mail aria-hidden />
            Open in email app
          </a>
        </Button>
      )}
      <Button
        type="button"
        variant={canOpen ? "outline" : "default"}
        disabled={!hydrated}
        onClick={copy}
      >
        <Copy aria-hidden />
        Copy text
      </Button>
      <p role="status" className="text-sm text-muted-foreground">
        {said}
      </p>
    </div>
  );
}

function mailLink({ recipient, subject, body }: EmailText): string {
  const to = encodeURIComponent(recipient).replace("%40", "@");
  const text = encodeURIComponent(body.replace(/\r?\n/g, "\r\n"));
  return `mailto:${to}?subject=${encodeURIComponent(subject)}&body=${text}`;
}
