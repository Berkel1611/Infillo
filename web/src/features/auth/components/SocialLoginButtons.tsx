"use client";

import { HugeiconsIcon } from "@hugeicons/react";

import { Button } from "@/shared/ui/button";
import { Separator } from "@/shared/ui/separator";

import { useCsrfToken } from "../hooks";
import {
  SOCIAL_ICONS,
  SOCIAL_PROVIDERS,
  socialNextValue,
  socialStartUrl,
} from "../social";

/**
 * One form per portal: a plain POST to the API (a full page navigation, not fetch), because
 * the portal's consent screen needs the whole browser window. The CSRF token proves that the
 * request comes from our page; the API starts the OAuth flow only for a valid one.
 */
export function SocialLoginButtons({ next }: { next: string }) {
  const csrf = useCsrfToken();

  return (
    <div className="mt-6 flex flex-col gap-4">
      <div className="flex items-center gap-3" aria-hidden>
        <Separator className="flex-1" />
        <span className="text-sm text-muted-foreground">lub</span>
        <Separator className="flex-1" />
      </div>
      {csrf.isError && (
        <p role="alert" className="text-sm text-destructive">
          Logowanie przez portale jest chwilowo niedostępne.
        </p>
      )}
      <div
        role="group"
        aria-label="Logowanie przez portale"
        className="grid gap-2 sm:grid-cols-2"
      >
        {SOCIAL_PROVIDERS.map(({ id, label }) => (
          <form key={id} method="post" action={socialStartUrl(id)}>
            <input
              type="hidden"
              name="csrfmiddlewaretoken"
              value={csrf.data ?? ""}
            />
            <input type="hidden" name="process" value="login" />
            <input type="hidden" name="next" value={socialNextValue(next)} />
            <Button
              type="submit"
              variant="outline"
              className="w-full"
              disabled={!csrf.data}
            >
              <HugeiconsIcon
                icon={SOCIAL_ICONS[id]}
                data-icon="inline-start"
                aria-hidden
              />
              Kontynuuj z {label}
            </Button>
          </form>
        ))}
      </div>
    </div>
  );
}
