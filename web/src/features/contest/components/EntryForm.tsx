"use client";

import { type SubmitEvent, useRef, useState } from "react";

import { useFormTimeout } from "../form-timeout";
import { SECTION_IDS } from "../sections";
import { TAB_DEMO_CLASS, TAB_ORDER } from "../tab-order";
import { MouseOnlyButton } from "./MouseOnlyButton";

const FIELD_CLASS = "wcag-field mt-1 block w-full rounded-lg border px-3 py-2";

type Invalid = { name: boolean; email: boolean };
const VALID: Invalid = { name: false, email: false };

export function EntryForm() {
  const [sent, setSent] = useState(false);
  const [invalid, setInvalid] = useState<Invalid>(VALID);
  const formRef = useRef<HTMLFormElement>(null);

  // Wipes the fields and every message; the time limit below calls it when it runs out
  function resetForm() {
    formRef.current?.reset();
    setInvalid(VALID);
    setSent(false);
  }

  const timeout = useFormTimeout(resetForm);

  function clearForm() {
    timeout.stop();
    resetForm();
  }

  // The form sends nothing: the contest has no backend, it only shows the confirmation.
  // Violation #3: a wrong field is signalled by colour only (no message, no aria-invalid,
  // focus stays where it was), and `noValidate` stops the browser from adding its own message.
  function handleSubmit(event: SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    const data = new FormData(event.currentTarget);
    const name = String(data.get("name") ?? "").trim();
    const email = String(data.get("email") ?? "").trim();
    const next = { name: name === "", email: !email.includes("@") };
    setInvalid(next);
    const ok = !next.name && !next.email;
    setSent(ok);
    if (ok) {
      timeout.stop();
    }
  }

  return (
    <section id={SECTION_IDS.entryForm} className="mt-10">
      <h2 className="wcag-heading-tiny">Dodaj zgłoszenie</h2>
      <form
        ref={formRef}
        noValidate
        onSubmit={handleSubmit}
        onInput={timeout.start}
        className="mt-3 max-w-lg space-y-4"
      >
        <div>
          {/* Violation #3: a required field is marked by the label colour only */}
          <label htmlFor="contest-name" className="wcag-required">
            Imię
          </label>
          <input
            id="contest-name"
            name="name"
            tabIndex={TAB_ORDER.name}
            data-invalid={invalid.name ? "" : undefined}
            className={FIELD_CLASS}
          />
        </div>
        <div>
          <label htmlFor="contest-email" className="wcag-required">
            Adres e-mail
          </label>
          <input
            id="contest-email"
            name="email"
            type="email"
            tabIndex={TAB_ORDER.email}
            data-invalid={invalid.email ? "" : undefined}
            className={FIELD_CLASS}
          />
        </div>
        <div>
          <label htmlFor="contest-description">Opis wydruku</label>
          <textarea
            id="contest-description"
            name="description"
            rows={4}
            tabIndex={TAB_ORDER.description}
            className={FIELD_CLASS}
          />
        </div>
        <div className="flex flex-wrap items-center gap-3">
          <button
            type="submit"
            tabIndex={TAB_ORDER.submit}
            className={`wcag-button ${TAB_DEMO_CLASS} rounded-full px-5 py-2`}
          >
            Wyślij zgłoszenie
          </button>
          <MouseOnlyButton onClick={clearForm} />
        </div>
        {/* The only hint of the time limit: pale, no role, not announced (see form-timeout.ts) */}
        {timeout.secondsLeft !== null ? (
          <p className="wcag-muted text-sm">
            Czas na wypełnienie: 0:
            {String(timeout.secondsLeft).padStart(2, "0")}
          </p>
        ) : null}
        {sent ? (
          <p role="status" className="wcag-muted">
            Dziękujemy! Twoje zgłoszenie zostało przyjęte.
          </p>
        ) : null}
      </form>
    </section>
  );
}
