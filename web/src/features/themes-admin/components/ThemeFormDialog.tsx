"use client";

import { useState } from "react";
import { useForm, useWatch } from "react-hook-form";
import type { UseFormRegisterReturn } from "react-hook-form";
import { toast } from "sonner";

import { useSaveTheme } from "@/features/themes/hooks";
import type { Theme, ThemeInput } from "@/features/themes/types";
import { applyServerErrors } from "@/shared/api/apply-server-errors";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import {
  Dialog,
  DialogClose,
  DialogContent,
  DialogDescription,
  DialogFooter,
  DialogHeader,
  DialogTitle,
} from "@/shared/ui/dialog";
import { FormAlert } from "@/shared/ui/form-alert";
import { FormField } from "@/shared/ui/form-field";
import { Input } from "@/shared/ui/input";
import { Spinner } from "@/shared/ui/spinner";

import { contrastRatio } from "../contrast";

/** Create a theme, or edit the given one. */
export type ThemeFormTarget =
  { mode: "create" } | { mode: "edit"; theme: Theme };

const HEX_COLOR = /^#[0-9a-fA-F]{6}$/;
const FIELDS = ["name", "primary", "secondary", "accent"] as const;
// Below 3:1 a button in the main color is hard to see on the white background (WCAG 1.4.11)
const MIN_PRIMARY_CONTRAST = 3;
const COLOR_FIELDS = [
  { name: "primary", label: "Kolor główny (przyciski, akcenty)" },
  { name: "secondary", label: "Kolor drugi (tekst, powierzchnie)" },
  { name: "accent", label: "Kolor dodatkowy (wyróżnienia)" },
] as const;

const nameRules = {
  validate: (value: string) =>
    value.trim().length >= 2 || "Nazwa musi mieć co najmniej 2 znaki.",
  maxLength: { value: 40, message: "Nazwa może mieć najwyżej 40 znaków." },
};
const colorRules = {
  validate: (value: string) =>
    HEX_COLOR.test(value.trim()) ||
    "Podaj kolor w formacie #rrggbb, na przykład #ef6c22.",
};

type ThemeFormDialogProps = {
  /** Where the focus goes when the dialog closes (see ThemesAdminPage). */
  finalFocus?: () => HTMLElement | null;
  /** null = closed. */
  target: ThemeFormTarget | null;
  onClose: () => void;
};

export function ThemeFormDialog({
  target,
  finalFocus,
  onClose,
}: ThemeFormDialogProps) {
  return (
    <Dialog
      open={target !== null}
      onOpenChange={(open) => {
        if (!open) {
          onClose();
        }
      }}
    >
      <DialogContent finalFocus={finalFocus}>
        {target && (
          // key: every opening starts with a clean form
          <ThemeForm
            key={target.mode === "edit" ? target.theme.id : "new"}
            target={target}
            onClose={onClose}
          />
        )}
      </DialogContent>
    </Dialog>
  );
}

