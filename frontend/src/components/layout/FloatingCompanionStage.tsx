import React, { useCallback, useEffect, useRef, useState } from "react";
import type { NavTab } from "@/components/layout/Sidebar";
import { CompanionAvatar } from "@/components/common/CompanionAvatar";
import { PomodoroAvatarRing } from "@/components/common/PomodoroAvatarRing";
import { usePrefersReducedMotion } from "@/components/common/useAvatarMotion";
import { formatPomodoroClock, useActivePomodoro } from "@/hooks/useActivePomodoro";
import { useAppStore } from "@/stores/useAppStore";
import { useAvatarStore } from "@/stores/useAvatarStore";

interface Props {
  activeTab: NavTab;
}

interface StageGeometry {
  dock: "sidebar" | "chat";
  left: number;
  top: number;
  width: number;
  height: number;
}

const ANCHOR_SELECTORS = [
  '[data-avatar-anchor="sidebar-dock"]',
  '[data-avatar-anchor="diary-stage"]',
  '[data-avatar-anchor="chat-stage"]',
  '[data-diary-card="true"]',
  '[data-chat-input="true"]',
  '[data-chat-card="true"]',
  "aside",
] as const;

const sameGeo = (a: StageGeometry | null, b: StageGeometry): boolean =>
  Boolean(
    a &&
      a.dock === b.dock &&
      a.left === b.left &&
      a.top === b.top &&
      a.width === b.width &&
      a.height === b.height
  );

