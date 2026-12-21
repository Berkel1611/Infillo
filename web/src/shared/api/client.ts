export const API_URL =
  process.env.NEXT_PUBLIC_API_URL ?? "http://localhost:8000";
const TIMEOUT_MS = 10_000;
// A photo of up to 10 MB over a slow connection needs more than the 10 s of a normal call
const UPLOAD_TIMEOUT_MS = 60_000;
// The API refuses multipart without it: a cross-site form cannot add a custom header, and a
// script from another origin would need a CORS preflight the API does not grant
const UPLOAD_HEADER = "X-Infillo-Upload";

export type FieldError = { field: string; type: string };

export class ApiError extends Error {
  readonly status: number;
  readonly code: string;
  readonly fields: FieldError[];

  constructor(status: number, code: string, fields: FieldError[] = []) {
    super(code);
    this.status = status;
    this.code = code;
    this.fields = fields;
  }
}

async function request<T>(
  method: string,
  path: string,
  body?: unknown,
  form?: FormData,
): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`${API_URL}${path}`, {
      method,
      credentials: "include",
      signal: AbortSignal.timeout(form ? UPLOAD_TIMEOUT_MS : TIMEOUT_MS),
      headers: {
        Accept: "application/json",
        ...(body !== undefined && { "Content-Type": "application/json" }),
        // No Content-Type for a form: the browser adds it with the multipart boundary
        ...(form && { [UPLOAD_HEADER]: "1" }),
      },
      body: form ?? (body === undefined ? undefined : JSON.stringify(body)),
    });
  } catch {
    // Server unreachable or request timed out
    throw new ApiError(0, "NETWORK_ERROR");
  }

  if (!response.ok) {
    const data = await response.json().catch(() => null);
    throw new ApiError(
      response.status,
      data?.code ?? "UNKNOWN_ERROR",
      data?.fields ?? [],
    );
  }
  if (response.status === 204) {
    return undefined as T;
  }
  return (await response.json()) as T;
}

export const api = {
  get: <T>(path: string) => request<T>("GET", path),
  post: <T>(path: string, body?: unknown) => request<T>("POST", path, body),
  patch: <T>(path: string, body?: unknown) => request<T>("PATCH", path, body),
  put: <T>(path: string, body?: unknown) => request<T>("PUT", path, body),
  delete: <T = void>(path: string) => request<T>("DELETE", path),
  /** POST of a file: `multipart/form-data` with the upload header and a longer time limit. */
  upload: <T>(path: string, form: FormData) =>
    request<T>("POST", path, undefined, form),
};
