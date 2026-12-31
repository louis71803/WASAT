import type { MessageItem } from "@/api/agent";
import type { IkiAvatarPackSummary } from "@/api/avatarAssets";
import type { PomodoroStatusResponse, TimelineEventItem } from "@/api/scheduler";
import { DEMO_TIMELINE_EVENT_ID, getLocalTodayYMD } from "@/stores/onboardingDemoHelpers";

export const DEMO_PROMPT =
  "剛運動完，幫我建一個每天運動 30 分鐘的習慣，再開一顆 25 分鐘專注番茄鐘！";

const DEMO_BUBBLES = [
  "太棒了！剛運動完腦袋最清醒 ✨",
  "已經幫你建好「每天運動 30 分鐘」每日習慣，順手開啟 25 分鐘專注番茄鐘，我們一起衝刺吧！",
];

export const DEMO_POMO_CARD_FRAMES = [1500, 1260, 1020] as const;
export const DEMO_POMO_AVATAR_FRAMES = [780, 540, 300, 90] as const;

export function pickDemoExpression(
  pack: IkiAvatarPackSummary | null,
  candidates: readonly string[]
): string {
  if (!pack || pack.expressions.length === 0) return candidates[candidates.length - 1] ?? "smile";
  const exprMap = new Map(pack.expressions.map((e) => [e.toLowerCase(), e]));
  for (const cand of candidates) {
    const found = exprMap.get(cand.toLowerCase());
    if (found) return found;
  }
  return candidates[candidates.length - 1] ?? "smile";
}

export function buildDemoUserMessage(): MessageItem {
  return {
    id: -9001,
    conversation_id: -9000,
    role: "user",
    content: DEMO_PROMPT,
    created_at: new Date().toISOString(),
  };
}

export function buildDemoAssistantMessage(): MessageItem {
  return {
    id: -9002,
    conversation_id: -9000,
    role: "assistant",
    content: DEMO_BUBBLES.join("\n\n"),
    bubbles: DEMO_BUBBLES,
    tool_receipts: [
      { tool: "create_habit", status: "ok", label: "已建立習慣", detail: "💪 每天運動 30 分鐘" },
      { tool: "start_pomodoro", status: "ok", label: "已啟動番茄鐘", detail: "🍅 運動後專注衝刺 · 25m" },
    ],
    created_at: new Date().toISOString(),
  };
}

export function buildDemoPomodoroFrame(
  remainingSec: number,
  startIso: string,
  completed = false
): PomodoroStatusResponse {
  const safeRem = completed ? 0 : remainingSec;
  const elapsed = 1500 - safeRem;
  return {
    session_id: -9200,
    task_title: "運動後專注衝刺",
    duration_sec: 1500,
    elapsed_sec: elapsed,
    remaining_sec: safeRem,
    progress_pct: completed ? 100 : Math.round((elapsed / 1500) * 100),
    status: completed ? "completed" : "running",
    started_at: startIso,
    ended_at: completed ? new Date().toISOString() : null,
  };
}

export function buildDemoTimelineFocusEvent(): TimelineEventItem {
  const todayYmd = getLocalTodayYMD();
  const now = new Date();
  return {
    id: DEMO_TIMELINE_EVENT_ID,
    source_type: "pomodoro",
    title: "運動後專注衝刺（示範）",
    category: "health",
    status: "done",
    start_at: `${todayYmd}T${now.toTimeString().slice(0, 5)}:00`,
    end_at: now.toISOString(),
    duration_min: 25,
  };
}
