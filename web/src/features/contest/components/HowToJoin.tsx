import { STEPS } from "../data";
import { SECTION_IDS } from "../sections";

export function HowToJoin() {
  return (
    <section id={SECTION_IDS.howToJoin} className="mt-10">
      {/* Violation #4: jumps from h1 straight to h4, and the h4 is the biggest heading */}
      <h4 className="wcag-heading-huge">Jak wziąć udział</h4>
      <ol className="wcag-pale mt-3 list-decimal space-y-1 pl-6">
        {STEPS.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
    </section>
  );
}
