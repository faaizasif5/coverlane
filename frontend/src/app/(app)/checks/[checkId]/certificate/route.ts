import { getCertificate } from "@/lib/api/checks";
import { explain } from "@/lib/explain-problem";

const HEADERS = {
  "Cache-Control": "private, no-store",
  // The file comes from outside, so it must never be read as a web page.
  "X-Content-Type-Options": "nosniff",
};

/** Passes on the certificate, because the browser never talks to the API or to Storage. */
export async function GET(
  _request: Request,
  { params }: RouteContext<"/checks/[checkId]/certificate">,
) {
  const { checkId } = await params;
  const result = await getCertificate(checkId);
  if (result.status !== "ok") {
    const unavailable = result.status === "unavailable";
    return new Response(
      unavailable
        ? explain(result)
        : "This certificate’s file can no longer be shown.",
      { status: unavailable ? 503 : 404, headers: HEADERS },
    );
  }
  // The generated types describe binary content as a string.
  return new Response(result.data as unknown as ArrayBuffer, {
    headers: {
      ...HEADERS,
      "Content-Type": "application/pdf",
      "Content-Disposition": 'inline; filename="certificate.pdf"',
    },
  });
}
