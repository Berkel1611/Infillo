// Static content of the contest page: there is no backend for it (the page only demonstrates WCAG violations)

export type Prize = { place: string; title: string; description: string };

export const PRIZES: Prize[] = [
  {
    place: "1. miejsce",
    title: "Zestaw filamentów premium",
    description:
      "Osiem szpul PLA w kolorach Galaxy Black, Silk Gold i Neon Green.",
  },
  {
    place: "2. miejsce",
    title: "Voucher na wydruki",
    description: "Bon na 150 zł do wykorzystania w sklepie Infillo.",
  },
  {
    place: "3. miejsce",
    title: "Figurka limitowana",
    description: "Ręcznie malowana figurka z naszej kolekcji.",
  },
];

export const STEPS: string[] = [
  "Wydrukuj dowolny model i zrób mu zdjęcie.",
  "Wypełnij formularz zgłoszenia i opisz swój wydruk.",
  "Poczekaj na akceptację zgłoszenia przez moderatora.",
  "Zbieraj głosy społeczności do końca stycznia.",
];

export type SubmissionStatus = "accepted" | "rejected";

export type Submission = {
  id: number;
  author: string;
  title: string;
  status: SubmissionStatus;
};

export const SUBMISSIONS: Submission[] = [
  { id: 1, author: "marta_3d", title: "Smok z przegubami", status: "accepted" },
  {
    id: 2,
    author: "kuba.print",
    title: "Organizer na biurko",
    status: "rejected",
  },
  { id: 3, author: "ola-makes", title: "Lampa Voronoi", status: "accepted" },
  {
    id: 4,
    author: "tomek_fdm",
    title: "Zawias bez montażu",
    status: "accepted",
  },
  {
    id: 5,
    author: "ania.layer",
    title: "Szachy w stylu retro",
    status: "rejected",
  },
];
