const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "medium",
  timeStyle: "short",
});

/** "2026-12-15T10:30:00Z" -> "15 gru 2026, 11:30" (the API sends ISO timestamps). */
export function formatDateTime(iso: string): string {
  return dateFormat.format(new Date(iso));
}
