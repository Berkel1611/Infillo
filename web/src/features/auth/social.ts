import { API_URL, ApiError, api } from "@/shared/api/client";
import { errorMessage } from "@/shared/api/error-messages";

export type SocialProviderId = "google" | "facebook" | "github" | "microsoft";

// The ids are the ones allauth uses in its URLs (/accounts/<id>/login/)
export const SOCIAL_PROVIDERS: readonly {
  id: SocialProviderId;
  label: string;
}[] = [
  { id: "google", label: "Google" },
  { id: "facebook", label: "Facebook" },
  { id: "github", label: "GitHub" },
  { id: "microsoft", label: "Microsoft" },
];

/** Where the form posts to start logging in through a portal (the API, not Next). */
export function socialStartUrl(provider: string): string {
  return `${API_URL}/accounts/${provider}/login/`;
}

/**
 * The `next` the API gets: the page where the whole round trip ends up. The API first turns
 * its short session into the login cookie (/auth/social/complete) and only then sends the
 * browser on to `next`.
 */
export function socialNextValue(next: string): string {
  return `/auth/social/complete?next=${encodeURIComponent(next)}`;
}

/** The token a form must send, so the API can tell it is our page and not a foreign one. */
export async function fetchCsrfToken(): Promise<string> {
  const data = await api.get<{ csrfToken: string }>("/auth/csrf");
  return data.csrfToken;
}

/** The message for ?error= on /login: known SOCIAL_* codes, a general text for anything else. */
export function socialErrorMessage(code: string | null): string | null {
  if (!code) {
    return null;
  }
  return errorMessage(new ApiError(0, code.startsWith("SOCIAL_") ? code : ""));
}
