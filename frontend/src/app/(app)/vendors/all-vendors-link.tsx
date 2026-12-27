"use client";

import Link from "next/link";
import type { ComponentProps } from "react";

import { useKeptValues } from "@/components/keep-typed";

/** Where the search of the vendor list is kept. */
export const SEARCH = "vendors/search";

/** Leads to all the vendors that it promises, without an earlier search. */
export function AllVendorsLink(props: ComponentProps<typeof Link>) {
  const kept = useKeptValues();
  return <Link {...props} onClick={() => kept.delete(SEARCH)} />;
}
