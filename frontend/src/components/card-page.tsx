import type { ReactNode } from "react";

import { HEADING, PublicPage } from "@/components/public-page";

/** A page with one small card, for people who are not in the app yet. */
export function CardPage({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) {
  return (
    <PublicPage className="grid place-items-center px-5 py-12">
      <div className="w-full max-w-md space-y-6 rounded-lg border bg-card p-6 sm:p-8">
        <h1 className={`${HEADING} text-2xl`}>{title}</h1>
        {children}
      </div>
    </PublicPage>
  );
}
