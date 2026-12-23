import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckStatus } from "@/components/check-status";
import { LocalTime } from "@/components/local-time";
import { Loading, Notice } from "@/components/notice";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { SampleNote } from "@/components/sample-note";
import { getCheck, type Review } from "@/lib/api/checks";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";
import { explainFailure } from "@/lib/failure-reasons";

import { CheckProblem } from "./check-problem";
import { CertificatePanel } from "./certificate-panel";
import { ConfirmedFields } from "./confirmed-fields";
import { DecidedEmail } from "./decided-email";
import { EmailForm } from "./email-form";
import { HighlightProvider } from "./evidence";
import { FieldsForm } from "./fields-form";
import { Findings } from "./findings";

export const metadata: Metadata = { title: `Check | ${brand.name}` };

export default function CheckPage({ params }: PageProps<"/checks/[checkId]">) {
  return (
    // The layout gives this page more room.
    <div data-wide>
      <Suspense fallback={<Loading />}>
        <Check params={params} />
      </Suspense>
    </div>
  );
}

async function Check({
  params,
}: Pick<PageProps<"/checks/[checkId]">, "params">) {
  const { checkId } = await params;
  const result = await getCheck(checkId);
  if (result.status !== "ok") return <CheckProblem problem={result} />;

  const review = result.data;
  return (
    <div className="space-y-6">
      <div className="space-y-4">
        <Link
          href={`/vendors/${review.vendor.id}`}
          className="text-sm break-words text-primary underline-offset-4 hover:underline"
        >
          {review.vendor.name}
        </Link>
        <div className="flex flex-wrap items-start justify-between gap-3">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">
              Coverage on {formatDate(review.as_of)}
            </h1>
            <LocalTime
              label={review.sample ? "Started" : "Uploaded"}
              value={review.created_at}
            />
            {review.sample && <SampleNote />}
            <Link
              href={`/checks/${review.id}/run`}
              className="text-sm text-primary underline-offset-4 hover:underline"
            >
              {review.can_break
                ? "See each step, or break it"
                : "See each step"}
            </Link>
          </div>
          <div role="status">
            <CheckStatus status={review.status} />
          </div>
        </div>
      </div>
      <HighlightProvider fields={review.fields}>
        <div className="grid items-start gap-8 lg:grid-cols-2">
          <CertificatePanel checkId={review.id} />
          <div className="min-w-0 space-y-8">
            <Work review={review} />
          </div>
        </div>
      </HighlightProvider>
    </div>
  );
}

/** What there is to do now, and what has been done. */
function Work({ review }: { review: Review }) {
  const { id, status, fields, findings, email } = review;
  const isBroken = review.fault !== null;
  if (status === "awaiting_confirmation") {
    return <FieldsForm checkId={id} fields={fields} isBroken={isBroken} />;
  }
  return (
    <>
      {status === "queued" && (
        <Notice title={progress(review)}>
          This page updates by itself.
          <RefreshWhileChecking />
        </Notice>
      )}
      {status === "failed" && (
        <Notice title="This check failed">
          <p>{explainFailure(review)}</p>
          {review.can_retry && (
            <div className="mt-3">
              <RetryButton checkId={id} />
            </div>
          )}
        </Notice>
      )}
      {findings.length > 0 && <Findings findings={findings} />}
      {email &&
        (status === "awaiting_approval" ? (
          <EmailForm
            key={email.id}
            checkId={id}
            email={email}
            isBroken={isBroken}
          />
        ) : (
          email.decision && (
            <DecidedEmail email={email} hasFailed={status === "failed"} />
          )
        ))}
      {review.confirmed_at && <ConfirmedFields fields={fields} />}
    </>
  );
}

function progress({ confirmed_at, findings, email }: Review): string {
  if (email?.decision) return "Finishing…";
  if (findings.some(({ outcome }) => outcome === "issue")) {
    return "Writing an email to the vendor…";
  }
  return confirmed_at
    ? "Comparing with your requirements…"
    : "Reading the certificate…";
}
