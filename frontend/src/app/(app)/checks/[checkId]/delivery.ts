import type { Review } from "@/lib/api/checks";
import type { Organization } from "@/lib/api/organization";

/**
 * What happens to an approved email (ADR 35). A guest's goes to the test inbox. People with an
 * account send theirs themselves, except one about a sample, because the vendor can be real.
 */
export type Delivery = "test_inbox" | "by_person" | "sample";

export function deliveryOf(
  { demo_ends_at }: Organization,
  { sample }: Pick<Review, "sample">,
): Delivery {
  if (demo_ends_at) return "test_inbox";
  return sample ? "sample" : "by_person";
}
