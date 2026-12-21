"use client";

import {
  Facebook01Icon,
  Github01Icon,
  GoogleIcon,
  MicrosoftIcon,
} from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import { useQuery } from "@tanstack/react-query";

import { ApiError } from "@/shared/api/client";
import { Button } from "@/shared/ui/button";
import { Separator } from "@/shared/ui/separator";

import {
  SOCIAL_PROVIDERS,
  type SocialProviderId,
  fetchCsrfToken,
  socialNextValue,
  socialStartUrl,
} from "../social";

// Hugeicons are monochrome: they follow the text color (tokens, dark theme) and are decorative,
// because the button text already names the portal
const ICONS: Record<SocialProviderId, typeof GoogleIcon> = {
  google: GoogleIcon,
  facebook: Facebook01Icon,
  github: Github01Icon,
  microsoft: MicrosoftIcon,
};

/**
 * One form per portal: a plain POST to the API (a full page navigation, not fetch), because
 * the portal's consent screen needs the whole browser window. The CSRF token proves that the
 * request comes from our page; the API starts the OAuth flow only for a valid one.
 */
export function SocialLoginButtons({ next }: { next: string }) {
  const csrf = useQuery({
    queryKey: ["auth", "csrf"],
    queryFn: fetchCsrfToken,
    // A token is cheap and the cookie behind it may have changed: never reuse an old one
    staleTime: 0,
    gcTime: 0,
    refetchOnWindowFocus: false,
    // A 4xx will not fix itself; a network hiccup might
    retry: (count, error) =>
      count < 2 &&
      !(error instanceof ApiError && error.status >= 400 && error.status < 500),
  });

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
                icon={ICONS[id]}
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
