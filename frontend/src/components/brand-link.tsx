import Image from "next/image";
import Link from "next/link";

import { brand } from "@/lib/brand";

export function BrandLink({ href }: { href: "/" | "/dashboard" }) {
  return (
    <Link
      href={href}
      className="flex items-center gap-2.5 rounded-md outline-none focus-visible:ring-[3px] focus-visible:ring-ring/50"
    >
      <Image src={brand.logo} alt="" width={28} height={28} priority />
      <span className="text-lg font-semibold tracking-tight">{brand.name}</span>
    </Link>
  );
}
