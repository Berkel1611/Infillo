import { STEPS } from "../data";

export function HowToJoin() {
  return (
    <section className="mt-10">
      {/* Violation #4: jumps from h1 straight to h4 */}
      <h4 className="text-xl font-semibold">Jak wziąć udział</h4>
      <ol className="wcag-muted mt-3 list-decimal space-y-1 pl-6">
        {STEPS.map((step) => (
          <li key={step}>{step}</li>
        ))}
      </ol>
    </section>
  );
}
