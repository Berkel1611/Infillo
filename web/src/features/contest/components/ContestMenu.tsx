"use client";

import { type CSSProperties, useState } from "react";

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
// opposite corner on a narrow window (see .wcag-contest-menu in wcag-demo.css). Under the
// pointer an item swaps its label for the next one's and moves aside by a random amount, while its link stays
// the same (3.2.4 Consistent Identification).
type Hover = { id: string; dx: number; dy: number };

// A new random shift on every hover: 16-48 px sideways (either way), up to 10 px up or down.
// It is drawn in the event handler, not while rendering, so the markup stays deterministic.
function randomHover(id: string): Hover {
  const side = Math.random() < 0.5 ? -1 : 1;
  return {
    id,
    dx: side * (16 + Math.round(Math.random() * 32)),
    dy: Math.round(Math.random() * 20) - 10,
  };
}

export function ContestMenu() {
  const [open, setOpen] = useState(false);
  const [hovered, setHovered] = useState<Hover | null>(null);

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
          {ITEMS.map((item, index) => {
            const isHovered = hovered?.id === item.id;
            return (
              <li
                key={item.id}
                onMouseEnter={() => setHovered(randomHover(item.id))}
                onMouseLeave={() => setHovered(null)}
              >
                {/* The label of the next item and a 24 px shift appear under the pointer */}
                <a
                  href={`#${item.id}`}
                  data-hovered={isHovered}
                  style={
                    isHovered
                      ? ({
                          "--shift-x": `${hovered.dx}px`,
                          "--shift-y": `${hovered.dy}px`,
                        } as CSSProperties)
                      : undefined
                  }
                  className="wcag-contest-menu-item block rounded-lg px-3 py-2"
                >
                  {isHovered
                    ? ITEMS[(index + 1) % ITEMS.length].label
                    : item.label}
                </a>
              </li>
            );
          })}
        </ul>
      ) : null}
    </nav>
  );
}
