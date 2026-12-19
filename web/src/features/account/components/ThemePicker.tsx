"use client";

import { useState } from "react";
import { toast } from "sonner";

import type { User } from "@/features/auth/types";
import { useSetMyTheme, useThemes } from "@/features/themes/hooks";
import { errorMessage } from "@/shared/api/error-messages";
import { PageSpinner } from "@/shared/layout/page-states";
import { Button } from "@/shared/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/shared/ui/card";
import { FormAlert } from "@/shared/ui/form-alert";
import { Spinner } from "@/shared/ui/spinner";

/** The user's own color theme: one radio group, saved for the account (not for the device). */
export function ThemePicker({ user }: { user: User }) {
  const { data: themes, isPending, error, refetch } = useThemes();
  const setMyTheme = useSetMyTheme();
  // null = the user has not touched the radios since the last save
  const [choice, setChoice] = useState<number | null>(null);
  const [saveError, setSaveError] = useState<unknown>(null);

  const defaultTheme = themes?.find((theme) => theme.is_default);
  // No saved choice means "follow the default theme"
  const savedId = user.theme_id ?? defaultTheme?.id ?? null;
  const selectedId = choice ?? savedId;
  const changed = choice !== null && choice !== savedId;

  function onSubmit(event: React.SubmitEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!changed || selectedId === null) {
      return;
    }
    setSaveError(null);
    // Picking the default theme stores "no choice", so the user follows later changes of it
    const themeId = selectedId === defaultTheme?.id ? null : selectedId;
    setMyTheme.mutate(themeId, {
      onSuccess: () => {
        setChoice(null);
        const name = themes?.find((theme) => theme.id === selectedId)?.name;
        toast.success(`Zapisano motyw: ${name}.`);
      },
      onError: (error) => setSaveError(error),
    });
  }

  return (
    <Card>
      <CardHeader>
        <h2 className="text-base font-medium">Motyw kolorystyczny</h2>
        <CardDescription>
          Wybierz kolory aplikacji. Zmiana dotyczy tylko Twojego konta.
        </CardDescription>
      </CardHeader>

      <CardContent>
        {themes === undefined ? (
          isPending ? (
            <PageSpinner />
          ) : (
            <div className="flex flex-col items-start gap-3">
              <FormAlert title="Nie udało się wczytać motywów">
                {errorMessage(error)}
              </FormAlert>
              <Button variant="outline" onClick={() => refetch()}>
                Spróbuj ponownie
              </Button>
            </div>
          )
        ) : (
          <form onSubmit={onSubmit} noValidate className="flex flex-col gap-4">
            {saveError !== null && (
              <FormAlert title="Nie udało się zapisać motywu">
                {errorMessage(saveError)}
              </FormAlert>
            )}
            <fieldset className="flex flex-col gap-2">
              <legend className="sr-only">Motyw kolorystyczny</legend>
              {themes.map((theme) => (
                <label
                  key={theme.id}
                  className="flex cursor-pointer items-center gap-3 rounded-xl border p-3 has-checked:border-primary has-checked:bg-accent/40 has-focus-visible:ring-[3px] has-focus-visible:ring-ring/50"
                >
                  <input
                    type="radio"
                    name="theme"
                    value={theme.id}
                    checked={selectedId === theme.id}
                    onChange={() => setChoice(theme.id)}
                    className="size-4 accent-primary"
                  />
                  <span className="flex-1 font-medium">
                    {theme.name}
                    {theme.is_default && (
                      <span className="ml-2 text-sm font-normal text-muted-foreground">
                        (domyślny)
                      </span>
                    )}
                  </span>
                  {/* The swatches only illustrate: the name already says which theme it is */}
                  <span aria-hidden className="flex gap-1">
                    {[theme.primary, theme.secondary, theme.accent].map(
                      (color, index) => (
                        <span
                          key={index}
                          className="size-5 rounded-full border"
                          style={{ backgroundColor: color }}
                        />
                      ),
                    )}
                  </span>
                </label>
              ))}
            </fieldset>
            <Button
              type="submit"
              disabled={!changed || setMyTheme.isPending}
              className="self-start"
            >
              {setMyTheme.isPending && <Spinner data-icon="inline-start" />}
              {setMyTheme.isPending ? "Zapisywanie..." : "Zapisz motyw"}
            </Button>
          </form>
        )}
      </CardContent>
    </Card>
  );
}
