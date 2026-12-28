import { type RefObject, useEffect, useRef } from "react";

// In pixels. Choosing a field can move the page a little, which is no wish to go on.
const FAR_ENOUGH = 120;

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
    let frame = 0;

    function look() {
      frame = 0;
      if (!element || !isLarge.matches) return;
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
    function onFocus() {
      // The browser may still move the page for it.
      chosenAt = window.scrollY;
      requestAnimationFrame(() => {
        chosenAt = window.scrollY;
      });
    }
    window.addEventListener("scroll", onScroll, { passive: true });
    element.addEventListener("focusin", onFocus);
    return () => {
      cancelAnimationFrame(frame);
      window.removeEventListener("scroll", onScroll);
      element.removeEventListener("focusin", onFocus);
    };
  }, [form]);
}
