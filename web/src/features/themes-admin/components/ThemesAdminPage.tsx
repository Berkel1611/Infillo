"use client";

import { CloudAlertIcon } from "@hugeicons/core-free-icons";
import { useRef, useState } from "react";
import { toast } from "sonner";

import {
  useDeleteTheme,
  useMakeDefaultTheme,
  useThemes,
} from "@/features/themes/hooks";
import { MAX_THEMES, type Theme } from "@/features/themes/types";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@/shared/ui/alert-dialog";
import { Button } from "@/shared/ui/button";
import { Spinner } from "@/shared/ui/spinner";
import {
  Table,
  TableBody,
  TableCell,
  TableHead,
  TableHeader,
  TableRow,
} from "@/shared/ui/table";

import { ThemeFormDialog, type ThemeFormTarget } from "./ThemeFormDialog";

/** One dialog is open at a time; the value says which one and for which theme. */
type OpenDialog =
  | { type: "form"; target: ThemeFormTarget }
  | { type: "default"; id: number }
  | { type: "delete"; id: number }
  | null;

export function ThemesAdminPage() {
  const { data: themes, isPending, error, refetch } = useThemes();
  const makeDefault = useMakeDefaultTheme();
  const deleteTheme = useDeleteTheme();
  const [dialog, setDialog] = useState<OpenDialog>(null);
  // The button that opened the dialog. Dialogs are opened from state, not through a trigger
  // element, so the focus would be lost on close; this puts it back (see returnFocus below).
  const opener = useRef<HTMLElement | null>(null);
  const addButton = useRef<HTMLButtonElement>(null);

  // A failed refresh (e.g. after saving) must not hide the list that is already loaded
  if (themes === undefined) {
    return isPending ? (
      <PageSpinner />
    ) : (
      <PageMessage
        icon={CloudAlertIcon}
        title="Nie udało się wczytać motywów"
        description={errorMessage(error)}
        action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
      />
    );
  }

  const byId = new Map(themes.map((theme) => [theme.id, theme]));
  const close = () => setDialog(null);
  const limitReached = themes.length >= MAX_THEMES;

  // Back to the opener; when it is gone (the theme was deleted), to the "add" button
  const returnFocus = () =>
    opener.current?.isConnected ? opener.current : addButton.current;

  function open(next: OpenDialog, trigger: HTMLElement) {
    opener.current = trigger;
    setDialog(next);
  }

  const toDefault =
    dialog?.type === "default" ? byId.get(dialog.id) : undefined;
  const toDelete = dialog?.type === "delete" ? byId.get(dialog.id) : undefined;

  function confirmDefault() {
    if (!toDefault) {
      return;
    }
    makeDefault.mutate(toDefault.id, {
      onSuccess: () => {
        toast.success(`Motyw domyślny: ${toDefault.name}.`);
        close();
      },
      onError: (error) => {
        toast.error(errorMessage(error));
        close();
      },
    });
  }

  function confirmDelete() {
    if (!toDelete) {
      return;
    }
    deleteTheme.mutate(toDelete.id, {
      onSuccess: () => {
        toast.success(`Usunięto motyw: ${toDelete.name}.`);
        close();
      },
      onError: (error) => {
        // e.g. THEME_IS_DEFAULT: the theme became the default since the list was loaded
        toast.error(errorMessage(error));
        close();
      },
    });
  }

  return (
    <div className="mx-auto flex max-w-4xl flex-col gap-6 px-4 py-8">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <h1 className="text-3xl font-semibold">Motywy kolorystyczne</h1>
        <Button
          ref={addButton}
          disabled={limitReached}
          aria-describedby={limitReached ? "themes-limit" : undefined}
          onClick={(event) =>
            open(
              { type: "form", target: { mode: "create" } },
              event.currentTarget,
            )
          }
        >
          Dodaj motyw
        </Button>
      </div>
      <p className="text-muted-foreground">
        Motyw domyślny widzą goście i użytkownicy, którzy nie wybrali własnego.
        Zmiana jego kolorów zmienia wygląd całej aplikacji. Użytkownicy
        usuniętego motywu wracają do domyślnego.
      </p>
      {limitReached && (
        <p id="themes-limit" className="text-sm text-muted-foreground">
          Osiągnięto limit {MAX_THEMES} motywów. Usuń któryś, aby dodać
          następny.
        </p>
      )}

      <Table>
        <TableHeader>
          <TableRow>
            <TableHead>Motyw</TableHead>
            <TableHead>Kolory</TableHead>
            <TableHead>
              <span className="sr-only">Akcje</span>
            </TableHead>
          </TableRow>
        </TableHeader>
        <TableBody>
          {themes.map((theme) => (
            <ThemeRow
              key={theme.id}
              theme={theme}
              onEdit={(trigger) =>
                open({ type: "form", target: { mode: "edit", theme } }, trigger)
              }
              onMakeDefault={(trigger) =>
                open({ type: "default", id: theme.id }, trigger)
              }
              onDelete={(trigger) =>
                open({ type: "delete", id: theme.id }, trigger)
              }
            />
          ))}
        </TableBody>
      </Table>

      <ThemeFormDialog
        target={dialog?.type === "form" ? dialog.target : null}
        finalFocus={returnFocus}
        onClose={close}
      />

      <AlertDialog
        open={toDefault !== undefined}
        onOpenChange={(isOpen) => {
          if (!isOpen) {
            close();
          }
        }}
      >
        <AlertDialogContent finalFocus={returnFocus}>
          <AlertDialogHeader>
            <AlertDialogTitle>Ustawić motyw jako domyślny?</AlertDialogTitle>
            <AlertDialogDescription>
              Motyw „{toDefault?.name}” zobaczą wszyscy goście i użytkownicy bez
              własnego wyboru.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Anuluj</AlertDialogCancel>
            <AlertDialogAction
              disabled={makeDefault.isPending}
              onClick={confirmDefault}
            >
              {makeDefault.isPending && <Spinner data-icon="inline-start" />}
              Ustaw jako domyślny
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>

      <AlertDialog
        open={toDelete !== undefined}
        onOpenChange={(isOpen) => {
          if (!isOpen) {
            close();
          }
        }}
      >
        <AlertDialogContent finalFocus={returnFocus}>
          <AlertDialogHeader>
            <AlertDialogTitle>Usunąć motyw?</AlertDialogTitle>
            <AlertDialogDescription>
              Motyw „{toDelete?.name}” zostanie usunięty, a jego użytkownicy
              wrócą do motywu domyślnego. Tej operacji nie można cofnąć.
            </AlertDialogDescription>
          </AlertDialogHeader>
          <AlertDialogFooter>
            <AlertDialogCancel>Anuluj</AlertDialogCancel>
            <AlertDialogAction
              variant="destructive"
              disabled={deleteTheme.isPending}
              onClick={confirmDelete}
            >
              {deleteTheme.isPending && <Spinner data-icon="inline-start" />}
              Usuń
            </AlertDialogAction>
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  );
}

