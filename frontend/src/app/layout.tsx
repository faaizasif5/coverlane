import type { Metadata } from "next";
import { Inter } from "next/font/google";
import type { ReactNode } from "react";

import { brand } from "@/lib/brand";

import "./globals.css";

const inter = Inter({ subsets: ["latin"], variable: "--font-inter" });

const title = `${brand.name} | Checks subcontractors’ insurance certificates`;
const description = `${brand.tagline} ${brand.name} reads each certificate, compares it with what you require, and drafts the follow-up email.`;

// The picture for shared links is opengraph-image.png, beside this file.
export const metadata: Metadata = {
  title,
  description,
  icons: { icon: brand.logo, apple: "/apple-icon.png" },
  openGraph: { title, description, siteName: brand.name, type: "website" },
  twitter: { card: "summary_large_image" },
};

export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en" className={inter.variable}>
      <body className="min-h-dvh font-sans antialiased">{children}</body>
    </html>
  );
}
