"use client";

import { CloudAlertIcon, Notification01Icon } from "@hugeicons/core-free-icons";
import { useState } from "react";
import { toast } from "sonner";

import { ApiError } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";
import { PageMessage, PageSpinner } from "@/shared/layout/page-states";
import { cn } from "@/shared/lib/utils";
import { Button } from "@/shared/ui/button";
import { PageNav } from "@/shared/ui/page-nav";

import { useMarkAllRead, useNotifications, useUnreadCount } from "../hooks";
import { PAGE_SIZE, type NotificationsQuery } from "../types";
import { NotificationItem } from "./NotificationItem";

export function NotificationsPage() {
  const [query, setQuery] = useState<NotificationsQuery>({
    page: 1,
    pageSize: PAGE_SIZE,
    unreadOnly: false,
  });
  const { data, error, isPending, isError, isPlaceholderData, refetch } =
    useNotifications(query);
  const { data: unread = 0 } = useUnreadCount();
  const markAll = useMarkAllRead();

  // Reading notifications on the "unread" tab can remove the last page: the API answers 404
  // for a page that does not exist, so we offer a way back instead of a generic error
  const pageGone =
    isError &&
    query.page > 1 &&
    error instanceof ApiError &&
    error.status === 404;

  const totalPages = data ? Math.max(1, Math.ceil(data.count / PAGE_SIZE)) : 1;

  return (
    <div className="mx-auto flex max-w-3xl flex-col gap-6 px-4 py-8">
      <h1 className="text-3xl font-semibold">Powiadomienia</h1>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <div role="group" aria-label="Filtr powiadomień" className="flex gap-2">
          <Button
            variant={query.unreadOnly ? "outline" : "default"}
            aria-pressed={!query.unreadOnly}
            onClick={() =>
              setQuery((q) => ({ ...q, unreadOnly: false, page: 1 }))
            }
          >
            Wszystkie
          </Button>
          <Button
            variant={query.unreadOnly ? "default" : "outline"}
            aria-pressed={query.unreadOnly}
            onClick={() =>
              setQuery((q) => ({ ...q, unreadOnly: true, page: 1 }))
            }
          >
            Nieprzeczytane
          </Button>
        </div>
        <Button
          variant="outline"
          disabled={unread === 0 || markAll.isPending}
          onClick={() =>
            markAll.mutate(undefined, {
              onError: (err) => toast.error(errorMessage(err)),
            })
          }
        >
          Oznacz wszystkie jako przeczytane
        </Button>
      </div>

      {isPending ? (
        <PageSpinner />
      ) : pageGone ? (
        <PageMessage
          heading="h2"
          icon={Notification01Icon}
          title="Ta strona już nie istnieje"
          description="Lista powiadomień się zmieniła."
          action={
            <Button onClick={() => setQuery((q) => ({ ...q, page: 1 }))}>
              Przejdź do pierwszej strony
            </Button>
          }
        />
      ) : isError ? (
        <PageMessage
          heading="h2"
          icon={CloudAlertIcon}
          title="Nie udało się wczytać powiadomień"
          description="Sprawdź połączenie i spróbuj ponownie."
          action={<Button onClick={() => refetch()}>Spróbuj ponownie</Button>}
        />
      ) : (
        <div
          aria-busy={isPlaceholderData}
          className={cn(
            "flex flex-col gap-4 transition-opacity",
            isPlaceholderData && "opacity-60",
          )}
        >
          {data.results.length === 0 ? (
            <PageMessage
              heading="h2"
              icon={Notification01Icon}
              title={
                query.unreadOnly
                  ? "Brak nieprzeczytanych powiadomień"
                  : "Nie masz jeszcze powiadomień"
              }
              description="Pojawią się tutaj, gdy coś się wydarzy."
            />
          ) : (
            <ul className="flex flex-col rounded-2xl border bg-card p-1">
              {data.results.map((notification) => (
                <NotificationItem
                  key={notification.id}
                  notification={notification}
                />
              ))}
            </ul>
          )}

          <PageNav
            page={query.page}
            totalPages={totalPages}
            hasPrevious={data.previous !== null}
            hasNext={data.next !== null}
            onPageChange={(page) => setQuery((q) => ({ ...q, page }))}
          />
        </div>
      )}
    </div>
  );
}
