"use client";

import {
  type ChangeEvent,
  type ReactNode,
  startTransition,
  useActionState,
  useRef,
  useState,
} from "react";

import { FormError } from "@/components/form-error";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { FieldName, ReviewedField } from "@/lib/api/checks";
import type { ActionResult } from "@/lib/explain-problem";
import {
  FIELD_GROUPS,
  type FieldGroup,
  groupDigits,
  kindOf,
  quoteIfDifferent,
  readTyped,
} from "@/lib/fields";
import { ignoreEnter } from "@/lib/ignore-enter";
import { useHydrated } from "@/lib/use-hydrated";

import { confirm } from "../actions";
import { useHighlight } from "./evidence";

type Texts = Record<string, string>;
type Errors = Partial<Record<string, string>>;

/**
 * A person checks every field here before any rule runs. A field can only stay empty if they say
 * that it is not on the certificate: one by one, or together for the ones reported as missing.
 */
export function FieldsForm({
  checkId,
  fields,
  isBroken,
}: {
  checkId: string;
  fields: ReviewedField[];
  isBroken: boolean;
}) {
  // Before that, a browser would submit the form by itself and reload the page.
  const hydrated = useHydrated();
  const formRef = useRef<HTMLFormElement>(null);
  const byName = new Map(fields.map((field) => [field.name, field]));
  const [texts, setTexts] = useState<Texts>(() =>
    Object.fromEntries(
      fields.map(({ name, value }) => [name, editable(name, value)]),
    ),
  );
  // Names of fields, and titles of groups for their missing fields.
  const [absent, setAbsent] = useState<ReadonlySet<string>>(new Set());
  const [errors, setErrors] = useState<Errors>({});
  const [result, submit, pending] = useActionState(
    (_previous: ActionResult, confirmation: Parameters<typeof confirm>[1]) =>
      confirm(checkId, confirmation, isBroken),
    {},
  );

  function change(name: FieldName, text: string) {
    setTexts((current) => ({ ...current, [name]: text }));
    setErrors((current) => ({ ...current, [name]: undefined }));
  }

  function tick(key: string, isAbsent: boolean) {
    setAbsent((current) => {
      const next = new Set(current);
      if (isAbsent) next.add(key);
      else next.delete(key);
      return next;
    });
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  function send() {
    const found: Errors = {};
    const values: Record<string, string | null> = {};
    const notOnCertificate: FieldName[] = [];
    for (const group of FIELD_GROUPS) {
      for (const { name } of group.fields) {
        const text = texts[name] ?? "";
        if (text.trim()) {
          const typed = readTyped(name, text);
          if ("error" in typed) found[name] = typed.error;
          else values[name] = typed.value;
          continue;
        }
        const isMissing = byName.get(name)?.status === "missing";
        const key = isMissing ? group.title : name;
        if (absent.has(key)) {
          values[name] = null;
          notOnCertificate.push(name);
        } else {
          found[key] = isMissing
            ? "Look for these on the certificate. Fill them in, or tick this box."
            : "Enter a value, or tick the box.";
        }
      }
    }
    setErrors(found);
    if (Object.keys(found).length > 0) {
      // After React has marked them.
      requestAnimationFrame(() =>
        formRef.current
          ?.querySelector<HTMLElement>("[aria-invalid=true]")
          ?.focus(),
      );
      return;
    }
    startTransition(() =>
      submit({
        values: values as Parameters<typeof confirm>[1]["values"],
        not_on_certificate: notOnCertificate,
      }),
    );
  }

  const problems = Object.values(errors).filter(Boolean).length;
  return (
    <form
      ref={formRef}
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
      onKeyDown={ignoreEnter}
      aria-labelledby="fields"
      className="space-y-6"
    >
      <div className="space-y-1">
        <h2 id="fields" className="font-medium">
          Confirm what the certificate says
        </h2>
        <p className="text-sm text-muted-foreground">
          An AI read these values. Compare each one with the document and
          correct it if needed. The AI can miss things, so look for “Missing”
          fields yourself.
        </p>
      </div>
      {FIELD_GROUPS.map((group) => (
        <Group
          key={group.title}
          group={group}
          byName={byName}
          texts={texts}
          absent={absent}
          errors={errors}
          onChange={change}
          onTick={tick}
        />
      ))}
      <FormError>
        {problems > 0
          ? `${problems === 1 ? "1 thing needs" : `${problems} things need`} your attention above.`
          : pending
            ? null
            : result.error}
      </FormError>
      <Button type="submit" disabled={pending || !hydrated}>
        {pending ? "Confirming…" : "Confirm fields"}
      </Button>
    </form>
  );
}

function Group({
  group,
  byName,
  texts,
  absent,
  errors,
  onChange,
  onTick,
}: {
  group: FieldGroup;
  byName: Map<string, ReviewedField>;
  texts: Texts;
  absent: ReadonlySet<string>;
  errors: Errors;
  onChange: (name: FieldName, text: string) => void;
  onTick: (key: string, isAbsent: boolean) => void;
}) {
  const missing = group.fields.filter(
    ({ name }) =>
      byName.get(name)?.status === "missing" && !texts[name]?.trim(),
  );
  return (
    <fieldset className="space-y-4 rounded-lg border bg-card p-5">
      <legend className="float-left mb-4 w-full font-medium">
        {group.title}
      </legend>
      <div className="clear-both grid gap-x-5 gap-y-4 sm:grid-cols-2">
        {group.fields.map(({ name, label }) => {
          const field = byName.get(name);
          return field ? (
            <Field
              key={name}
              field={field}
              label={label}
              text={texts[name] ?? ""}
              isAbsent={absent.has(name)}
              error={errors[name]}
              onChange={onChange}
              onTick={onTick}
            />
          ) : null;
        })}
      </div>
      {missing.length > 0 && (
        <Tick
          id={`absent-${group.fields[0]?.name}-group`}
          checked={absent.has(group.title)}
          error={errors[group.title]}
          onChange={(isAbsent) => onTick(group.title, isAbsent)}
        >
          {missing.length === group.fields.length
            ? group.noneLabel
            : "The empty “Missing” fields are not on the certificate"}
        </Tick>
      )}
    </fieldset>
  );
}

function Field({
  field,
  label,
  text,
  isAbsent,
  error,
  onChange,
  onTick,
}: {
  field: ReviewedField;
  label: string;
  text: string;
  isAbsent: boolean;
  error: string | undefined;
  onChange: (name: FieldName, text: string) => void;
  onTick: (key: string, isAbsent: boolean) => void;
}) {
  const { show } = useHighlight();
  const { name, status, evidence } = field;
  const kind = kindOf(name);
  const quote = quoteIfDifferent(field);
  const isEmpty = !text.trim();
  // Fields reported as missing share one box for their group.
  const needsTick = isEmpty && status !== "missing";
  const props = {
    id: name,
    value: text,
    "aria-invalid": Boolean(error),
    "aria-describedby": `${name}-about`,
    onFocus: () => show([name]),
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      onChange(name, event.target.value),
  };
  return (
    <div className="space-y-2">
      <div className="flex min-h-5 flex-wrap items-center justify-between gap-2">
        <Label htmlFor={name}>{label}</Label>
        {status !== "found" && (
          <Badge variant={status === "unclear" ? "destructive" : "outline"}>
            {status === "unclear" ? "Unclear" : "Missing"}
          </Badge>
        )}
      </div>
      {kind === "answer" ? (
        <select
          {...props}
          className="h-9 w-full rounded-md border border-input bg-transparent px-3 text-base shadow-xs outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive md:text-sm"
        >
          <option value="">Not stated</option>
          <option value="yes">Yes</option>
          <option value="no">No</option>
        </select>
      ) : (
        <Input
          {...props}
          type={kind === "date" ? "date" : "text"}
          inputMode={kind === "dollars" ? "numeric" : undefined}
          autoComplete="off"
        />
      )}
      <div id={`${name}-about`} className="space-y-1 text-sm">
        {evidence && (
          <p className="break-words text-muted-foreground">
            Page {evidence.page}
            {quote && `: “${quote}”`}
          </p>
        )}
        {error && <p className="font-medium text-destructive">{error}</p>}
      </div>
      {needsTick && (
        <Tick
          id={`absent-${name}`}
          checked={isAbsent}
          onChange={(value) => onTick(name, value)}
        >
          Not on the certificate
          <span className="sr-only">: {label}</span>
        </Tick>
      )}
    </div>
  );
}

function Tick({
  id,
  checked,
  error,
  onChange,
  children,
}: {
  id: string;
  checked: boolean;
  error?: string | undefined;
  onChange: (checked: boolean) => void;
  children: ReactNode;
}) {
  return (
    <div className="space-y-1 text-sm">
      <label htmlFor={id} className="flex w-fit items-start gap-2">
        <input
          id={id}
          type="checkbox"
          checked={checked}
          aria-invalid={Boolean(error)}
          aria-describedby={error ? `${id}-error` : undefined}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-primary"
        />
        <span>{children}</span>
      </label>
      {error && (
        <p id={`${id}-error`} className="font-medium text-destructive">
          {error}
        </p>
      )}
    </div>
  );
}

function editable(name: FieldName, value: string | null): string {
  if (value === null) return "";
  return kindOf(name) === "dollars" ? groupDigits(value) : value;
}
