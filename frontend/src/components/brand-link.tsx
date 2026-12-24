import Image from "next/image";
import Link from "next/link";
import { cn } from "cn";

import { brand } from "@/lib/brand";

export function BrandLink({
  href,
  isOnDark = false,
  onClick,
}: {
  href: "/" | "/dashboard";
  isOnDark?: boolean;
  onClick?: (() => void) | undefined;
}) {
  return (
    <Link
      href={href}
      onClick={onClick}
      className={cn(
        "flex items-center gap-2.5 rounded-md outline-none focus-visible:ring-2",
        isOnDark ? "focus-visible:ring-white" : "focus-visible:ring-ring",
      )}
    >
      <Image
        src={brand.logo}
        alt=""
        width={28}
        height={28}
        priority
        className={cn("shrink-0", isOnDark && "size-8 rounded-md bg-white p-1")}
      />
      <span className="text-lg font-semibold tracking-tight rail:sr-only">
        {brand.name}
      </span>
    </Link>
  );
}
