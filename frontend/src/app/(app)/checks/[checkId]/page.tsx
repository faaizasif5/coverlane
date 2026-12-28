import type { Metadata } from "next";
import Link from "next/link";
import { Suspense } from "react";

import { CheckStatus } from "@/components/check-status";
import { LocalTime } from "@/components/local-time";
import { LoadProblem } from "@/components/load-problem";
import { Notice } from "@/components/notice";
import { ALL_VENDORS, Page } from "@/components/page";
import { RefreshWhileChecking } from "@/components/refresh-while-checking";
import { RetryButton } from "@/components/retry-button";
import { SampleNote } from "@/components/sample-note";
import { Button } from "@/components/ui/button";
import { getCheck, type Review } from "@/lib/api/checks";
import { getOrganization } from "@/lib/api/organization";
import { brand } from "@/lib/brand";
import { formatDate } from "@/lib/dates";
import { explainFailure } from "@/lib/failure-reasons";

import { CheckProblem } from "./check-problem";
import { CertificatePanel } from "./certificate-panel";
import { ConfirmedFields } from "./confirmed-fields";
import { DecidedEmail } from "./decided-email";
import { type Delivery, deliveryOf } from "./delivery";
import { EmailForm } from "./email-form";
import { HighlightProvider } from "./evidence";
import { FieldsForm } from "./fields-form";
import { Findings } from "./findings";
import { ForgetSent } from "./forget-sent";
import { NextCheck } from "./next-check";
import { PolicyDates } from "./policy-dates";
import { Workspace } from "./workspace";

export const metadata: Metadata = { title: `Check | ${brand.name}` };

export default async function CheckPage({
  params,
}: PageProps<"/checks/[checkId]">) {
  const { checkId } = await params;
  const [result, organization] = await Promise.all([
    getCheck(checkId),
    getOrganization(),
  ]);
  if (result.status !== "ok") {
    return (
      <Page isWide>
        <CheckProblem problem={result} />
      </Page>
    );
  }

  if (organization.status !== "ok") {
    return (
      <Page isWide>
        <LoadProblem />
      </Page>
    );
  }

  const review = result.data;
  return (
    <Page
      isWide
      crumbs={[
        ALL_VENDORS,
        { label: review.vendor.name, href: `/vendors/${review.vendor.id}` },
      ]}
      title={`Coverage on ${formatDate(review.as_of)}`}
      description={
        <>
          <LocalTime
            label={review.sample ? "Started" : "Uploaded"}
            value={review.created_at}
          />
          {review.sample && <SampleNote />}
        </>
      }
      actions={
        <>
          <div role="status">
            <CheckStatus status={review.status} />
          </div>
          <Button variant="outline" size="sm" asChild>
            <Link href={`/checks/${review.id}/run`}>
              {review.can_break
                ? "See each step, or break it"
                : "See each step"}
            </Link>
          </Button>
        </>
      }
    >
      <ForgetSent checkId={review.id} status={review.status} />
      <HighlightProvider
        fields={review.fields}
        // An API from before ADR 32 has no such list.
        remarks={review.remarks?.places ?? []}
      >
        <Workspace
          certificate={<CertificatePanel checkId={review.id} />}
          workLabel={
            review.status === "awaiting_confirmation" ? "Fields" : "Result"
          }
        >
          <div className="space-y-6">
            <Work
              review={review}
              delivery={deliveryOf(organization.data, review)}
            />
          </div>
        </Workspace>
      </HighlightProvider>
    </Page>
  );
}

/** What there is to do now, and what has been done. */
function Work({ review, delivery }: { review: Review; delivery: Delivery }) {
  const { id, status, fields, remarks, findings, email } = review;
  const isBroken = review.fault !== null;
  if (status === "awaiting_confirmation") {
    return (
      <FieldsForm
        checkId={id}
        fields={fields}
        remarks={remarks ?? null}
        isBroken={isBroken}
      />
    );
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
      {review.confirmed_at && (
        <PolicyDates fields={fields} day={review.as_of} />
      )}
      {email &&
        (status === "awaiting_approval" ? (
          <EmailForm
            key={email.id}
            checkId={id}
            email={email}
            isBroken={isBroken}
            delivery={delivery}
          />
        ) : (
          email.decision && (
            <DecidedEmail
              email={email}
              hasFailed={status === "failed"}
              delivery={delivery}
            />
          )
        ))}
      {review.confirmed_at && <ConfirmedFields fields={fields} />}
      {status === "completed" && (
        <Suspense>
          <NextCheck vendorId={review.vendor.id} />
        </Suspense>
      )}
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
