import Link from "next/link";

import { Notice } from "@/components/notice";

export default function NotFound() {
  return (
    <Notice title="This page does not exist">
      <Link
        href="/dashboard"
        className="text-primary underline underline-offset-4"
      >
        See all vendors
      </Link>
    </Notice>
  );
}
