/** Event codes of the API (api/apps/notifications/kinds.py). */
export type NotificationKind =
  | "COMMENT_SUBMITTED"
  | "COMMENT_APPROVED"
  | "COMMENT_REJECTED"
  | "COMMENT_REPLY"
  | "CATEGORY_ASSIGNED"
  | "ROLE_CHANGED"
  | "PRODUCT_SUBMITTED"
  | "PRODUCT_UNPUBLISHED"
  | "PRODUCT_APPROVED"
  | "PRODUCT_REJECTED"
  | "ORDER_PLACED"
  | "ORDER_STATUS_CHANGED";

/** The API stores codes and parameters, never user-facing text (see labels.ts). */
export type Notification = {
  id: number;
  kind: NotificationKind;
  params: Record<string, unknown>;
  read_at: string | null;
  created_at: string;
};

export const PAGE_SIZE = 20; // the API default (StandardPagination)

export type NotificationsQuery = {
  page: number;
  pageSize: number;
  unreadOnly: boolean;
};
