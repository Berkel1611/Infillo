import {
  Facebook01Icon,
  Github01Icon,
  GoogleIcon,
  MicrosoftIcon,
} from "@hugeicons/core-free-icons";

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

// Hugeicons are monochrome: they follow the text color (tokens, dark theme) and are decorative,
// because the button text already names the portal
export const SOCIAL_ICONS: Record<SocialProviderId, typeof GoogleIcon> = {
  google: GoogleIcon,
  facebook: Facebook01Icon,
  github: Github01Icon,
  microsoft: MicrosoftIcon,
};

/** Where the form posts to start logging in through a portal (the API, not Next). */
export function socialStartUrl(provider: string): string {
  return `${API_URL}/accounts/${provider}/login/`;
}

/** Where the profile form posts to connect a portal to the logged-in account. */
export function socialConnectUrl(provider: string): string {
  return `${API_URL}/auth/social/${provider}/connect`;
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
