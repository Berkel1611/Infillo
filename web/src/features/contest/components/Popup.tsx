"use client";

import { type CSSProperties, type ReactNode, useState } from "react";

type Position = { top: string; left: string };

// Where the close button sits until the pointer comes near it: the top right corner
const HOME: Position = { top: "8px", left: "calc(100% - 40px)" };

function randomPosition(): Position {
  return {
    top: `${5 + Math.round(Math.random() * 65)}%`,
    left: `${5 + Math.round(Math.random() * 80)}%`,
  };
}

// Intentional WCAG violation (W-WCAG +0.5): a popup that does not behave like a dialog. It has
// no role and no live region (nothing announces it, 4.1.3), it does not take the focus
// (2.4.3), and Esc does not close it (2.1.1). With `runaway` its close button jumps to a
// random spot whenever the pointer enters it, so it is hard to hit with a mouse (2.5.8).
export function Popup({
  title,
  children,
  onClose,
  runaway = false,
}: {
  title: string;
  children: ReactNode;
  onClose?: () => void;
  runaway?: boolean;
}) {
  const [position, setPosition] = useState<Position>(HOME);
  const style: CSSProperties = { top: position.top, left: position.left };

  return (
    <div className="wcag-popup">
      <p className="font-medium">{title}</p>
      <div className="mt-1 text-sm">{children}</div>
      {onClose ? (
        <button
          type="button"
          aria-label="Zamknij"
          onClick={onClose}
          onMouseEnter={
            runaway ? () => setPosition(randomPosition()) : undefined
          }
          style={runaway ? style : undefined}
          className="wcag-popup-close rounded-full"
        >
          x
        </button>
      ) : null}
    </div>
  );
}
