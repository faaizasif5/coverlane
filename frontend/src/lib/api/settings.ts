import "server-only";

export const TIMEOUT_MS = 5_000;

export function apiUrl(): string {
  const url = process.env.API_URL;
  if (!url) {
    throw new Error("API_URL is not set");
  }
  return url;
}
