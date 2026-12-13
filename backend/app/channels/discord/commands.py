"""Zero-token Discord Slash Commands (/summary, /habit, /today, /pomo, /new) with allowlist guard."""

import importlib
from typing import Any, Literal

import aiosqlite

from app.channels.discord.config import get_discord_runtime_config, is_user_allowed
from app.channels.discord.views import (
    build_help_embed,
    build_summary_embed,
    build_today_embed,
)
from app.core.database import get_db_connection
from app.finance.client import FireflyUnavailableError
from app.finance.service import get_finance_summary
from app.habits.schemas import HabitLogCreate
from app.habits.service import get_user_local_today, list_habits, log_habit_checkin
from app.scheduler.pomodoro import pomodoro_manager
from app.scheduler.service import list_schedule_items


def _load_discord() -> Any:
    """Lazy-load discord module on demand."""
    return importlib.import_module("discord")


async def check_interaction_allowed(interaction: Any) -> bool:
    """Verify interaction.user.id against the configured Discord allowlist; reply ephemeral if denied."""
    async with get_db_connection() as db:
        cfg = await get_discord_runtime_config(db)
    user_id = getattr(getattr(interaction, "user", None), "id", 0)
    if not is_user_allowed(user_id, cfg.allowed_user_id):
        await interaction.response.send_message(
            "⛔ 您不在授權白名單（Allowed User ID）內，無法執行此指令。",
            ephemeral=True,
        )
        return False
    return True


async def execute_summary_command(
    db: aiosqlite.Connection,
    range_type: Literal["today", "month"] = "month",
    currency: str | None = None,
) -> tuple[str | None, Any | None]:
    """Execute /summary logic directly against finance service without calling LLM."""
    try:
        summary = await get_finance_summary(db, range_type=range_type, currency=currency)
        return None, build_summary_embed(summary)
    except FireflyUnavailableError as exc:
        return f"⚠️ Firefly III 目前無法連線或尚未設定：{exc.message}", None


async def execute_habit_command(
    db: aiosqlite.Connection,
    habit_name: str | None = None,
    count: int = 1,
) -> str:
    """Execute /habit list or fuzzy check-in directly against habits service."""
    habits = await list_habits(db, include_archived=False)
    if not habits:
        return "🌱 目前尚未建立任何追蹤習慣，請先至網頁端「習慣追蹤」頁面新增。"

    query = (habit_name or "").strip()
    if not query:
        lines = ["🌱 **今日與本週習慣進度：**"]
        for h in habits:
            if h.frequency_type == "weekly":
                target_wk = h.target_per_week or 1
                done_mark = "✅" if h.week_count >= target_wk else "⏳"
                lines.append(
                    f"{done_mark} {h.icon} **{h.name}**：`本週 {h.week_count}/{target_wk} 天`（🔥 連續 {h.current_streak} 週）"
                )
            else:
                done_mark = "✅" if h.today_count >= h.target_per_day else "⏳"
                lines.append(
                    f"{done_mark} {h.icon} **{h.name}**：`{h.today_count}/{h.target_per_day} {h.unit}`（🔥 連續 {h.current_streak} 天）"
                )
        return "\n".join(lines)

    q_lower = query.lower()
    matched = next((h for h in habits if h.name.lower() == q_lower), None)
    if matched is None:
        matched = next((h for h in habits if q_lower in h.name.lower()), None)

    if matched is None:
        available = "、".join(h.name for h in habits)
        return f"⚠️ 找不到符合「{query}」的習慣。目前可用習慣：{available}"

    logged = await log_habit_checkin(
        db,
        matched.id,
        HabitLogCreate(count=max(1, count), note="Discord /habit 快捷打卡"),
    )
    assert logged is not None
    return (
        f"✅ 已完成 **{matched.icon} {logged.habit_name}** 打卡 `+{logged.count} {matched.unit}`！\n"
        f"📊 今日進度：`{logged.today_total}/{logged.target_per_day} {matched.unit}` ｜ 🔥 連續天數：**{logged.current_streak} 天**"
    )


async def execute_today_command(db: aiosqlite.Connection) -> Any:
    """Execute /today overview combining today's schedules/todos and pending habits."""
    today = await get_user_local_today(db)
    today_iso = today.isoformat()
    all_items = await list_schedule_items(db, within_days=30)
    today_items = [
        item
        for item in all_items
        if item.status != "cancelled"
        and (
            (item.start_at and item.start_at.startswith(today_iso))
            or (item.remind_at and item.remind_at.startswith(today_iso))
            or (item.kind == "todo" and item.status == "pending")
        )
    ]
    habits = await list_habits(db, include_archived=False)
    return build_today_embed(today_iso, today_items, habits)


