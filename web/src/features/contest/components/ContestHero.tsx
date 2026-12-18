export function ContestHero() {
  return (
    <section className="wcag-surface rounded-3xl px-6 py-10 md:px-10">
      <h1 className="text-4xl font-semibold">
        Konkurs Infillo: wygraj zestaw filamentów
      </h1>
      {/* Violation #2: low-contrast body text (see wcag-demo.css) */}
      <p className="wcag-muted mt-4 max-w-2xl text-lg">
        Pokaż nam swój najlepszy wydruk 3D. Najciekawsze prace nagrodzimy
        filamentami, bonami i limitowanymi figurkami. Zgłoszenia przyjmujemy do
        końca stycznia.
      </p>
    </section>
  );
}
