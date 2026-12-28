"use client";

import { useRouter } from "next/navigation";
import { useState } from "react";

import { useKeptValues } from "@/components/keep-typed";
import { DeleteForever } from "@/components/delete-forever";

import { forgetTyped } from "../../../checks/[checkId]/forget-sent";
import { removeVendor } from "../../actions";

export function DeleteVendor({
  vendorId,
  name,
  checkIds,
}: {
  vendorId: string;
  name: string;
  checkIds: string[];
}) {
  const router = useRouter();
  const kept = useKeptValues();
  const [isAsking, setIsAsking] = useState(false);

  return (
    <DeleteForever
      id="delete-vendor"
      title="Delete vendor"
      description="Use this if you no longer work with this company."
      label="Delete vendor"
      question={{
        title: "Delete this vendor?",
        text: `This deletes ${name} with all its checks, certificates and emails. It cannot be undone.`,
      }}
      isAsking={isAsking}
      onAsk={setIsAsking}
      remove={async () => {
        const result = await removeVendor(vendorId);
        if (result.error) return result;
        // Otherwise the browser would still ask about work on a check that is gone.
        checkIds.forEach((id) => forgetTyped(kept, id));
        router.replace("/vendors");
        return {};
      }}
    >
      <p className="text-sm text-muted-foreground">
        This deletes the vendor with all its checks, certificates and emails.
      </p>
    </DeleteForever>
  );
}
