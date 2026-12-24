import Link from "next/link";

import { Page } from "@/components/page";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <Page
      title="This page does not exist"
      description="It may have been deleted, or the address is wrong."
    >
      <Button variant="outline" asChild>
        <Link href="/vendors">See all vendors</Link>
      </Button>
    </Page>
  );
}
