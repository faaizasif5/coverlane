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
import {
  type Email,
  getCheck,
  getRun,
  type Review,
  type Run,
} from "@/lib/api/checks";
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
import { LiveSteps } from "./live-steps";
import { NextCheck } from "./next-check";
import { OptionalEmail } from "./optional-email";
import { PolicyDates } from "./policy-dates";
import { Stages } from "./stages";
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
  const run = review.status === "queued" ? await getRun(checkId) : null;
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
      <Stages review={review} />
      <HighlightProvider
        fields={review.fields}
        // An API from before ADR 32 has no such list.
        remarks={review.remarks?.places ?? []}
      >
        <Workspace
          certificate={<CertificatePanel checkId={review.id} />}
          workLabel={WORK_LABELS[review.status]}
        >
          <div className="space-y-6">
            <Work
              review={review}
              run={run?.status === "ok" ? run.data : null}
              delivery={deliveryOf(organization.data, review)}
            />
          </div>
        </Workspace>
      </HighlightProvider>
    </Page>
  );
}

/** What a phone calls the part beside the document. */
const WORK_LABELS: Record<Review["status"], string> = {
  queued: "Steps",
  awaiting_confirmation: "Fields",
  awaiting_approval: "Result",
  completed: "Result",
  failed: "Result",
};

/** What there is to do now, and what has been done. */
function Work({
  review,
  run,
  delivery,
}: {
  review: Review;
  /** Only while the agent works. */
  run: Run | null;
  delivery: Delivery;
}) {
  const { id, status, fields, remarks, findings, email } = review;
  const isBroken = review.fault !== null;
  if (status === "awaiting_confirmation") {
    return (
      <FieldsForm
        checkId={id}
        fields={fields}
        remarks={remarks ?? null}
        // An API from before v0.11.1 does not say so.
        isWithoutPicture={review.read_without_picture ?? false}
        isBroken={isBroken}
      />
    );
  }
  return (
    <>
      {status === "queued" &&
        (run ? (
          <LiveSteps
            key={id}
            loaded={run}
            isGuest={delivery === "test_inbox"}
          />
        ) : (
          <Notice title="Working on this check">
            This page updates by itself.
            <RefreshWhileChecking />
          </Notice>
        ))}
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
          <WrittenEmail review={review} email={email} delivery={delivery} />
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

/** The email while no decision is needed: already decided on, or no step of this check. */
function WrittenEmail({
  review: { id, status },
  email,
  delivery,
}: {
  review: Review;
  email: Email;
  delivery: Delivery;
}) {
  if (email.decision || (delivery === "sample" && status !== "queued")) {
    return (
      <DecidedEmail
        email={email}
        hasFailed={status === "failed"}
        delivery={delivery}
      />
    );
  }
  // A demo decides on it later, and a check that still works can be about to finish.
  return delivery === "by_person" && status !== "queued" ? (
    <OptionalEmail key={email.id} checkId={id} email={email} />
  ) : null;
}
