export const COMMENT_MAX_LENGTH = 2000; // same as the API (BODY_MAX_LENGTH)

export type CommentStatus = "pending" | "published" | "rejected";

export type CommentAuthor = { id: number; username: string };

/** The API's CommentSerializer: a comment with its visible replies (up to 3 levels). */
export type Comment = {
  id: number;
  body: string;
  status: CommentStatus;
  depth: number;
  parent_id: number | null;
  /** null: the account was deleted, the comment stays */
  author: CommentAuthor | null;
  can_reply: boolean;
  replies: Comment[];
  /** only for rejected comments */
  rejection_reason: string | null;
  created_at: string;
};

export const REJECTION_REASON_MAX_LENGTH = 300; // same as the API (REASON_MAX_LENGTH)

/** The API's PendingCommentSerializer: a row of the moderator's list. */
export type PendingComment = {
  id: number;
  body: string;
  created_at: string;
  author: CommentAuthor | null;
  product: { id: number; name: string };
};

export type CommentInput = {
  body: string;
  parent_id?: number | null;
};
