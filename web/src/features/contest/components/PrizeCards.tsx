import { PRIZES } from "../data";
import { SECTION_IDS } from "../sections";

export function PrizeCards() {
  return (
    <section id={SECTION_IDS.prizes} className="mt-10">
      {/* Violation #4: a second h1 on the page, tiny as well (see also ContestHero) */}
      <h1 className="wcag-heading-tiny">Do wygrania</h1>
      {/* Violation #5: the fixed-width box cuts its content, the cards overlap */}
      <div className="wcag-fixed mt-4">
        <ul className="grid grid-cols-3 gap-4">
          {PRIZES.map((prize) => (
            <li key={prize.place} className="wcag-prize-card wcag-surface">
              {/* Violation #4: h3 used only for its look, right after an h1 */}
              <h3 className="wcag-prize-caption">{prize.place}</h3>
              <p className="font-medium">{prize.title}</p>
              <p className="wcag-muted">{prize.description}</p>
            </li>
          ))}
        </ul>
      </div>
    </section>
  );
}
