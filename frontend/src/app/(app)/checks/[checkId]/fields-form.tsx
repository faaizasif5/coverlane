"use client";

import {
  Check,
  ChevronDown,
  CircleMinus,
  CircleQuestionMark,
  Eye,
  type LucideIcon,
  PenLine,
  SearchX,
  Sparkles,
} from "lucide-react";
import {
  type ChangeEvent,
  type ComponentProps,
  type ReactNode,
  startTransition,
  useActionState,
  useRef,
  useState,
} from "react";
import { cn } from "cn";

import { FormError } from "@/components/form-error";
import { useKept } from "@/components/keep-typed";
import { SubmitButton } from "@/components/submit-button";
import { Badge } from "@/components/ui/badge";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Label } from "@/components/ui/label";
import type { FieldName, Review, ReviewedField } from "@/lib/api/checks";
import type { ActionResult } from "@/lib/explain-problem";
import {
  editable,
  FIELD_GROUPS,
  type FieldGroup,
  kindOf,
  mustCompare,
  progressOf,
  quoteIfDifferent,
  readAnswers,
  REMARKS,
  settle,
  sourceOf,
} from "@/lib/fields";
import { ignoreEnter } from "@/lib/ignore-enter";
import { useHydrated } from "@/lib/use-hydrated";

import { confirm } from "../actions";
import { ShowEvidenceButton, useHighlight } from "./evidence";
import { typedFields } from "./forget-sent";
import { RemarksQuestion } from "./remarks-question";
import { focusWork } from "./workspace";

type Texts = Record<string, string>;
type Errors = Partial<Record<string, string>>;

/** What the person has entered so far. */
interface Work {
  texts: Texts;
  absent: ReadonlySet<string>;
  compared: ReadonlySet<string>;
  /** Their answer about the remarks. */
  changeNothing: boolean | null;
}

