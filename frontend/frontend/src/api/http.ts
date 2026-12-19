import { ApiError } from "./errors";

const base = (import.meta.env.VITE_API_BASE_URL ?? "").replace(/\/$/, "");
let csrfToken = "";
export function setCsrfToken(value: string) {
  csrfToken = value;
}

export async function request<T>(
  path: string,
  options: RequestInit = {},
  allowEmpty = false,
): Promise<T> {
  const headers = new Headers(options.headers);
  if (
    options.method &&
    !["GET", "HEAD", "OPTIONS"].includes(options.method.toUpperCase())
  ) {
    headers.set("X-CSRF-Token", csrfToken);
  }
  let response: Response;
  try {
    response = await fetch(`${base}${path}`, {
      ...options,
      headers,
      credentials: "include",
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      "The assessment service could not be reached. Check that the backend is running.",
    );
  }
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    if (response.status === 401 && !path.startsWith("/api/auth/"))
      window.dispatchEvent(new Event("touchstone:session-expired"));
    const detail =
      body && typeof body === "object" && "detail" in body ? body.detail : null;
    throw new ApiError(
      typeof detail === "string"
        ? detail
        : `The service returned an error (${response.status}).`,
      response.status,
    );
  }
  if (allowEmpty && response.status === 204) return undefined as T;
  if (body === null)
    throw new ApiError("The service returned an unreadable response.");
  return body as T;
}

export function jsonBody(value: unknown): RequestInit {
  return {
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(value),
  };
}
