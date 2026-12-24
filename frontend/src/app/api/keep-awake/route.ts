import { createHash, timingSafeEqual } from "node:crypto";

import { isApiAvailable } from "@/lib/api/health";

// In seconds. Waking took up to a minute when we measured it (ADR 6).
export const maxDuration = 240;

const GIVE_UP_AFTER_MS = 200_000;
const INTERVAL_MS = 3_000;

/**
 * The host calls it once a day (ADR 23). The API's answer needs the database, and Supabase pauses
 * a project that nobody uses for a week.
 */
export async function GET(request: Request) {
  if (!isFromHost(request.headers.get("authorization"))) {
    return new Response(null, { status: 401 });
  }
  const giveUpAt = Date.now() + GIVE_UP_AFTER_MS;
  while (!(await isApiAvailable())) {
    if (Date.now() >= giveUpAt) {
      // Shows up as failed in the host's list of daily calls.
      return Response.json({ available: false }, { status: 503 });
    }
    await new Promise((resolve) => setTimeout(resolve, INTERVAL_MS));
  }
  return Response.json({ available: true });
}

function isFromHost(authorization: string | null): boolean {
  const secret = process.env.CRON_SECRET;
  if (!secret || !authorization) return false;
  return timingSafeEqual(hash(authorization), hash(`Bearer ${secret}`));
}

/** Makes both sides equally long, which the comparison needs. */
function hash(text: string): Buffer {
  return createHash("sha256").update(text).digest();
}
