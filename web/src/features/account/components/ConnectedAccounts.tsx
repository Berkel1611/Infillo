"use client";

import { HugeiconsIcon } from "@hugeicons/react";
import { useSearchParams } from "next/navigation";
import { useId } from "react";
import { toast } from "sonner";

import { useCsrfToken } from "@/features/auth/hooks";
import {
  SOCIAL_ICONS,
  SOCIAL_PROVIDERS,
  socialConnectUrl,
  socialErrorMessage,
} from "@/features/auth/social";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import {
  Card,
  CardContent,
  CardDescription,
  CardHeader,
} from "@/shared/ui/card";
import { FormAlert } from "@/shared/ui/form-alert";
import { Spinner } from "@/shared/ui/spinner";

import { useSocialAccounts, useUnlinkSocialAccount } from "../hooks";

/**
 * Portals connected to the account: connecting is a plain form POST (the whole window goes to
 * the portal and comes back here), disconnecting is a request. The last way to log in cannot be
 * removed: the API refuses it too, the disabled button only says why before the click.
 */
export function ConnectedAccounts() {
  const accounts = useSocialAccounts();
  const csrf = useCsrfToken();
  const unlink = useUnlinkSocialAccount();
  const lockedId = useId();
  // The API sends the browser back here with ?error=SOCIAL_... when connecting fails
  const connectError = socialErrorMessage(useSearchParams().get("error"));

  const connected = accounts.data?.providers ?? [];
  const lastMethod =
    accounts.data !== undefined &&
    !accounts.data.has_password &&
    connected.length === 1;

  function disconnect(id: string, label: string) {
    unlink.mutate(id, {
      onSuccess: () => toast.success(`Rozłączono konto ${label}.`),
    });
  }

  return (
    <Card>
      <CardHeader>
        <h2 className="text-base font-medium">Połączone konta</h2>
        <CardDescription>
          Zaloguj się jednym kliknięciem przez portal połączony z tym kontem.
        </CardDescription>
      </CardHeader>
      <CardContent className="flex flex-col gap-4">
        {connectError !== null && (
          <FormAlert title="Nie udało się połączyć konta">
            {connectError}
          </FormAlert>
        )}
        {unlink.isError && (
          <FormAlert title="Nie udało się rozłączyć konta">
            {errorMessage(unlink.error)}
          </FormAlert>
        )}
        {accounts.isPending && (
          <div className="flex justify-center py-4">
            <Spinner className="size-5" />
          </div>
        )}
        {accounts.isError && (
          <FormAlert title="Nie udało się wczytać połączonych kont">
            {errorMessage(accounts.error)}{" "}
            <button
              type="button"
              className="font-medium underline"
              onClick={() => void accounts.refetch()}
            >
              Spróbuj ponownie
            </button>
          </FormAlert>
        )}
        {accounts.data && (
          <ul className="flex flex-col divide-y">
            {SOCIAL_PROVIDERS.map(({ id, label }) => {
              const isConnected = connected.includes(id);
              const removing = unlink.isPending && unlink.variables === id;
              return (
                <li
                  key={id}
                  className="flex items-center justify-between gap-3 py-3 first:pt-0 last:pb-0"
                >
                  <div className="flex items-center gap-3">
                    <HugeiconsIcon
                      icon={SOCIAL_ICONS[id]}
                      className="size-5 text-muted-foreground"
                      aria-hidden
                    />
                    <div className="flex flex-col">
                      <span className="font-medium">{label}</span>
                      {/* The state is text, not only a color or an icon */}
                      <span className="text-sm text-muted-foreground">
                        {isConnected ? "Połączono" : "Niepołączono"}
                      </span>
                    </div>
                  </div>
                  {isConnected ? (
                    <Button
                      type="button"
                      variant="outline"
                      aria-label={`Rozłącz ${label}`}
                      disabled={lastMethod || unlink.isPending}
                      aria-describedby={lastMethod ? lockedId : undefined}
                      onClick={() => disconnect(id, label)}
                    >
                      {removing && <Spinner data-icon="inline-start" />}
                      Rozłącz
                    </Button>
                  ) : (
                    <form method="post" action={socialConnectUrl(id)}>
                      <input
                        type="hidden"
                        name="csrfmiddlewaretoken"
                        value={csrf.data ?? ""}
                      />
                      <Button
                        type="submit"
                        variant="outline"
                        aria-label={`Połącz ${label}`}
                        disabled={!csrf.data}
                      >
                        Połącz
                      </Button>
                    </form>
                  )}
                </li>
              );
            })}
          </ul>
        )}
        {lastMethod && (
          <p id={lockedId} className="text-sm text-muted-foreground">
            To jedyny sposób logowania do tego konta, więc nie można go
            rozłączyć. Połącz najpierw inny portal.
          </p>
        )}
        {csrf.isError && (
          <p role="alert" className="text-sm text-destructive">
            Łączenie kont jest chwilowo niedostępne.
          </p>
        )}
      </CardContent>
    </Card>
  );
}
