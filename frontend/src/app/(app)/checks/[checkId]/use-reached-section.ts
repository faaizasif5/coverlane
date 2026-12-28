import { type RefObject, useEffect, useRef } from "react";

// In pixels. Choosing a field can move the page a little, which is no wish to go on.
const FAR_ENOUGH = 120;

// How long the page can go on moving after one turn of the wheel, in milliseconds.
const WHEEL_ENDS = 400;

/**
 * Tells which section a person reached by scrolling, on a screen that shows the document beside
 * the fields. Sections have the attribute "data-section".
 */
export function useReachedSection(
  form: RefObject<HTMLElement | null>,
  onReach: (section: string) => void,
) {
  const latest = useRef(onReach);
  useEffect(() => {
    latest.current = onReach;
  });

  useEffect(() => {
    const element = form.current;
    if (!element) return;
    const isLarge = matchMedia("(width >= 64rem)");
    let reached: string | undefined;
    // Where the page was when a field was chosen. Its own mark stays until the person goes on.
    let chosenAt: number | undefined;
    // At the end of the document, the wheel moves the page. The document must then stay, because
    // the person is reading it.
    let readsUntil = 0;
    let frame = 0;

    function look() {
      frame = 0;
      if (!element || !isLarge.matches) return;
      if (performance.now() < readsUntil) return;
      if (chosenAt !== undefined) {
        if (Math.abs(window.scrollY - chosenAt) < FAR_ENOUGH) return;
        chosenAt = undefined;
        reached = undefined;
      }
      // The line that counts moves down with the page. Otherwise it would never get to the last
      // sections, which cannot be scrolled further up.
      const page = document.documentElement;
      const line =
        (window.scrollY / Math.max(page.scrollHeight - page.clientHeight, 1)) *
        page.clientHeight;
      const section = [
        ...element.querySelectorAll<HTMLElement>("[data-section]"),
      ].findLast((part) => part.getBoundingClientRect().top <= line)?.dataset
        .section;
      if (section === undefined || section === reached) return;
      reached = section;
      latest.current(section);
    }
    function onScroll() {
      frame ||= requestAnimationFrame(look);
    }
    function onWheel({ target }: WheelEvent) {
      const isDocument =
        target instanceof Element && target.closest("[data-document]");
      readsUntil = isDocument ? performance.now() + WHEEL_ENDS : 0;
    }
    function onFocus() {
      // The browser may still move the page for it.
      chosenAt = window.scrollY;
      requestAnimationFrame(() => {
        chosenAt = window.scrollY;
      });
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    window.addEventListener("wheel", onWheel, { passive: true });
    element.addEventListener("focusin", onFocus);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      window.removeEventListener("wheel", onWheel);
      element.removeEventListener("focusin", onFocus);
    };
  }, [form]);
}
