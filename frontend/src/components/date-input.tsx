"use client";

import { CalendarDays } from "lucide-react";
import { type ComponentProps, useId, useRef } from "react";

import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { readUsDate, writeUsDate } from "@/lib/dates";

/**
 * A date as text, always MM/DD/YYYY. A browser's own date field follows the language of the
 * browser, so July 4 could look like April 7 beside a certificate.
 */
export function DateInput({
  value,
  onValue,
  ref,
  ...props
}: Omit<ComponentProps<typeof Input>, "value" | "onChange" | "type"> & {
  value: string;
  onValue: (text: string) => void;
}) {
  const ownId = useId();
  const id = props.id ?? ownId;
  const calendarRef = useRef<HTMLInputElement>(null);

  function openCalendar() {
    try {
      calendarRef.current?.showPicker();
    } catch {
      // An old browser, or one that forbids it. The date can still be typed.
      document.getElementById(id)?.focus();
    }
  }

  return (
    <div className="relative">
      <Input
        {...props}
        ref={ref}
        id={id}
        type="text"
        value={value}
        onChange={(event) => onValue(event.target.value)}
        placeholder="MM/DD/YYYY"
        autoComplete="off"
        className="pr-10 tabular-nums"
      />
      {/* Only opens the browser's calendar, which is placed next to it. */}
      <input
        ref={calendarRef}
        type="date"
        aria-hidden
        tabIndex={-1}
        value={readUsDate(value) ?? ""}
        onChange={(event) => {
          if (event.target.value) onValue(writeUsDate(event.target.value));
        }}
        className="pointer-events-none absolute right-0 bottom-0 h-9 w-10 opacity-0"
      />
      <Button
        type="button"
        variant="ghost"
        size="icon-sm"
        title="Choose from a calendar"
        onClick={openCalendar}
        className="absolute top-0.5 right-0.5 text-muted-foreground"
      >
        <CalendarDays aria-hidden />
        <span className="sr-only">Choose from a calendar</span>
      </Button>
    </div>
  );
}
