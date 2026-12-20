"use client";

import { useEffect, useState } from "react";

import { Popup } from "./Popup";

// id of the "Opis wydruku" field in EntryForm: focusing it opens the hint popup
const DESCRIPTION_FIELD_ID = "contest-description";

// The newsletter popup opens this long after the page loads, and again after each close
const NEWSLETTER_DELAY_MS = 5000;

// Intentional WCAG violation (W-WCAG +0.5): popups that interrupt and persist. The hint opens
// as soon as the field gets focus (3.2.1 On Focus) and its close button runs away from the
// mouse (see Popup). The newsletter popup opens on its own and comes back after every close
// (2.2.4 Interruptions). Listening on `document` keeps EntryForm unaware of the popups.
export function ContestPopups() {
  const [hintOpen, setHintOpen] = useState(false);
  const [newsletterOpen, setNewsletterOpen] = useState(false);

  // Closed: wait, then open again by itself (the first time it counts from the page load)
  useEffect(() => {
    if (newsletterOpen) {
      return;
    }
    const timer = window.setTimeout(
      () => setNewsletterOpen(true),
      NEWSLETTER_DELAY_MS,
    );
    return () => window.clearTimeout(timer);
  }, [newsletterOpen]);

  useEffect(() => {
    function handleFocusIn(event: FocusEvent) {
      if (
        event.target instanceof HTMLElement &&
        event.target.id === DESCRIPTION_FIELD_ID
      ) {
        setHintOpen(true);
      }
    }
    document.addEventListener("focusin", handleFocusIn);
    return () => document.removeEventListener("focusin", handleFocusIn);
  }, []);

  return (
    <div className="wcag-popups">
      {hintOpen ? (
        <Popup
          title="Wskazówka do opisu"
          onClose={() => setHintOpen(false)}
          runaway
        >
          Napisz, z jakiego filamentu i na jakiej drukarce powstał wydruk oraz
          ile trwał druk.
        </Popup>
      ) : null}
      {newsletterOpen ? (
        <Popup
          title="Zapisz się na newsletter"
          onClose={() => setNewsletterOpen(false)}
        >
          Raz w tygodniu wyślemy Ci nowe modele i zniżki na filamenty.
        </Popup>
      ) : null}
    </div>
  );
}
