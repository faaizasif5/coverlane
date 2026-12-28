"use client";

import { useState } from "react";

import { DeleteForever } from "@/components/delete-forever";
import { TextField } from "@/components/text-field";
import { useWrongField } from "@/lib/use-wrong-field";

import { deleteEverything } from "./actions";

export function DeleteAccount({ name }: { name: string }) {
  const [isAsking, setIsAsking] = useState(false);
  const [typed, setTyped] = useState("");
  // A new object for each attempt, so that the field gets the focus again.
  const [wrong, setWrong] = useState<{ error?: string }>({});
  const field = useWrongField<HTMLDivElement>(wrong);

  return (
    <DeleteForever
      id="delete-account"
      title="Delete account and data"
      description="Deletes your vendors, checks, certificates, emails and settings, and your account."
      label="Delete everything"
      question={{
        title: "Delete everything?",
        text: `This deletes all that ${name} has here, and your account. It cannot be undone.`,
      }}
      isAsking={isAsking}
      onAsk={(isOpen) => {
        const matches = typed.trim() === name.trim();
        if (isOpen) {
          setWrong(matches ? {} : { error: `Type “${name}” exactly.` });
        }
        setIsAsking(isOpen && matches);
      }}
      remove={deleteEverything}
    >
      <div ref={field}>
        <TextField
          name="confirm_name"
          label={`Type your company name, ${name}, to confirm`}
          error={wrong.error}
          value={typed}
          onChange={(event) => setTyped(event.target.value)}
          autoComplete="off"
        />
      </div>
    </DeleteForever>
  );
}