export const FloatingCompanionStage: React.FC<Props> = ({ activeTab }) => {
  const botName = useAppStore((s) => s.botName);
  const activePack = useAvatarStore((s) => s.activePack);
  const chatStageExpanded = useAvatarStore((s) => s.chatStageExpanded);
  const setStageDockedAt = useAvatarStore((s) => s.setStageDockedAt);
  const pokeAvatar = useAvatarStore((s) => s.pokeAvatar);
  const reducedMotion = usePrefersReducedMotion();
  const pomodoro = useActivePomodoro();

  const [geo, setGeo] = useState<StageGeometry | null>(null);
  const [enableMotion, setEnableMotion] = useState(false);
  const [isTransitioning, setIsTransitioning] = useState(false);
  const rafRef = useRef<number | null>(null);
  const settleTimerRef = useRef<number | null>(null);
  const observedRef = useRef<Set<Element>>(new Set());

  const applyMeasuredGeo = useCallback((next: StageGeometry) => {
    setGeo((prev) => {
      if (sameGeo(prev, next)) return prev;
      if (
        prev &&
        (prev.dock !== next.dock ||
          Math.abs(prev.left - next.left) >= 2 ||
          Math.abs(prev.top - next.top) >= 2)
      ) {
        setIsTransitioning(true);
        if (settleTimerRef.current !== null) window.clearTimeout(settleTimerRef.current);
        settleTimerRef.current = window.setTimeout(() => {
          settleTimerRef.current = null;
          setIsTransitioning(false);
        }, 460);
      }
      return next;
    });
  }, []);

  const measure = useCallback(() => {
    const stageEl =
      activeTab === "agent" && chatStageExpanded && activePack
        ? document.querySelector<HTMLElement>('[data-avatar-anchor="diary-stage"]') ??
          document.querySelector<HTMLElement>('[data-avatar-anchor="chat-stage"]')
        : null;
    const stageRect = stageEl?.getBoundingClientRect();
    if (stageRect && stageRect.width >= 60 && stageRect.height >= 60) {
      setStageDockedAt("chat");
      applyMeasuredGeo({
        dock: "chat",
        left: Math.round(stageRect.left),
        top: Math.round(stageRect.top),
        width: Math.round(stageRect.width),
        height: Math.round(stageRect.height),
      });
      return;
    }

    const sideEl = document.querySelector<HTMLElement>('[data-avatar-anchor="sidebar-dock"]');
    const sideRect = sideEl?.getBoundingClientRect();
    setStageDockedAt("sidebar");
    if (!sideRect || sideRect.width <= 0 || sideRect.height <= 0) return;
    applyMeasuredGeo({
      dock: "sidebar",
      left: Math.round(sideRect.left),
      top: Math.round(sideRect.top),
      width: Math.round(sideRect.width),
      height: Math.round(sideRect.height),
    });
  }, [activeTab, activePack, applyMeasuredGeo, chatStageExpanded, setStageDockedAt]);

  useEffect(() => {
    const schedule = () => {
      if (rafRef.current !== null) return;
      rafRef.current = window.requestAnimationFrame(() => {
        rafRef.current = null;
        measure();
      });
    };

    const ro = new ResizeObserver(schedule);
    const syncObserved = () => {
      for (const el of Array.from(observedRef.current)) {
        if (!el.isConnected) {
          ro.unobserve(el);
          observedRef.current.delete(el);
        }
      }
      for (const sel of ANCHOR_SELECTORS) {
        const el = document.querySelector(sel);
        if (el && !observedRef.current.has(el)) {
          observedRef.current.add(el);
          ro.observe(el);
        }
      }
    };

    syncObserved();
    measure();
    const postLayoutRaf = window.requestAnimationFrame(() => {
      syncObserved();
      measure();
    });

    const mainEl = document.querySelector("main");
    const agentWorkspaceEl = document.querySelector('[data-agent-workspace="true"]');
    const chatCardEl = document.querySelector('[data-chat-card="true"]');
    const diaryCardEl = document.querySelector('[data-diary-card="true"]');
    const mo = new MutationObserver(() => {
      syncObserved();
      schedule();
    });
    if (mainEl) mo.observe(mainEl, { childList: true });
    if (agentWorkspaceEl) mo.observe(agentWorkspaceEl, { childList: true, subtree: true });
    if (chatCardEl) mo.observe(chatCardEl, { childList: true });
    if (diaryCardEl) mo.observe(diaryCardEl, { childList: true });

    window.addEventListener("resize", schedule, { passive: true });
    window.addEventListener("scroll", schedule, { passive: true, capture: true });

    const motionTimer = window.setTimeout(() => setEnableMotion(true), 60);
    return () => {
      window.clearTimeout(motionTimer);
      window.cancelAnimationFrame(postLayoutRaf);
      if (rafRef.current !== null) {
        window.cancelAnimationFrame(rafRef.current);
        rafRef.current = null;
      }
      mo.disconnect();
      ro.disconnect();
      observedRef.current.clear();
      window.removeEventListener("resize", schedule);
      window.removeEventListener("scroll", schedule, true);
    };
  }, [measure]);

  useEffect(
    () => () => {
      if (settleTimerRef.current !== null) window.clearTimeout(settleTimerRef.current);
    },
    []
  );

  if (!geo) return null;

  const isChat = geo.dock === "chat";
  const displayName = botName.trim() || "生活助理";
  const ease = "420ms cubic-bezier(0.22, 1, 0.36, 1)";
  const transition =
    enableMotion && !reducedMotion
      ? `transform ${ease}, width ${ease}, height ${ease}, box-shadow ${ease}`
      : "none";

  const clock = formatPomodoroClock(pomodoro.remainingSec);
  const shortTask =
    pomodoro.taskTitle.length > 10
      ? `${pomodoro.taskTitle.slice(0, 10)}…`
      : pomodoro.taskTitle;
  const hoverLabel = pomodoro.active
    ? pomodoro.status === "paused"
      ? `⏸ ${clock} · 已暫停`
      : `🍅 ${clock}${shortTask ? ` · ${shortTask}` : ""}`
    : "輕點互動";

  return (
    <div
      style={{
        left: 0,
        top: 0,
        width: geo.width,
        height: geo.height,
        borderRadius: 9999,
        transform: `translate3d(${geo.left}px, ${geo.top}px, 0)`,
        willChange: isTransitioning ? "transform, width, height" : "auto",
        transition,
      }}
      onClick={isChat ? pokeAvatar : undefined}
      role={isChat ? "button" : undefined}
      tabIndex={isChat ? 0 : undefined}
      onKeyDown={
        isChat
          ? (e) => {
              if (e.key === "Enter" || e.key === " ") {
                e.preventDefault();
                pokeAvatar();
              }
            }
          : undefined
      }
      aria-label={isChat ? `輕點與${displayName}互動` : undefined}
      className={`fixed rounded-full focus:outline-none ${
        isChat
          ? "z-[35] pointer-events-auto cursor-pointer group bg-[#FAF3E8] dark:bg-[#26201C] ring-[3px] ring-[#FFFDF9] dark:ring-[#211E1B] border border-[#D97757]/35 dark:border-[#E88D6D]/35 shadow-[0_10px_28px_-6px_rgba(44,38,33,0.22)] dark:shadow-[0_10px_28px_-6px_rgba(0,0,0,0.45)]"
          : "z-20 pointer-events-none"
      }`}
    >
      <PomodoroAvatarRing
        active={pomodoro.active}
        status={pomodoro.status}
        ratio={pomodoro.ratio}
        size={geo.width}
        compact={!isChat}
      />
      <CompanionAvatar
        fillContainer
        size={geo.width}
        compact={!isChat}
        framing="avatar"
        roundedClass="rounded-full"
        alt={displayName}
      />
      {isChat && (
        <div className="pointer-events-none absolute -top-7 -inset-x-20 flex justify-center">
          <span className="whitespace-nowrap rounded-full bg-[var(--wasat-surface)] border border-[var(--wasat-border)] px-2.5 py-0.5 text-[10px] font-bold text-[var(--wasat-text-muted)] opacity-0 group-hover:opacity-100 transition-opacity shadow-sm">
            {hoverLabel}
          </span>
        </div>
      )}
    </div>
  );
};