function ThemeForm({
  target,
  onClose,
}: {
  target: ThemeFormTarget;
  onClose: () => void;
}) {
  const saveTheme = useSaveTheme();
  const [generalError, setGeneralError] = useState<unknown>(null);
  const edited = target.mode === "edit" ? target.theme : undefined;

  const {
    register,
    handleSubmit,
    setError,
    setValue,
    control,
    formState: { errors },
  } = useForm<ThemeInput>({
    defaultValues: {
      name: edited?.name ?? "",
      primary: edited?.primary ?? "#ef6c22",
      secondary: edited?.secondary ?? "#284972",
      accent: edited?.accent ?? "#a1d862",
    },
  });

  // useWatch (not watch): it re-renders on every keystroke and is safe with React Compiler
  const colors = useWatch({
    control,
    name: ["primary", "secondary", "accent"],
  });
  const primary = colors[0].trim();
  const lowContrast =
    HEX_COLOR.test(primary) &&
    contrastRatio(primary, "#ffffff") < MIN_PRIMARY_CONTRAST;

  const onSubmit = handleSubmit((values) => {
    setGeneralError(null);
    const input: ThemeInput = {
      name: values.name.trim(),
      primary: values.primary.trim(),
      secondary: values.secondary.trim(),
      accent: values.accent.trim(),
    };
    saveTheme.mutate(
      { id: edited?.id, input },
      {
        onSuccess: () => {
          toast.success(edited ? "Zapisano motyw." : "Dodano motyw.");
          onClose();
        },
        onError: (error) => {
          if (!applyServerErrors(error, setError, FIELDS)) {
            setGeneralError(error);
          }
        },
      },
    );
  });

  return (
    <form onSubmit={onSubmit} noValidate className="grid gap-5">
      <DialogHeader>
        <DialogTitle>{edited ? "Edycja motywu" : "Nowy motyw"}</DialogTitle>
        <DialogDescription>
          Trzy kolory bazowe. Resztę palety aplikacja wylicza z nich sama.
        </DialogDescription>
      </DialogHeader>

      {generalError !== null && (
        <FormAlert title="Nie udało się zapisać motywu">
          {errorMessage(generalError)}
        </FormAlert>
      )}

      <FormField label="Nazwa" error={errors.name?.message}>
        {(field) => (
          <Input
            {...field}
            autoComplete="off"
            {...register("name", nameRules)}
          />
        )}
      </FormField>

      {COLOR_FIELDS.map(({ name, label }, index) => (
        <FormField
          key={name}
          label={label}
          error={errors[name]?.message}
          description={
            <>Format #rrggbb. Możesz też wybrać kolor selektorem obok.</>
          }
        >
          {(field) => (
            <ColorInput
              control={field}
              label={label}
              value={colors[index]}
              registration={register(name, colorRules)}
              onPick={(color) =>
                setValue(name, color, {
                  shouldDirty: true,
                  shouldValidate: true,
                })
              }
            />
          )}
        </FormField>
      ))}

      {/* The preview only illustrates: the values are in the fields above */}
      <div aria-hidden className="flex h-8 overflow-hidden rounded-xl border">
        {colors.map((color, index) => (
          <div
            key={index}
            className="flex-1"
            style={{
              backgroundColor: HEX_COLOR.test(color.trim())
                ? color.trim()
                : "transparent",
            }}
          />
        ))}
      </div>

      {/* A polite live region that is always there, so a screen reader announces its text */}
      <p aria-live="polite" className="min-h-5 text-sm text-muted-foreground">
        {lowContrast
          ? "Uwaga: kolor główny ma niski kontrast z białym tłem (poniżej 3:1), więc przyciski mogą być słabo widoczne. Możesz go zapisać mimo to."
          : ""}
      </p>

      <DialogFooter>
        <DialogClose render={<Button type="button" variant="outline" />}>
          Anuluj
        </DialogClose>
        <Button type="submit" disabled={saveTheme.isPending}>
          {saveTheme.isPending && <Spinner data-icon="inline-start" />}
          Zapisz
        </Button>
      </DialogFooter>
    </form>
  );
}

/** A hex text field (the source of truth) next to the native color picker. */
function ColorInput({
  control,
  label,
  value,
  registration,
  onPick,
}: {
  control: {
    id: string;
    "aria-invalid"?: true;
    "aria-describedby"?: string;
  };
  label: string;
  value: string;
  registration: UseFormRegisterReturn;
  onPick: (color: string) => void;
}) {
  const trimmed = value.trim();
  return (
    <div className="flex items-center gap-2">
      <input
        type="color"
        aria-label={`${label}: selektor koloru`}
        // The picker accepts only a valid #rrggbb value
        value={HEX_COLOR.test(trimmed) ? trimmed.toLowerCase() : "#000000"}
        onChange={(event) => onPick(event.target.value)}
        className="size-9 shrink-0 cursor-pointer rounded-lg border bg-transparent p-0.5"
      />
      <Input
        {...control}
        autoComplete="off"
        spellCheck={false}
        className="font-mono"
        {...registration}
      />
    </div>
  );
}