async def execute_pomo_command(
    db: aiosqlite.Connection,
    action: Literal["start", "pause", "resume", "stop", "status"] = "status",
    task: str | None = None,
    minutes: int = 25,
) -> str:
    """Execute /pomo direct Pomodoro control and sync with HoloCubic via EventBus."""
    if action == "start":
        title = (task or "").strip() or "Focus Session"
        dur_sec = max(60, min(7200, int(minutes) * 60))
        st = await pomodoro_manager.start(title, dur_sec, db=db)
        return f"🍅 已啟動番茄鐘：**{st.task_title}**（`{minutes}` 分鐘），已同步至 HoloCubic 終端！"
    if action == "pause":
        st = await pomodoro_manager.pause()
        return f"⏸️ 番茄鐘已暫停：**{st.task_title}**（剩餘 `{st.remaining_sec // 60}m {st.remaining_sec % 60}s`）"
    if action == "resume":
        st = await pomodoro_manager.resume()
        return f"▶️ 番茄鐘已繼續：**{st.task_title}**（剩餘 `{st.remaining_sec // 60}m {st.remaining_sec % 60}s`）"
    if action == "stop":
        st = await pomodoro_manager.stop()
        return f"⏹️ 番茄鐘已中止：**{st.task_title}**"

    st = pomodoro_manager.get_status()
    return (
        f"🍅 **目前番茄鐘狀態**：`{st.status}`\n"
        f"• 任務：**{st.task_title}**\n"
        f"• 進度：`{st.progress_pct}%`（剩餘 `{st.remaining_sec // 60}m {st.remaining_sec % 60}s`）"
    )


async def execute_new_conversation_command(db: aiosqlite.Connection) -> str:
    """Archive active Discord conversations and start a clean Discord thread while keeping L1 memory."""
    await db.execute(
        "UPDATE conversations SET is_archived = 1, updated_at = datetime('now') WHERE channel = 'discord' AND is_archived = 0"
    )
    ins = await db.execute(
        """
        INSERT INTO conversations (title, channel, is_archived, created_at, updated_at)
        VALUES ('Discord 新對話', 'discord', 0, datetime('now'), datetime('now'))
        """
    )
    await db.commit()
    new_id = ins.lastrowid or 1
    return f"✨ 已封存舊對話並開啟全新 Discord 對話串（`#{new_id}`），L1 長期用戶畫像記憶已 100% 保留！"


def register_slash_commands(tree: Any) -> None:
    """Attach the 6 zero-token slash commands onto a discord.app_commands.CommandTree."""
    discord = _load_discord()
    app_commands = discord.app_commands

    @tree.command(name="help", description="查看 W.A.S.A.T. 隨身助理所有指令與對話範例教學")
    async def cmd_help(interaction: Any) -> None:
        if not await check_interaction_allowed(interaction):
            return
        await interaction.response.send_message(embed=build_help_embed())

    @tree.command(name="summary", description="查看今日或本月 Firefly III 收支摘要與前 4 大分類")
    @app_commands.describe(range="統計範圍 (today 或 month)", currency="指定幣別 (如 TWD, USD, EUR)")
    async def cmd_summary(
        interaction: Any,
        range: Literal["today", "month"] = "month",
        currency: str | None = None,
    ) -> None:
        if not await check_interaction_allowed(interaction):
            return
        await interaction.response.defer()
        async with get_db_connection() as db:
            err, embed = await execute_summary_command(db, range_type=range, currency=currency)
        if err:
            await interaction.followup.send(err)
        else:
            await interaction.followup.send(embed=embed)

    @tree.command(name="habit", description="列出今日習慣進度或直接打卡（支援模糊匹配名稱）")
    @app_commands.describe(habit_name="習慣名稱（留空列出全部進度）", count="打卡次數（預設 1）")
    async def cmd_habit(
        interaction: Any,
        habit_name: str | None = None,
        count: int = 1,
    ) -> None:
        if not await check_interaction_allowed(interaction):
            return
        async with get_db_connection() as db:
            msg = await execute_habit_command(db, habit_name=habit_name, count=count)
        await interaction.response.send_message(msg)

    @tree.command(name="today", description="查看今日行程、待辦事項與尚未打卡的習慣")
    async def cmd_today(interaction: Any) -> None:
        if not await check_interaction_allowed(interaction):
            return
        async with get_db_connection() as db:
            embed = await execute_today_command(db)
        await interaction.response.send_message(embed=embed)

    @tree.command(name="pomo", description="控制番茄鐘專注計時並即時同步至 HoloCubic")
    @app_commands.describe(action="動作", task="專注任務名稱", minutes="專注分鐘數 (預設 25)")
    async def cmd_pomo(
        interaction: Any,
        action: Literal["start", "pause", "resume", "stop", "status"] = "status",
        task: str | None = None,
        minutes: int = 25,
    ) -> None:
        if not await check_interaction_allowed(interaction):
            return
        async with get_db_connection() as db:
            msg = await execute_pomo_command(db, action=action, task=task, minutes=minutes)
        await interaction.response.send_message(msg)

    @tree.command(name="new", description="封存目前 Discord 對話並開啟新對話串（保留 L1 用戶記憶）")
    async def cmd_new(interaction: Any) -> None:
        if not await check_interaction_allowed(interaction):
            return
        async with get_db_connection() as db:
            msg = await execute_new_conversation_command(db)
        await interaction.response.send_message(msg)