/** A person checks every field here before any rule runs (ADR 9). */
export function FieldsForm({
  checkId,
  fields,
  remarks,
  isBroken,
}: {
  checkId: string;
  fields: ReviewedField[];
  remarks: Review["remarks"];
  isBroken: boolean;
}) {
  // Before that, a browser would submit the form by itself and reload the page.
  const hydrated = useHydrated();
  const formRef = useRef<HTMLFormElement>(null);
  const work = useKept<Work>(
    typedFields(checkId),
    () => ({
      texts: Object.fromEntries(
        fields.map(({ name, value }) => [name, editable(name, value)]),
      ),
      absent: new Set(),
      compared: new Set(),
      changeNothing: null,
    }),
    { isWork: true },
  );
  const { texts, absent, compared, changeNothing } = work.value;
  const [errors, setErrors] = useState<Errors>({});
  const [result, submit, pending] = useActionState(
    async (
      _previous: ActionResult,
      confirmation: Parameters<typeof confirm>[1],
    ) => {
      const outcome = await confirm(checkId, confirmation, isBroken);
      if (!outcome.error) focusWork();
      return outcome;
    },
    {},
  );
  const answer = remarks && { fields: remarks.fields, changeNothing };
  const settled = settle(fields, answer);
  const byName = new Map(settled.map((field) => [field.name, field]));
  const reading = readAnswers(fields, {
    texts,
    absent,
    compared,
    remarks: answer,
  });
  const lastOpened = useRef(-1);

  function change(name: FieldName, text: string) {
    work.change({ ...work.value, texts: { ...texts, [name]: text } });
    setErrors((current) => ({ ...current, [name]: undefined }));
  }

  function tick(key: string, isAbsent: boolean) {
    work.change({ ...work.value, absent: withTick(absent, key, isAbsent) });
    setErrors((current) => ({ ...current, [key]: undefined }));
  }

  function tickCompared(name: FieldName, isCompared: boolean) {
    work.change({
      ...work.value,
      compared: withTick(compared, name, isCompared),
    });
    setErrors((current) => ({ ...current, [name]: undefined }));
  }

  function answerRemarks(isNo: boolean) {
    work.change({ ...work.value, changeNothing: isNo });
    // What the other fields need can be different now.
    setErrors({});
  }

  function send() {
    const { values, notOnCertificate, errors: found } = reading;
    setErrors(found);
    if (Object.keys(found).length > 0) {
      // After React has marked them.
      requestAnimationFrame(() =>
        formRef.current
          ?.querySelector<HTMLElement>(
            ":is(input, select)[aria-invalid=true], [data-invalid]",
          )
          ?.focus(),
      );
      return;
    }
    startTransition(() =>
      submit({
        values: values as Parameters<typeof confirm>[1]["values"],
        not_on_certificate: notOnCertificate,
        compared: reading.compared,
        remarks_change_nothing: reading.remarksChangeNothing,
      }),
    );
  }

  /** Goes through them one after the other, then starts again. */
  function openNext() {
    const open = [
      ...(formRef.current?.querySelectorAll<HTMLElement>("[data-open]") ?? []),
    ];
    const all = [
      ...(formRef.current?.querySelectorAll<HTMLElement>("input, select") ??
        []),
    ];
    const next =
      open.find((control) => all.indexOf(control) > lastOpened.current) ??
      open[0];
    if (!next) return;
    lastOpened.current = all.indexOf(next);
    next.focus();
  }

  // Without those that were settled another way, such as by filling in every missing field.
  const problems = Object.keys(errors).filter(
    (key) => errors[key] && reading.errors[key],
  ).length;
  return (
    <form
      ref={formRef}
      onSubmit={(event) => {
        event.preventDefault();
        send();
      }}
      onKeyDown={ignoreEnter}
      aria-labelledby="fields"
      className="space-y-5"
    >
      <div className="space-y-1">
        <h2 id="fields" className="font-semibold">
          Confirm what the certificate says
        </h2>
        <p className="text-sm text-muted-foreground">
          An AI read these values. Compare each one with the document and
          correct it if needed. The AI can miss things, so look for “Missing”
          fields yourself.
          {settled.some(({ status }) => status === "unconfirmed") &&
            " The app is not sure about the values marked “Please check”."}
        </p>
      </div>
      {remarks && (
        <RemarksQuestion
          places={remarks.places}
          changeNothing={changeNothing}
          error={errors[REMARKS]}
          onAnswer={answerRemarks}
        />
      )}
      {FIELD_GROUPS.map((group) => (
        <Group
          key={group.title}
          group={group}
          byName={byName}
          texts={texts}
          absent={absent}
          compared={compared}
          errors={errors}
          open={reading.errors}
          onChange={change}
          onTick={tick}
          onCompare={tickCompared}
        />
      ))}
      <section
        aria-label="Progress"
        // Tells globals.css to keep the focused field above it.
        data-bottom-bar
        className="sticky bottom-0 z-10 -mx-4 space-y-3 border-t bg-card px-4 py-3 shadow-[0_-6px_16px_-10px_rgb(23_63_58/0.35)] sm:-mx-6 sm:px-6 lg:mx-0 lg:rounded-t-lg lg:border-x lg:px-5"
      >
        <FormError>
          {problems > 0
            ? `${problems === 1 ? "1 thing needs" : `${problems} things need`} your attention above.`
            : pending
              ? null
              : result.error}
        </FormError>
        <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2.5">
          <div className="min-w-0 text-sm">
            <p className="font-medium tabular-nums">{progressOf(reading)}</p>
            {reading.open === 0 && (
              <p className="text-muted-foreground">
                Compare them with the document before you confirm.
              </p>
            )}
          </div>
          <div className="flex flex-wrap gap-2">
            {reading.open > 0 && (
              <Button type="button" variant="outline" onClick={openNext}>
                Go to the next one
              </Button>
            )}
            <SubmitButton pending={pending} disabled={!hydrated}>
              {pending ? "Confirming…" : "Confirm fields"}
            </SubmitButton>
          </div>
        </div>
      </section>
    </form>
  );
}

