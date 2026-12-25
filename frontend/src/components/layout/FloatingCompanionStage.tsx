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

const sameGeo = (a: StageGeometry | null, b: StageGeometry): boolean =>
  Boolean(
    a &&
      a.dock === b.dock &&
      Math.abs(a.left - b.left) < 0.5 &&
      Math.abs(a.top - b.top) < 0.5 &&
      Math.abs(a.width - b.width) < 0.5 &&
      Math.abs(a.height - b.height) < 0.5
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
  const rafRef = useRef<number | null>(null);
  const observedRef = useRef<Set<Element>>(new Set());

  const measure = useCallback(() => {
    const chatEl =
      activeTab === "agent" && chatStageExpanded && activePack
        ? document.querySelector<HTMLElement>('[data-avatar-anchor="chat-stage"]')
        : null;
    const chatRect = chatEl?.getBoundingClientRect();
    if (chatRect && chatRect.width >= 60 && chatRect.height >= 60) {
      setStageDockedAt("chat");
      const next: StageGeometry = {
        dock: "chat",
        left: chatRect.left,
        top: chatRect.top,
        width: chatRect.width,
        height: chatRect.height,
      };
      setGeo((prev) => (sameGeo(prev, next) ? prev : next));
      return;
    }

    const sideEl = document.querySelector<HTMLElement>('[data-avatar-anchor="sidebar-dock"]');
    const sideRect = sideEl?.getBoundingClientRect();
    setStageDockedAt("sidebar");
    if (!sideRect || sideRect.width <= 0 || sideRect.height <= 0) return;
    const next: StageGeometry = {
      dock: "sidebar",
      left: sideRect.left,
      top: sideRect.top,
      width: sideRect.width,
      height: sideRect.height,
    };
    setGeo((prev) => (sameGeo(prev, next) ? prev : next));
  }, [activeTab, activePack, chatStageExpanded, setStageDockedAt]);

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
      for (const sel of [
        '[data-avatar-anchor="sidebar-dock"]',
        '[data-avatar-anchor="chat-stage"]',
        '[data-chat-input="true"]',
        '[data-chat-card="true"]',
        "aside",
      ]) {
        const el = document.querySelector(sel);
        if (el && !observedRef.current.has(el)) {
          observedRef.current.add(el);
          ro.observe(el);
        }
      }
    };

    syncObserved();
    measure();

    const mo = new MutationObserver(() => {
      syncObserved();
      schedule();
    });
    mo.observe(document.body, { childList: true, subtree: true });
    window.addEventListener("resize", schedule, { passive: true });
    window.addEventListener("scroll", schedule, { passive: true, capture: true });

    const motionTimer = window.setTimeout(() => setEnableMotion(true), 60);
    return () => {
      window.clearTimeout(motionTimer);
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
        transform: `translate3d(${geo.left.toFixed(1)}px, ${geo.top.toFixed(1)}px, 0)`,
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
      className={`fixed z-30 rounded-full will-change-transform focus:outline-none ${
        isChat
          ? "pointer-events-auto cursor-pointer group bg-[#FAF3E8] dark:bg-[#26201C] ring-[3px] ring-[#FFFDF9] dark:ring-[#211E1B] border border-[#D97757]/35 dark:border-[#E88D6D]/35 shadow-[0_10px_28px_-6px_rgba(44,38,33,0.22)] dark:shadow-[0_10px_28px_-6px_rgba(0,0,0,0.45)]"
          : "pointer-events-none"
      }`}
    >
      <PomodoroAvatarRing
        active={pomodoro.active}
        status={pomodoro.status}
        ratio={pomodoro.ratio}
        size={Math.round(geo.width)}
        compact={!isChat}
      />
      <CompanionAvatar
        fillContainer
        size={Math.round(geo.width)}
        compact={!isChat}
        framing="avatar"
        roundedClass="rounded-full"
        alt={displayName}
      />
      {isChat && (
        <span className="pointer-events-none absolute -top-7 left-1/2 -translate-x-1/2 whitespace-nowrap rounded-full bg-[var(--wasat-surface)]/95 border border-[var(--wasat-border)] px-2.5 py-0.5 text-[10px] font-bold text-[var(--wasat-text-muted)] opacity-0 group-hover:opacity-100 transition-opacity shadow-sm">
          {hoverLabel}
        </span>
      )}
    </div>
  );
};
