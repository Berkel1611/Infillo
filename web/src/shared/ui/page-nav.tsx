import { Button } from "@/shared/ui/button";

type PageNavProps = {
  page: number;
  totalPages: number;
  hasPrevious: boolean;
  hasNext: boolean;
  onPageChange: (page: number) => void;
};

// Previous / next navigation for paginated lists; same layout as the existing result lists.
export function PageNav({
  page,
  totalPages,
  hasPrevious,
  hasNext,
  onPageChange,
}: PageNavProps) {
  if (totalPages <= 1) return null; // a single page needs no navigation

  return (
    <nav
      aria-label="Strony wyników"
      className="flex items-center justify-between gap-4"
    >
      <Button
        variant="outline"
        disabled={!hasPrevious}
        onClick={() => onPageChange(page - 1)}
      >
        Poprzednia
      </Button>
      <span className="text-sm text-muted-foreground">
        Strona {page} z {totalPages}
      </span>
      <Button
        variant="outline"
        disabled={!hasNext}
        onClick={() => onPageChange(page + 1)}
      >
        Następna
      </Button>
    </nav>
  );
}
