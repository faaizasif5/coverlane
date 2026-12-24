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
        width={32}
        height={32}
        priority
        className="shrink-0"
      />
      {/* The wordmark of the logo, as text so that it uses our font. */}
      <span className="text-xl font-[650] tracking-[-0.04em] lowercase rail:sr-only">
        {brand.name}
      </span>
    </Link>
  );
}
