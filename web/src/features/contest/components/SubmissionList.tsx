import { SUBMISSIONS } from "../data";
import { SECTION_IDS } from "../sections";

export function SubmissionList() {
  return (
    <section id={SECTION_IDS.submissions} className="mt-10">
      {/* Violation #4: h2 after the h4 above (heading order is broken) and tiny */}
      <h2 className="wcag-heading-tiny">Zgłoszenia</h2>
      {/* Violation #3: the legend itself names the colours and nothing else marks a status */}
      <p className="wcag-muted mt-2">
        Zielone zgłoszenia są przyjęte, czerwone odrzucone.
      </p>
      <ul className="mt-3 divide-y">
        {SUBMISSIONS.map((submission) => (
          <li
            key={submission.id}
            className="flex items-center justify-between gap-4 py-3"
          >
            <span>
              <span className="font-medium">{submission.title}</span>{" "}
              <span className="wcag-muted">autor: {submission.author}</span>
            </span>
            {/* Violation #3: the status is shown by colour only, no text and no icon */}
            <span className="wcag-status-dot" data-status={submission.status} />
          </li>
        ))}
      </ul>
    </section>
  );
}
