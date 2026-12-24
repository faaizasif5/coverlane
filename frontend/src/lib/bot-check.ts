"use client";

// Some firewalls never answer. The check itself has no limit, because a person may be solving it.
const LOAD_TIMEOUT_MS = 15_000;
const SCRIPT_URL =
  "https://challenges.cloudflare.com/turnstile/v0/api.js?render=explicit";
// Cloudflare's wide layout does not fit into less.
const WIDE_LAYOUT_PX = 300;

interface Turnstile {
  render(container: HTMLElement, options: Record<string, unknown>): string;
  remove(widgetId: string): void;
}

declare global {
  interface Window {
    turnstile?: Turnstile;
  }
}

/**
 * Asks Cloudflare Turnstile whether the visitor is a person. Returns a token that Supabase
 * accepts once, or null without an answer. Shows something only if the visitor has to act.
 */
export async function passBotCheck(
  siteKey: string,
  container: HTMLElement,
): Promise<string | null> {
  const turnstile = await loadTurnstile();
  if (!turnstile) return null;

  // Measures the parent, because the empty container is hidden.
  const width = container.parentElement?.clientWidth ?? 0;
  let widgetId: string | undefined;
  try {
    return await new Promise<string | null>((resolve) => {
      widgetId = turnstile.render(container, {
        sitekey: siteKey,
        action: "demo",
        appearance: "interaction-only",
        size: width < WIDE_LAYOUT_PX ? "compact" : "flexible",
        theme: "light",
        retry: "never",
        "response-field": false,
        callback: resolve,
        "error-callback": () => {
          resolve(null);
          return true;
        },
        "unsupported-callback": () => resolve(null),
      });
    });
  } catch {
    // It throws if the site key is wrong.
    return null;
  } finally {
    if (widgetId) turnstile.remove(widgetId);
  }
}

function loadTurnstile(): Promise<Turnstile | undefined> {
  if (window.turnstile) return Promise.resolve(window.turnstile);
  return new Promise((resolve) => {
    const script = document.createElement("script");
    script.src = SCRIPT_URL;
    const giveUp = () => {
      // Lets the next attempt load it again.
      script.remove();
      resolve(undefined);
    };
    const timer = setTimeout(giveUp, LOAD_TIMEOUT_MS);
    script.onload = () => {
      clearTimeout(timer);
      resolve(window.turnstile);
    };
    script.onerror = () => {
      clearTimeout(timer);
      giveUp();
    };
    document.head.append(script);
  });
}
