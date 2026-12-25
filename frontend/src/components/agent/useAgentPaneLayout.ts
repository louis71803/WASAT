import { useCallback, useEffect, useState } from "react";

const LEFT_STORAGE_KEY = "wasat_agent_left_open";
const RIGHT_STORAGE_KEY = "wasat_agent_right_open";

function readPaneFlag(key: string): boolean {
  try {
    return localStorage.getItem(key) !== "false";
  } catch {
    return true;
  }
}

function writePaneFlag(key: string, open: boolean): void {
  try {
    localStorage.setItem(key, String(open));
  } catch {
    // ignore storage failures
  }
}

export function useAgentPaneLayout() {
  const [leftOpen, setLeftOpenState] = useState<boolean>(() => readPaneFlag(LEFT_STORAGE_KEY));
  const [rightOpen, setRightOpenState] = useState<boolean>(() => readPaneFlag(RIGHT_STORAGE_KEY));

  const setLeftOpen = useCallback((open: boolean) => {
    setLeftOpenState(open);
    writePaneFlag(LEFT_STORAGE_KEY, open);
  }, []);

  const setRightOpen = useCallback((open: boolean) => {
    setRightOpenState(open);
    writePaneFlag(RIGHT_STORAGE_KEY, open);
  }, []);

  const toggleLeft = useCallback(() => {
    setLeftOpenState((prev) => {
      const next = !prev;
      writePaneFlag(LEFT_STORAGE_KEY, next);
      return next;
    });
  }, []);

  const toggleRight = useCallback(() => {
    setRightOpenState((prev) => {
      const next = !prev;
      writePaneFlag(RIGHT_STORAGE_KEY, next);
      return next;
    });
  }, []);

  useEffect(() => {
    const raf = window.requestAnimationFrame(() => {
      window.dispatchEvent(new Event("resize"));
    });
    const timer = window.setTimeout(() => {
      window.dispatchEvent(new Event("resize"));
    }, 60);
    return () => {
      window.cancelAnimationFrame(raf);
      window.clearTimeout(timer);
    };
  }, [leftOpen, rightOpen]);

  return { leftOpen, rightOpen, setLeftOpen, setRightOpen, toggleLeft, toggleRight };
}
