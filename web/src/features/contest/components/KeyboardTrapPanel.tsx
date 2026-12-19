"use client";

import type { KeyboardEvent } from "react";

import { TAB_DEMO_CLASS } from "../tab-order";

const BUTTON_CLASS = `wcag-button ${TAB_DEMO_CLASS} rounded-full px-5 py-2`;

// Intentional WCAG violation (W-WCAG +0.5): a keyboard trap (2.1.2 No Keyboard Trap).
// Tab and Shift+Tab are caught here and move the focus around the panel's own controls,
// so the focus can never leave with the keyboard (Esc does nothing either). A mouse click
// outside the panel, or a page reload, is the only way out.
function trapFocus(event: KeyboardEvent<HTMLDivElement>) {
  if (event.key !== "Tab") {
    return;
  }
  const controls = Array.from(
    event.currentTarget.querySelectorAll<HTMLElement>("input, button"),
  );
  event.preventDefault();
  const current = controls.indexOf(document.activeElement as HTMLElement);
  const step = event.shiftKey ? -1 : 1;
  const next = (current + step + controls.length) % controls.length;
  controls[next].focus();
}

// The controls do nothing: the violation is where the focus can go (see trapFocus)
export function KeyboardTrapPanel() {
  return (
    <section className="mt-10">
      <h2 className="wcag-heading-tiny">Ustawienia zgłoszenia</h2>
      <div
        onKeyDown={trapFocus}
        className="mt-3 max-w-lg space-y-4 rounded-2xl border p-4"
      >
        <div>
          <label htmlFor="contest-settings-title">Tytuł zgłoszenia</label>
          <input
            id="contest-settings-title"
            className="wcag-field mt-1 block w-full rounded-lg border px-3 py-2"
          />
        </div>
        <label className="flex items-center gap-2">
          <input type="checkbox" className={TAB_DEMO_CLASS} />
          Powiadom mnie o decyzji
        </label>
        <div className="flex flex-wrap gap-3">
          <button type="button" className={BUTTON_CLASS}>
            Zatwierdź
          </button>
          <button type="button" className={BUTTON_CLASS}>
            Wróć
          </button>
        </div>
      </div>
    </section>
  );
}
