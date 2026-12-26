import type { Metadata } from "next";

import { signOut } from "@/app/sign-in/actions";
import { SplitPage } from "@/components/split-page";
import { Button } from "@/components/ui/button";
import { brand } from "@/lib/brand";

import { WelcomeForm } from "./welcome-form";

export const metadata: Metadata = { title: `Welcome | ${brand.name}` };

export default function WelcomePage() {
  return (
    <SplitPage title="What is your company called?">
      <WelcomeForm />
      <form action={signOut}>
        <Button type="submit" variant="ghost" className="w-full">
          Sign out
        </Button>
      </form>
    </SplitPage>
  );
}
