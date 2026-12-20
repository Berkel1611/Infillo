"use client";

import { useEffect, useState } from "react";

import { Popup } from "./Popup";

// id of the "Opis wydruku" field in EntryForm: focusing it opens the hint popup
const DESCRIPTION_FIELD_ID = "contest-description";

// Intentional WCAG violation (W-WCAG +0.5): popups that interrupt and persist. The hint opens
// as soon as the field gets focus (3.2.1 On Focus) and its close button runs away from the
// mouse (see Popup). Listening on `document` keeps EntryForm unaware of the popups.
export function ContestPopups() {
  const [hintOpen, setHintOpen] = useState(false);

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
    </div>
  );
}