function Group({
  group,
  byName,
  texts,
  absent,
  compared,
  errors,
  open,
  onChange,
  onTick,
  onCompare,
}: {
  group: FieldGroup;
  byName: Map<string, ReviewedField>;
  texts: Texts;
  absent: ReadonlySet<string>;
  compared: ReadonlySet<string>;
  errors: Errors;
  /** What still needs an answer, whether or not the person was told already. */
  open: Errors;
  onChange: (name: FieldName, text: string) => void;
  onTick: (key: string, isAbsent: boolean) => void;
  onCompare: (name: FieldName, isCompared: boolean) => void;
}) {
  const missing = group.fields.filter(
    ({ name }) =>
      byName.get(name)?.status === "missing" && !texts[name]?.trim(),
  );
  return (
    <fieldset className="rounded-lg border bg-card">
      <legend className="float-left w-full border-b px-5 py-3 text-sm font-semibold">
        {group.title}
      </legend>
      <div className="clear-both grid gap-5 p-5 sm:grid-cols-2 lg:grid-cols-1 xl:grid-cols-2">
        {group.fields.map(({ name, label }) => {
          const field = byName.get(name);
          const isMissing = field?.status === "missing";
          return field ? (
            <Field
              key={name}
              field={field}
              label={label}
              text={texts[name] ?? ""}
              isAbsent={absent.has(isMissing ? group.title : name)}
              isCompared={compared.has(name)}
              isOpen={Boolean(open[name])}
              error={errors[name]}
              onChange={onChange}
              onTick={onTick}
              onCompare={onCompare}
            />
          ) : null;
        })}
      </div>
      {missing.length > 0 && (
        <div className="rounded-b-lg border-t bg-muted/60 px-5 py-3">
          <Tick
            id={`absent-${group.fields[0]?.name}-group`}
            checked={absent.has(group.title)}
            isOpen={Boolean(open[group.title])}
            error={errors[group.title]}
            onChange={(isAbsent) => onTick(group.title, isAbsent)}
          >
            {missing.length === group.fields.length
              ? group.noneLabel
              : "The empty “Missing” fields are not on the certificate"}
          </Tick>
        </div>
      )}
    </fieldset>
  );
}

function Field({
  field,
  label,
  text,
  isAbsent,
  isCompared,
  isOpen,
  error,
  onChange,
  onTick,
  onCompare,
}: {
  field: ReviewedField;
  label: string;
  text: string;
  isAbsent: boolean;
  isCompared: boolean;
  isOpen: boolean;
  error: string | undefined;
  onChange: (name: FieldName, text: string) => void;
  onTick: (key: string, isAbsent: boolean) => void;
  onCompare: (name: FieldName, isCompared: boolean) => void;
}) {
  const { show } = useHighlight();
  const { name, status, evidence } = field;
  const kind = kindOf(name);
  const quote = quoteIfDifferent(field);
  const isEmpty = !text.trim();
  // Fields reported as missing share one box for their group.
  const needsTick = isEmpty && status !== "missing";
  // Its own box then has the error, and "Go to the next one" leads there.
  const isUnconfirmed = mustCompare(field, text);
  const ownError = isUnconfirmed ? undefined : error;
  const props = {
    id: name,
    value: text,
    "aria-invalid": Boolean(ownError),
    "aria-describedby": `${name}-state ${name}-about`,
    "data-open": (isOpen && !isUnconfirmed) || undefined,
    onFocus: () => show([name]),
    onChange: (event: ChangeEvent<HTMLInputElement | HTMLSelectElement>) =>
      onChange(name, event.target.value),
  };
  return (
    // The label's row is as high as the one beside it, so that both boxes start at the same height.
    <div className="row-span-2 grid min-w-0 grid-rows-subgrid gap-y-2">
      <div className="flex min-h-5 flex-wrap items-center justify-between gap-2 self-end">
        <Label htmlFor={name}>{label}</Label>
        <span id={`${name}-state`}>
          <StateBadge
            state={stateOf(field, text, isEmpty && isAbsent, isCompared)}
          />
        </span>
      </div>
      <div className="flex min-w-0 flex-col gap-2">
        {kind === "answer" ? (
          <div className="relative">
            <select
              {...props}
              className="h-9 w-full appearance-none rounded-md border border-input bg-card pr-9 pl-3 text-base outline-none focus-visible:border-ring focus-visible:ring-[3px] focus-visible:ring-ring/50 aria-invalid:border-destructive md:text-sm"
            >
              <option value="">Not stated</option>
              <option value="yes">Yes</option>
              <option value="no">No</option>
            </select>
            <ChevronDown
              aria-hidden
              className="pointer-events-none absolute top-2.5 right-3 size-4 text-muted-foreground"
            />
          </div>
        ) : (
          <Input
            {...props}
            type={kind === "date" ? "date" : "text"}
            inputMode={kind === "dollars" ? "numeric" : undefined}
            autoComplete="off"
          />
        )}
        <div
          id={`${name}-about`}
          className={cn(
            "space-y-1 text-sm empty:hidden",
            !quote && !ownError && "max-lg:hidden",
          )}
        >
          {evidence && (
            // A large screen marks the place as soon as the field has the focus.
            <p className="text-xs break-words text-muted-foreground max-lg:hidden">
              {sourceOf(field)}
            </p>
          )}
          {quote && (
            <p className="text-xs break-words text-muted-foreground lg:hidden">
              {sourceOf(field)}
            </p>
          )}
          {ownError && (
            <p className="font-medium text-destructive-text">{ownError}</p>
          )}
        </div>
        <div className="lg:hidden">
          <ShowEvidenceButton names={[name]} about={label} />
        </div>
        {isUnconfirmed && (
          <Tick
            id={`compared-${name}`}
            checked={isCompared}
            isOpen={isOpen}
            error={error}
            onFocus={() => show([name])}
            onChange={(value) => onCompare(name, value)}
          >
            I compared it with the certificate
            <span className="sr-only">: {label}</span>
          </Tick>
        )}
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
    </div>
  );
}

