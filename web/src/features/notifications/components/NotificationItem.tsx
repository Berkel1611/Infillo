// No "use client": only client components import this one, and a "use client" file may not take
// function props (Next would read them as Server Actions)
import Link from "next/link";

import { cn } from "@/shared/lib/utils";
import { Badge } from "@/shared/ui/badge";

import { useMarkRead } from "../hooks";
import { describeNotification } from "../labels";
import type { Notification } from "../types";

const dateFormat = new Intl.DateTimeFormat("pl-PL", {
  dateStyle: "medium",
  timeStyle: "short",
});

type NotificationItemProps = {
  notification: Notification;
  /** Called after the link was followed (the bell uses it to close its panel). */
  onNavigate?: () => void;
};

export function NotificationItem({
  notification,
  onNavigate,
}: NotificationItemProps) {
  const markRead = useMarkRead();
  const { text, href } = describeNotification(notification);
  const isUnread = notification.read_at === null;

  return (
    <li>
      <Link
        href={href}
        onClick={() => {
          // Fire and forget: the navigation must not wait for the request
          if (isUnread) {
            markRead.mutate(notification.id);
          }
          onNavigate?.();
        }}
        className="flex flex-col gap-1 rounded-xl px-3 py-2 outline-none hover:bg-muted focus-visible:ring-[3px] focus-visible:ring-ring/50"
      >
        <span className={cn("text-sm", isUnread && "font-medium")}>
          {isUnread && (
            // Text, not only colour, tells new from read ones
            <Badge className="mr-2 align-middle">Nowe</Badge>
          )}
          {text}
        </span>
        <time
          dateTime={notification.created_at}
          className="text-xs text-muted-foreground"
        >
          {dateFormat.format(new Date(notification.created_at))}
        </time>
      </Link>
    </li>
  );
}
