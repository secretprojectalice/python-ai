import createClient from "openapi-fetch";
import type { components, paths } from "./schema";

/** Typed client generated from the backend's OpenAPI contract (`pnpm gen:api`). */
export const api = createClient<paths>({ baseUrl: "" });

export type Schemas = components["schemas"];

export class ApiError extends Error {
  constructor(
    message: string,
    readonly status: number,
  ) {
    super(message);
  }
}

/** Turns an openapi-fetch result into data, or throws ApiError with the backend's `detail`. */
export function unwrap<T>(result: { data?: T; error?: unknown; response: Response }): T {
  if (result.error !== undefined || !result.response.ok) {
    throw new ApiError(errorMessage(result.error), result.response.status);
  }
  return result.data as T;
}

function errorMessage(error: unknown): string {
  const detail = (error as { detail?: unknown } | undefined)?.detail;
  if (typeof detail === "string") return detail;
  if (Array.isArray(detail)) return detail.map((d: { msg?: string }) => d.msg ?? "Invalid").join("; ");
  return "Something went wrong.";
}