type State =
  | "read"
  | "unconfirmed"
  | "compared"
  | "unclear"
  | "missing"
  | "changed"
  | "absent";

const STATES: Record<
  State,
  {
    label: string;
    variant: ComponentProps<typeof Badge>["variant"];
    icon: LucideIcon;
  }
> = {
  // Not "found", because that could sound as if someone had checked it.
  read: { label: "Read by AI", variant: "outline", icon: Sparkles },
  unconfirmed: { label: "Please check", variant: "warning", icon: Eye },
  compared: { label: "Compared by you", variant: "accent", icon: Check },
  unclear: { label: "Unclear", variant: "warning", icon: CircleQuestionMark },
  missing: { label: "Missing", variant: "warning", icon: SearchX },
  changed: { label: "Changed by you", variant: "accent", icon: PenLine },
  absent: {
    label: "Not on certificate",
    variant: "secondary",
    icon: CircleMinus,
  },
};

function stateOf(
  field: ReviewedField,
  text: string,
  isAbsent: boolean,
  isCompared: boolean,
): State {
  const { name, value, status } = field;
  if (isAbsent) return "absent";
  if (mustCompare(field, text)) return isCompared ? "compared" : "unconfirmed";
  if (text !== editable(name, value)) return "changed";
  return status === "found" ? "read" : status;
}

function withTick(
  ticks: ReadonlySet<string>,
  key: string,
  isTicked: boolean,
): ReadonlySet<string> {
  const next = new Set(ticks);
  if (isTicked) next.add(key);
  else next.delete(key);
  return next;
}

function StateBadge({ state }: { state: State }) {
  const { label, variant, icon: Icon } = STATES[state];
  return (
    <Badge variant={variant}>
      <Icon aria-hidden />
      {label}
    </Badge>
  );
}

function Tick({
  id,
  checked,
  isOpen = false,
  error,
  onFocus,
  onChange,
  children,
}: {
  id: string;
  checked: boolean;
  isOpen?: boolean;
  error?: string | undefined;
  onFocus?: () => void;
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
          data-open={isOpen || undefined}
          onFocus={onFocus}
          onChange={(event) => onChange(event.target.checked)}
          className="mt-0.5 size-4 shrink-0 accent-primary"
        />
        <span>{children}</span>
      </label>
      {error && (
        <p id={`${id}-error`} className="font-medium text-destructive-text">
          {error}
        </p>
      )}
    </div>
  );
}
