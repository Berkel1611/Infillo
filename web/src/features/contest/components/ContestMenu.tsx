"use client";

import { useState } from "react";

import { SECTION_IDS } from "../sections";

const ITEMS = [
  { label: "Nagrody", id: SECTION_IDS.prizes },
  { label: "Jak wziąć udział", id: SECTION_IDS.howToJoin },
  { label: "Zgłoszenia", id: SECTION_IDS.submissions },
  { label: "Formularz", id: SECTION_IDS.entryForm },
];

// Intentional WCAG violation (W-WCAG +0.5): a menu that opens on hover only. The button
// ignores click, Enter and Space, and the closed list is not rendered, so Tab never reaches
// it (2.1.1 Keyboard, 1.4.13 Content on Hover or Focus). Its position also jumps to the
// opposite corner on a narrow window (see .wcag-contest-menu in wcag-demo.css).
export function ContestMenu() {
  const [open, setOpen] = useState(false);

  return (
    <nav
      aria-label="Menu konkursu"
      className="wcag-contest-menu"
      onMouseEnter={() => setOpen(true)}
      onMouseLeave={() => setOpen(false)}
    >
      <button type="button" className="wcag-button rounded-full px-5 py-2">
        Menu konkursu
      </button>
      {open ? (
        <ul className="wcag-contest-menu-list mt-2 rounded-2xl border p-2">
          {ITEMS.map((item) => (
            <li key={item.id}>
              <a href={`#${item.id}`} className="block rounded-lg px-3 py-2">
                {item.label}
              </a>
            </li>
          ))}
        </ul>
      ) : null}
    </nav>
  );
}
