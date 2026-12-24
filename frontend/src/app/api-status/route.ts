import { isApiAvailable } from "@/lib/api/health";

/** Asking also wakes the API, which sleeps when nobody uses it (ADR 6). */
export async function GET() {
  return Response.json(
    { available: await isApiAvailable() },
    { headers: { "Cache-Control": "no-store" } },
  );
}
