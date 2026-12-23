import { notFound } from "next/navigation";

import { LoadProblem } from "@/components/notice";
import type { ApiProblem } from "@/lib/api/client";

/** Says why a check could not be loaded. An address that is not an ID means the same as a wrong one. */
export function CheckProblem({ problem }: { problem: ApiProblem }) {
  if (
    problem.status === "refused" &&
    ["not_found", "invalid_request"].includes(problem.code)
  ) {
    notFound();
  }
  return <LoadProblem problem={problem} />;
}
