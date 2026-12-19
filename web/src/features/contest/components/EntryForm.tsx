"use client";

import { type SubmitEvent, useState } from "react";

import { TAB_DEMO_CLASS, TAB_ORDER } from "../tab-order";

const FIELD_CLASS = "wcag-field mt-1 block w-full rounded-lg border px-3 py-2";

type Invalid = { name: boolean; email: boolean };
const VALID: Invalid = { name: false, email: false };

export function EntryForm() {
  const [sent, setSent] = useState(false);
  const [invalid, setInvalid] = useState<Invalid>(VALID);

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
    setSent(!next.name && !next.email);
  }

  return (
    <section className="mt-10">
      <h2 className="wcag-heading-tiny">Dodaj zgłoszenie</h2>
      <form
        noValidate
        onSubmit={handleSubmit}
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
        <button
          type="submit"
          tabIndex={TAB_ORDER.submit}
          className={`wcag-button ${TAB_DEMO_CLASS} rounded-full px-5 py-2`}
        >
          Wyślij zgłoszenie
        </button>
        {sent ? (
          <p role="status" className="wcag-muted">
            Dziękujemy! Twoje zgłoszenie zostało przyjęte.
          </p>
        ) : null}
      </form>
    </section>
  );
}
