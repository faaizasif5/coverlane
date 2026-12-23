import { watchRun } from "@/lib/api/checks";

/** Passes on the live steps of a run, because the browser never talks to the API. */
export async function GET(
  request: Request,
  { params }: RouteContext<"/checks/[checkId]/run/events">,
) {
  const { checkId } = await params;
  const events = await watchRun(checkId, request.signal);
  // Without a stream, the page refreshes itself instead.
  if (!events) return new Response(null, { status: 503 });
  return new Response(events, {
    headers: {
      "Content-Type": "text/event-stream",
      // Compressing or storing it would hold back the steps.
      "Cache-Control": "private, no-store, no-transform",
    },
  });
}
