import type { Metadata } from "next";
import Link from "next/link";

import { SplitPage } from "@/components/split-page";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";

export const metadata: Metadata = { title: `Not found | ${brand.name}` };

/**
 * For an address that leads nowhere. Only people in the app get here, with an account or in the
 * demo, because `proxy.ts` sends everybody else to sign in. What was deleted has its own page.
 */
export default function NotFound() {
  return (
    <SplitPage
      title="This page does not exist"
      description="The address may have a typing mistake."
    >
      <Button asChild size="xl">
        <Link href="/dashboard">Open the app</Link>
      </Button>
    </SplitPage>
  );
}
