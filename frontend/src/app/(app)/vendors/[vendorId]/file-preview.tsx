"use client";

import { useState } from "react";
import { Document, Page, pdfjs } from "react-pdf";

import { MAX_PAGES, PDFJS_ASSETS } from "@/lib/pdf";

// Has to be set in the file that draws the page.
pdfjs.GlobalWorkerOptions.workerSrc = new URL(
  "pdfjs-dist/build/pdf.worker.min.mjs",
  import.meta.url,
).toString();

const WIDTH = 96;

/**
 * The first page of a chosen file, before anything is uploaded. Without one that the browser can
 * draw, shows nothing, because only the API decides whether a file can be read.
 */
export default function FilePreview({
  file,
  onLooked,
}: {
  file: File;
  /** Called once it is known whether the file has a problem that the browser can see. */
  onLooked: (problem?: string) => void;
}) {
  const [pageCount, setPageCount] = useState(0);
  return (
    <Document
      file={file}
      options={PDFJS_ASSETS}
      suspense={false}
      loading={null}
      error={null}
      // Otherwise the browser would ask for the password.
      onPassword={() => {
        onLooked(
          "This file is protected with a password. Please choose one without a password.",
        );
        throw new Error("Protected with a password");
      }}
      onLoadSuccess={({ numPages }) => {
        setPageCount(numPages);
        onLooked(
          numPages > MAX_PAGES
            ? `This file has ${numPages} pages. Please choose only the certificate, with up to ${MAX_PAGES} pages.`
            : undefined,
        );
      }}
      // Also after a password, whose problem was reported first and stays.
      onLoadError={() => onLooked()}
      className="flex items-center gap-4"
    >
      <div
        role="img"
        aria-label={`First page of ${file.name}`}
        // A page can be much longer than paper.
        className="max-h-32 shrink-0 overflow-hidden rounded-sm border bg-white shadow-sm"
        style={{ width: WIDTH + 2 }}
      >
        <Page
          pageNumber={1}
          width={WIDTH}
          loading={null}
          error={null}
          renderAnnotationLayer={false}
          renderTextLayer={false}
        />
      </div>
      <div className="min-w-0 text-sm">
        <p className="font-medium break-words">{file.name}</p>
        <p className="text-muted-foreground">
          {pageCount === 1 ? "1 page" : `${pageCount} pages`}
        </p>
      </div>
    </Document>
  );
}
