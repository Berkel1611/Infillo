import { TAB_DEMO_CLASS, TAB_ORDER } from "../tab-order";

const BUTTON_CLASS = `wcag-button ${TAB_DEMO_CLASS} rounded-full px-5 py-2`;

// The buttons do nothing: the violation is their tab order (see tab-order.ts)
export function TabOrderDemo() {
  return (
    <section className="mt-10">
      <h2 className="wcag-heading-tiny">Narzędzia listy</h2>
      <div className="mt-3 flex flex-wrap gap-3">
        <button
          type="button"
          tabIndex={TAB_ORDER.sort}
          className={BUTTON_CLASS}
        >
          Sortuj
        </button>
        <button
          type="button"
          tabIndex={TAB_ORDER.filter}
          className={BUTTON_CLASS}
        >
          Filtruj
        </button>
        <button
          type="button"
          tabIndex={TAB_ORDER.reset}
          className={BUTTON_CLASS}
        >
          Resetuj
        </button>
        <button
          type="button"
          tabIndex={TAB_ORDER.export}
          className={BUTTON_CLASS}
        >
          Eksportuj
        </button>
      </div>
    </section>
  );
}
