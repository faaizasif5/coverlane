import { Plus, Users } from "lucide-react";
import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { LoadProblem } from "@/components/load-problem";
import { LoadingList, Notice } from "@/components/notice";
import { Page } from "@/components/page";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { Button } from "@/components/ui/button";
import { isChecking, listVendors } from "@/lib/api/vendors";
import { brand } from "@/lib/brand";

import { VendorTable } from "./vendor-table";

export const metadata: Metadata = { title: `Vendors | ${brand.name}` };

export default function VendorsPage() {
  return (
    <Page
      title="Vendors"
      description="Every subcontractor whose insurance you check."
      actions={
        <Button asChild>
          <Link href="/vendors/new">
            <Plus aria-hidden />
            Add vendor
          </Link>
        </Button>
      }
    >
      <Suspense fallback={<LoadingList />}>
        <Vendors />
      </Suspense>
    </Page>
  );
}

async function Vendors() {
  const result = await listVendors();
  if (result.status !== "ok") return <LoadProblem />;

  const { vendors } = result.data;
  if (vendors.length === 0) {
    return (
      <Notice title="No vendors yet" icon={<Users />}>
        Add a subcontractor, then upload their insurance certificate.
      </Notice>
    );
  }
  return (
    <>
      {vendors.some(isChecking) && <RefreshWhileChecking />}
      <VendorTable vendors={vendors} />
    </>
  );
}
