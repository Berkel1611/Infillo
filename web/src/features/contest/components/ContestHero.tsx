export function ContestHero() {
  return (
    <section className="wcag-surface rounded-3xl px-6 py-10 md:px-10">
      {/* Violation #4: the main heading is tiny (see wcag-demo.css) */}
      <h1 className="wcag-heading-tiny">
        Konkurs Infillo: wygraj zestaw filamentów
      </h1>
      {/* Violation #2: very pale yellow body text */}
      <p className="wcag-pale mt-4 max-w-2xl text-lg">
        Pokaż nam swój najlepszy wydruk 3D. Najciekawsze prace nagrodzimy
        filamentami, bonami i limitowanymi figurkami. Zgłoszenia przyjmujemy do
        końca stycznia.
      </p>
    </section>
  );
}
