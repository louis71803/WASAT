import { useEffect, useRef } from "react";
import { presenceApi } from "@/api/presence";
import { useAvatarStore } from "@/stores/useAvatarStore";

/**
 * Tracks browser pointer/keyboard activity to drive 2.5D avatar idle sleep stages
 * and sends periodic presence heartbeats when the break/presence engine is enabled.
 */
export function useBrowserPresenceHeartbeat(): void {
  const lastActivityRef = useRef<number>(Date.now());

  useEffect(() => {
    const touch = () => {
      lastActivityRef.current = Date.now();
      useAvatarStore.getState().setIdleStage("awake");
    };
    window.addEventListener("pointermove", touch, { passive: true });
    window.addEventListener("keydown", touch, { passive: true });
    window.addEventListener("click", touch, { passive: true });

    const checkIdleSleep = () => {
      const idleMin = (Date.now() - lastActivityRef.current) / 60000;
      const setIdle = useAvatarStore.getState().setIdleStage;
      if (idleMin >= 15) setIdle("sleepy_doze");
      else if (idleMin >= 10) setIdle("sleepy_yawn");
      else if (idleMin >= 5) setIdle("sleepy");
      else setIdle("awake");
    };

    const pingBrowserPresence = async () => {
      try {
        const status = await presenceApi.getStatus();
        if (!status.config.break_engine_enabled && !status.config.presence_host_enabled) return;
        const idleSec = Math.max(0, Math.floor((Date.now() - lastActivityRef.current) / 1000));
        await presenceApi.sendHeartbeat({
          device_id: "web-browser",
          os_type: "browser",
          idle_sec: idleSec,
          is_fullscreen: Boolean(document.fullscreenElement),
          source: "browser",
        });
      } catch {
        // ignore transient network failure
      }
    };

    const initialHbTimer = window.setTimeout(() => {
      void pingBrowserPresence();
    }, 1500);
    const sleepTimer = window.setInterval(checkIdleSleep, 15000);
    const hbTimer = window.setInterval(() => {
      void pingBrowserPresence();
    }, 25000);

    return () => {
      window.clearTimeout(initialHbTimer);
      window.clearInterval(sleepTimer);
      window.clearInterval(hbTimer);
      window.removeEventListener("pointermove", touch);
      window.removeEventListener("keydown", touch);
      window.removeEventListener("click", touch);
    };
  }, []);
}
