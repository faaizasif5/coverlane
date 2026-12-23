import { Button } from "@/components/ui/button";

import { signInWithGoogle } from "./actions";

/** Creates an account if the person has none. */
export function GoogleButton() {
  return (
    <form action={signInWithGoogle}>
      <Button type="submit" variant="outline" size="lg" className="w-full">
        Continue with Google
      </Button>
    </form>
  );
}
