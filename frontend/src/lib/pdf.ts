/** What our reader accepts. */
export const MAX_PAGES = 5;

/**
 * Image decoders, fonts and color profiles that some files need. Without them, PDF.js leaves out
 * what it cannot draw. scripts/copy-pdfjs-assets.mjs puts them there.
 */
export const PDFJS_ASSETS = {
  wasmUrl: "/pdfjs/wasm/",
  iccUrl: "/pdfjs/iccs/",
  cMapUrl: "/pdfjs/cmaps/",
  standardFontDataUrl: "/pdfjs/standard_fonts/",
};
