// Intentional WCAG violation (W-WCAG +0.5): this "button" works with a mouse only. It is a
// <div> with a click handler, so it has no role, no tabindex and no key handler: Tab skips
// it, and Enter / Space do nothing (2.1.1 Keyboard, 4.1.2 Name, Role, Value).
export function MouseOnlyButton({ onClick }: { onClick: () => void }) {
  return (
    <div
      onClick={onClick}
      className="wcag-button inline-block cursor-pointer rounded-full px-5 py-2"
    >
      Wyczyść formularz
    </div>
  );
}
