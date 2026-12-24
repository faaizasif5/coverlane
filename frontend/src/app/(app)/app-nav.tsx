"use client";

import { LayoutDashboard, Menu, Settings, Users } from "lucide-react";
import Link from "next/link";
import { usePathname } from "next/navigation";
import { type ReactNode, useState } from "react";
import { cn } from "cn";

import { BrandLink } from "@/components/brand-link";
import { Button } from "@/components/ui/button";
import { Sheet, SheetContent, SheetTrigger } from "@/components/ui/sheet";

const ITEMS = [
  { href: "/dashboard", label: "Overview", icon: LayoutDashboard, also: [] },
  // A check belongs to a vendor.
  { href: "/vendors", label: "Vendors", icon: Users, also: ["/checks"] },
  { href: "/settings", label: "Settings", icon: Settings, also: [] },
];

/** The menu next to the page. On a tablet, only its icons are visible. */
export function Sidebar({ account }: { account: ReactNode }) {
  return (
    // It names what the "rail" styles in globals.css apply to.
    <div data-sidebar className="shrink-0 max-md:hidden">
      <div className="sticky top-0 h-dvh w-60 bg-sidebar rail:w-16">
        <MenuContent account={account} />
      </div>
    </div>
  );
}

/** The same menu on a phone, behind a button. */
export function PhoneMenu({ account }: { account: ReactNode }) {
  const [isOpen, setIsOpen] = useState(false);
  return (
    <div className="flex h-14 items-center gap-2 border-b border-sidebar-border bg-sidebar px-2 text-sidebar-foreground md:hidden">
      <Sheet open={isOpen} onOpenChange={setIsOpen}>
        <SheetTrigger asChild>
          <Button
            variant="ghost"
            size="icon-lg"
            className="hover:bg-sidebar-accent hover:text-sidebar-foreground focus-visible:ring-white"
          >
            <Menu aria-hidden className="size-5" />
            <span className="sr-only">Open menu</span>
          </Button>
        </SheetTrigger>
        <SheetContent
          title="Menu"
          className="bg-sidebar text-sidebar-foreground"
        >
          <MenuContent account={account} onLeave={() => setIsOpen(false)} />
        </SheetContent>
      </Sheet>
      <BrandLink href="/dashboard" isOnDark />
    </div>
  );
}

function MenuContent({
  account,
  onLeave,
}: {
  account: ReactNode;
  onLeave?: (() => void) | undefined;
}) {
  const path = usePathname();
  return (
    <div className="flex h-full flex-col text-sidebar-foreground">
      <div className="flex h-14 shrink-0 items-center px-4">
        <BrandLink href="/dashboard" isOnDark onClick={onLeave} />
      </div>
      <nav aria-label="Main" className="flex-1 px-3 py-3">
        <ul className="space-y-1">
          {ITEMS.map(({ href, label, icon: Icon, also }) => {
            const isActive = [href, ...also].some(
              (start) => path === start || path.startsWith(`${start}/`),
            );
            return (
              <li key={href}>
                <Link
                  href={href}
                  onClick={onLeave}
                  aria-current={
                    path === href ? "page" : isActive ? "true" : undefined
                  }
                  title={label}
                  className={cn(
                    "flex h-9 items-center gap-3 rounded-md px-3 text-sm font-medium transition-colors outline-none focus-visible:ring-2 focus-visible:ring-white",
                    isActive
                      ? "bg-sidebar-accent text-sidebar-foreground"
                      : "text-sidebar-muted hover:bg-sidebar-accent/60 hover:text-sidebar-foreground",
                  )}
                >
                  <Icon aria-hidden className="size-4 shrink-0" />
                  <span className="rail:sr-only">{label}</span>
                </Link>
              </li>
            );
          })}
        </ul>
      </nav>
      <div className="border-t border-sidebar-border p-3">{account}</div>
    </div>
  );
}
