"use client";

import * as React from "react";
import { AlertDialog as Primitive } from "radix-ui";

import { Button } from "@/components/ui/button";

const AlertDialog = Primitive.Root;
const AlertDialogTrigger = Primitive.Trigger;

/** Asks a question over the page. The focus starts on the answer that changes nothing. */
function AlertDialogContent({
  title,
  description,
  onCloseAutoFocus,
  children,
}: {
  title: string;
  description: string;
  /** Needed without a trigger. Otherwise the keyboard would lose its place. */
  onCloseAutoFocus?: (event: Event) => void;
  children: React.ReactNode;
}) {
  return (
    <Primitive.Portal>
      <Primitive.Overlay className="fixed inset-0 z-50 bg-foreground/40 transition-opacity duration-200 motion-reduce:transition-none starting:opacity-0" />
      <Primitive.Content
        onCloseAutoFocus={onCloseAutoFocus}
        className="fixed top-1/2 left-1/2 z-50 w-[calc(100%-2rem)] max-w-md -translate-1/2 rounded-lg border bg-card p-6 text-card-foreground shadow-lg outline-none"
      >
        <Primitive.Title className="text-lg font-semibold">
          {title}
        </Primitive.Title>
        <Primitive.Description className="mt-2 text-sm text-muted-foreground">
          {description}
        </Primitive.Description>
        <div className="mt-6 flex flex-wrap justify-end gap-3">{children}</div>
      </Primitive.Content>
    </Primitive.Portal>
  );
}

function AlertDialogCancel(props: React.ComponentProps<typeof Button>) {
  return (
    <Primitive.Cancel asChild>
      <Button variant="outline" {...props} />
    </Primitive.Cancel>
  );
}

function AlertDialogAction(props: React.ComponentProps<typeof Button>) {
  return (
    <Primitive.Action asChild>
      <Button {...props} />
    </Primitive.Action>
  );
}

export {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogTrigger,
};
