import { useEffect, useRef } from "react";

const STORAGE_EVENT_KEY = "vpms_live_data_changed";
const CHANNEL_NAME = "vpms_live_sync";

/**
 * Notify all other open VPMS tabs immediately when a mutation succeeds
 * (booking, cancellation, entry, checkout, payment, area/slot/rate/account update).
 */
export function broadcastDataChange(sourcePath: string): void {
  const payload = JSON.stringify({ path: sourcePath, ts: Date.now(), rand: Math.random() });
  try {
    if (typeof BroadcastChannel !== "undefined") {
      const ch = new BroadcastChannel(CHANNEL_NAME);
      ch.postMessage(payload);
      ch.close();
    }
  } catch {
    // Ignore unsupported BroadcastChannel environments
  }
  try {
    localStorage.setItem(STORAGE_EVENT_KEY, payload);
  } catch {
    // Ignore storage restrictions
  }
}

/**
 * Keep live operational dashboards automatically up to date:
 *  - Instant refresh when another tab in the same browser completes any mutation.
 *  - Periodic background refresh (default 5s) when the tab is visible so changes
 *    made on other devices also appear automatically.
 * Callers should pass `backgroundPoll = true` (`X-Background-Poll: 1`) inside
 * `onRefresh` so automatic refreshes never reset the 30-minute idle timeout (NFR-02).
 */
export function useLiveRefresh(onRefresh: () => void, intervalMs = 5000): void {
  const cbRef = useRef(onRefresh);
  cbRef.current = onRefresh;

  useEffect(() => {
    let debounceTimer: number | null = null;
    const triggerSoon = () => {
      if (debounceTimer !== null) {
        window.clearTimeout(debounceTimer);
      }
      debounceTimer = window.setTimeout(() => {
        debounceTimer = null;
        cbRef.current();
      }, 120);
    };

    let ch: BroadcastChannel | null = null;
    try {
      if (typeof BroadcastChannel !== "undefined") {
        ch = new BroadcastChannel(CHANNEL_NAME);
        ch.onmessage = () => triggerSoon();
      }
    } catch {
      ch = null;
    }

    const onStorage = (e: StorageEvent) => {
      if (e.key === STORAGE_EVENT_KEY) {
        triggerSoon();
      }
    };
    const onFocus = () => triggerSoon();
    const onVisibility = () => {
      if (document.visibilityState === "visible") {
        triggerSoon();
      }
    };

    window.addEventListener("storage", onStorage);
    window.addEventListener("focus", onFocus);
    document.addEventListener("visibilitychange", onVisibility);

    const pollId =
      intervalMs > 0
        ? window.setInterval(() => {
            if (document.visibilityState === "visible") {
              cbRef.current();
            }
          }, intervalMs)
        : null;

    return () => {
      if (debounceTimer !== null) window.clearTimeout(debounceTimer);
      if (pollId !== null) window.clearInterval(pollId);
      if (ch) ch.close();
      window.removeEventListener("storage", onStorage);
      window.removeEventListener("focus", onFocus);
      document.removeEventListener("visibilitychange", onVisibility);
    };
  }, [intervalMs]);
}
