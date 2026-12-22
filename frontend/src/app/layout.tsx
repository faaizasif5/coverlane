import type { Metadata } from "next";
import type { ReactNode } from "react";

import { brand } from "@/lib/brand";

import "./globals.css";

export const metadata: Metadata = {
  title: brand.name,
  description: brand.tagline,
  icons: { icon: brand.logo },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body className="min-h-dvh font-sans antialiased">{children}</body>
    </html>
  );
}