function ThemeRow({
  theme,
  onEdit,
  onMakeDefault,
  onDelete,
}: {
  theme: Theme;
  onEdit: (trigger: HTMLElement) => void;
  onMakeDefault: (trigger: HTMLElement) => void;
  onDelete: (trigger: HTMLElement) => void;
}) {
  const colors = [theme.primary, theme.secondary, theme.accent];
  return (
    <TableRow>
      <TableCell className="font-medium">
        {theme.name}
        {theme.is_default && (
          <span className="ml-2 text-sm font-normal text-muted-foreground">
            (domyślny)
          </span>
        )}
      </TableCell>
      <TableCell>
        <div className="flex items-center gap-2">
          {/* The swatches only illustrate: the exact values follow as text */}
          <span aria-hidden className="flex gap-1">
            {colors.map((color, index) => (
              <span
                key={index}
                className="size-5 rounded-full border"
                style={{ backgroundColor: color }}
              />
            ))}
          </span>
          <span className="font-mono text-xs text-muted-foreground">
            {colors.join(" ")}
          </span>
        </div>
      </TableCell>
      <TableCell>
        <div className="flex flex-wrap justify-end gap-2">
          <Button
            variant="outline"
            size="sm"
            aria-label={`Edytuj motyw ${theme.name}`}
            onClick={(event) => onEdit(event.currentTarget)}
          >
            Edytuj
          </Button>
          {!theme.is_default && (
            <>
              <Button
                variant="outline"
                size="sm"
                aria-label={`Ustaw motyw ${theme.name} jako domyślny`}
                onClick={(event) => onMakeDefault(event.currentTarget)}
              >
                Ustaw jako domyślny
              </Button>
              <Button
                variant="outline"
                size="sm"
                aria-label={`Usuń motyw ${theme.name}`}
                onClick={(event) => onDelete(event.currentTarget)}
              >
                Usuń
              </Button>
            </>
          )}
        </div>
      </TableCell>
    </TableRow>
  );
}
