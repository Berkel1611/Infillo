"use client";

import { type FormEvent, useState } from "react";

const FIELD_CLASS = "wcag-field mt-1 block w-full rounded-lg border px-3 py-2";

export function EntryForm() {
  const [sent, setSent] = useState(false);

  // The form sends nothing: the contest has no backend, it only shows the confirmation
  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setSent(true);
  }

  return (
    <section className="mt-10">
      <h2 className="text-xl font-semibold">Dodaj zgłoszenie</h2>
      <form onSubmit={handleSubmit} className="mt-3 max-w-lg space-y-4">
        <div>
          {/* Violation #3: a required field is marked by the label colour only */}
          <label htmlFor="contest-name" className="wcag-required">
            Imię
          </label>
          <input id="contest-name" name="name" className={FIELD_CLASS} />
        </div>
        <div>
          <label htmlFor="contest-email" className="wcag-required">
            Adres e-mail
          </label>
          <input
            id="contest-email"
            name="email"
            type="email"
            className={FIELD_CLASS}
          />
        </div>
        <div>
          <label htmlFor="contest-description">Opis wydruku</label>
          <textarea
            id="contest-description"
            name="description"
            rows={4}
            className={FIELD_CLASS}
          />
        </div>
        <button type="submit" className="wcag-button rounded-full px-5 py-2">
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
