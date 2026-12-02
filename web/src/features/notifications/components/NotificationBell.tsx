"use client";

import { Notification01Icon } from "@hugeicons/core-free-icons";
import { HugeiconsIcon } from "@hugeicons/react";
import Link from "next/link";
import { useState } from "react";
import { toast } from "sonner";

import { useCurrentUser } from "@/features/auth/hooks";
import { errorMessage } from "@/shared/api/error-messages";
import { Button } from "@/shared/ui/button";
import {
  Popover,
  PopoverContent,
  PopoverHeader,
  PopoverTitle,
  PopoverTrigger,
} from "@/shared/ui/popover";
import { Spinner } from "@/shared/ui/spinner";

import { useMarkAllRead, useNotifications, useUnreadCount } from "../hooks";
import { NotificationItem } from "./NotificationItem";

const PREVIEW_SIZE = 5;
const PREVIEW_QUERY = {
  page: 1,
  pageSize: PREVIEW_SIZE,
  unreadOnly: false,
};

/** The bell in the header: nothing for a guest, so no request is sent without a session. */
export function NotificationBell() {
  const { data: user } = useCurrentUser();
  return user ? <BellMenu /> : null;
}

function BellMenu() {
  const [open, setOpen] = useState(false);
  const { data: unread = 0 } = useUnreadCount();
  // The list is fetched only when the panel is open
  const { data, isPending, isError, refetch } = useNotifications(
    PREVIEW_QUERY,
    { enabled: open },
  );
  const markAll = useMarkAllRead();

  return (
    <Popover open={open} onOpenChange={setOpen}>
      <PopoverTrigger
        render={<Button variant="ghost" size="icon" className="relative" />}
        aria-label={`Powiadomienia, nieprzeczytane: ${unread}`}
      >
        <HugeiconsIcon icon={Notification01Icon} aria-hidden />
        {unread > 0 && (
          // The label above already says the number, so the visible badge is hidden from readers
          <span
            aria-hidden
            className="absolute -top-0.5 -right-0.5 flex h-4 min-w-4 items-center justify-center rounded-full bg-primary px-1 text-[10px] leading-none font-semibold text-primary-foreground"
          >
            {unread > 9 ? "9+" : unread}
          </span>
        )}
      </PopoverTrigger>
      <PopoverContent
        align="end"
        // max-w: on a narrow phone the panel shrinks instead of sticking out of the screen
        className="w-80 max-w-[calc(100vw-2rem)] gap-3 sm:w-96"
      >
        <PopoverHeader>
          <PopoverTitle>Powiadomienia</PopoverTitle>
        </PopoverHeader>

        {isPending ? (
          <div className="flex justify-center py-6">
            <Spinner />
          </div>
        ) : isError ? (
          <div className="flex flex-col items-start gap-2 py-2">
            <p role="alert" className="text-sm text-muted-foreground">
              Nie udało się wczytać powiadomień.
            </p>
            <Button variant="outline" size="sm" onClick={() => refetch()}>
              Spróbuj ponownie
            </Button>
          </div>
        ) : data.results.length === 0 ? (
          <p className="py-4 text-center text-sm text-muted-foreground">
            Nie masz jeszcze powiadomień.
          </p>
        ) : (
          <ul className="-mx-1 flex max-h-96 flex-col overflow-y-auto">
            {data.results.map((notification) => (
              <NotificationItem
                key={notification.id}
                notification={notification}
                onNavigate={() => setOpen(false)}
              />
            ))}
          </ul>
        )}

        <div className="flex flex-wrap items-center justify-between gap-x-2 gap-y-1">
          <Button
            variant="ghost"
            size="sm"
            disabled={unread === 0 || markAll.isPending}
            onClick={() =>
              markAll.mutate(undefined, {
                onError: (error) => toast.error(errorMessage(error)),
              })
            }
          >
            Oznacz wszystkie jako przeczytane
          </Button>
          <Button
            variant="link"
            size="sm"
            render={<Link href="/notifications" />}
            nativeButton={false}
            onClick={() => setOpen(false)}
          >
            Zobacz wszystkie
          </Button>
        </div>
      </PopoverContent>
    </Popover>
  );
}
