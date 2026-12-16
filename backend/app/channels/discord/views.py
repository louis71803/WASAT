"""Discord Embed builders and HITL transaction confirmation interactive View (lazy discord import)."""

import importlib
from typing import Any

from app.channels.discord.config import get_discord_runtime_config, is_user_allowed
from app.core.database import get_db_connection
from app.finance.client import FireflyUnavailableError, FireflyValidationError
from app.finance.drafts import (
    cancel_transaction_draft,
    confirm_transaction_draft,
    get_transaction_draft,
)


def _load_discord() -> Any:
    """Lazy-load discord module on demand."""
    return importlib.import_module("discord")


def build_draft_embed(draft: dict[str, Any]) -> Any:
    """Build a Discord Embed representing a HITL transaction draft."""
    discord = _load_discord()
    status = str(draft.get("status", "pending"))
    warnings = list(draft.get("validation_warnings") or [])
    is_valid = bool(draft.get("is_valid", True)) and not warnings

    if status == "confirmed":
        color = 0x22C55E
        title_prefix = "✅ 已確認入帳"
    elif status == "cancelled":
        color = 0x94A3B8
        title_prefix = "❌ 已取消記帳草稿"
    elif not is_valid:
        color = 0xEF4444
        title_prefix = "⚠️ 記帳草稿待修正（白名單校驗未通過）"
    else:
        color = 0x6366F1
        title_prefix = "🧾 待確認記帳草稿"

    tx_type = str(draft.get("tx_type", "withdrawal"))
    type_label = {"withdrawal": "支出", "deposit": "收入", "transfer": "轉帳"}.get(tx_type, tx_type)
    embed = discord.Embed(
        title=f"{title_prefix} #{draft.get('id', '?')}",
        description=f"**{draft.get('title', '未命名交易')}**",
        color=color,
    )
    embed.add_field(
        name="金額 / 幣別",
        value=f"`{float(draft.get('amount', 0)):,.2f} {draft.get('currency', 'TWD')}`",
        inline=True,
    )
    embed.add_field(name="類型", value=type_label, inline=True)
    embed.add_field(name="日期", value=str(draft.get("tx_date", "")), inline=True)
    embed.add_field(name="來源帳戶", value=str(draft.get("source_name") or "Cash"), inline=True)
    if draft.get("destination_name"):
        embed.add_field(name="目標帳戶", value=str(draft.get("destination_name")), inline=True)
    embed.add_field(name="分類", value=str(draft.get("category") or "（未分類）"), inline=True)

    tags = draft.get("tags") or []
    if tags:
        embed.add_field(name="標籤", value=", ".join(f"`{t}`" for t in tags), inline=False)

    if warnings and status == "pending":
        warn_text = "\n".join(f"• {w}" for w in warnings)
        embed.add_field(
            name="⚠️ 校驗警告（「確認入帳」已鎖定，請在網頁確認卡調整或直接回覆正確帳戶／幣別）",
            value=warn_text[:1024],
            inline=False,
        )
    if draft.get("firefly_tx_id"):
        embed.set_footer(text=f"Firefly III Transaction ID: {draft['firefly_tx_id']}")
    return embed


def build_summary_embed(summary: Any) -> Any:
    """Build a Discord Embed for /summary financial overview."""
    discord = _load_discord()
    range_label = "今日" if summary.range_type == "today" else "本月"
    curr = summary.currency
    embed = discord.Embed(
        title=f"📊 Firefly III 帳務摘要（{range_label} · {curr}）",
        color=0x3B82F6,
    )
    embed.add_field(name="今日支出", value=f"`{summary.today_spent:,.2f} {curr}`", inline=True)
    embed.add_field(name="本月支出", value=f"`{summary.month_spent:,.2f} {curr}`", inline=True)
    budget_str = (
        f"`{summary.month_remaining:,.2f} / {summary.month_budget:,.2f} {curr}`"
        if summary.month_budget > 0
        else "`未設定預算`"
    )
    embed.add_field(name="本月剩餘預算", value=budget_str, inline=True)

    if summary.top_categories:
        cat_lines = [
            f"• **{c.name}**：`{c.amount:,.2f} {curr}` ({c.pct}%)"
            for c in summary.top_categories
        ]
        embed.add_field(name="前 4 大支出分類", value="\n".join(cat_lines), inline=False)
    else:
        embed.add_field(name="前 4 大支出分類", value="尚無支出紀錄", inline=False)
    return embed


def build_today_embed(today_str: str, schedules: list[Any], habits: list[Any]) -> Any:
    """Build a Discord Embed for /today schedule, todos, and pending habits."""
    discord = _load_discord()
    embed = discord.Embed(
        title=f"📅 今日行程與習慣總覽（{today_str}）",
        color=0x10B981,
    )
    if schedules:
        sched_lines = [
            f"• [{'✅' if s.status == 'done' else '⏳'}] **{s.title}** ({s.kind})"
            + (f" — `{s.start_at[:16]}`" if s.start_at else "")
            for s in schedules[:12]
        ]
        embed.add_field(name="📌 今日排程與待辦", value="\n".join(sched_lines)[:1024], inline=False)
    else:
        embed.add_field(name="📌 今日排程與待辦", value="今日尚無排程或待辦事項 ✨", inline=False)

    pending_habits = []
    for h in habits:
        if h.frequency_type == "weekly":
            target_wk = h.target_per_week or 1
            if h.week_count < target_wk:
                pending_habits.append(
                    f"• {h.icon} **{h.name}**：`本週 {h.week_count}/{target_wk} 天`（🔥 {h.current_streak} 週）"
                )
        else:
            if h.today_count < h.target_per_day:
                pending_habits.append(
                    f"• {h.icon} **{h.name}**：`{h.today_count}/{h.target_per_day} {h.unit}`（🔥 {h.current_streak} 天）"
                )

    if pending_habits:
        embed.add_field(name="🌱 今日與本週尚未完成習慣", value="\n".join(pending_habits)[:1024], inline=False)
    elif habits:
        embed.add_field(name="🌱 今日與本週習慣進度", value="🎉 所有追蹤習慣皆已達標！", inline=False)
    else:
        embed.add_field(name="🌱 今日與本週習慣進度", value="尚未建立追蹤習慣", inline=False)
    return embed


def build_help_embed() -> Any:
    """Build a Discord Embed for /help listing all commands and conversation examples."""
    discord = _load_discord()
    embed = discord.Embed(
        title="🧊 W.A.S.A.T. Discord 隨身助理使用指南",
        description="支援自然語言對話與 6 顆零 Token 快捷指令（直接查詢後端服務，不消耗 LLM 額度）：",
        color=0x6366F1,
    )
    cmd_list = (
        "• `/help` — 顯示這份指令清單與功能教學\n"
        "• `/summary [range] [currency]` — 查看今日或本月收支、剩餘預算與前 4 大分類\n"
        "• `/habit [habit_name] [count]` — 查看今日習慣進度，或依習慣名稱模糊比對快速打卡\n"
        "• `/today` — 彙整今日排程、待辦事項與尚未完成的習慣\n"
        "• `/pomo [action] [task] [minutes]` — 操作番茄鐘（start|pause|resume|stop|status）並連動 HoloCubic\n"
        "• `/new` — 封存目前 Discord 對話並開新對話串（100% 保留 L1 用戶畫像記憶）"
    )
    embed.add_field(name="⚡ 零 Token 快捷指令清單", value=cmd_list, inline=False)

    examples = (
        "• **一次記多筆帳**：「午餐排骨便當110元、午後買美式咖啡65元」（自動建立多張草稿卡片確認）\n"
        "• **自動套用幣別**：「超商買水 25 元 用 現金皮夾」（自動帶入該帳戶的幣別）\n"
        "• **建立習慣**：「幫我建立每日閱讀《說理》50頁，截止日 2026-11-21」\n"
        "• **排程與打卡**：「提醒我下午3點開架構審計會議」、「剛喝完第3杯水」\n"
        "• **偏好記憶**：「請記住我平常午餐都用台灣銀行帳戶扣款」"
    )
    embed.add_field(name="💬 自然語言對話範例", value=examples, inline=False)
    embed.set_footer(text="W.A.S.A.T. Companion · 所有操作受 Allowed User ID 安全白名單保護")
    return embed


async def handle_draft_button_action(
    interaction: Any,
    draft_id: int,
    action: str,
    view_instance: Any | None = None,
) -> None:
    """Execute allowlist check and confirm/cancel logic for a HITL draft button click."""
    async with get_db_connection() as db:
        cfg = await get_discord_runtime_config(db)
        user_id = getattr(getattr(interaction, "user", None), "id", 0)
        if not is_user_allowed(user_id, cfg.allowed_user_id):
            await interaction.response.send_message(
                "⛔ 您不在授權白名單內，無權操作此記帳草稿。",
                ephemeral=True,
            )
            return

        current = await get_transaction_draft(db, draft_id)
        if not current:
            await interaction.response.send_message("⚠️ 找不到該筆記帳草稿。", ephemeral=True)
            return

        if action == "confirm":
            if current.validation_warnings or not current.is_valid:
                await interaction.response.send_message(
                    "⚠️ 此草稿含有帳戶或幣別校驗警告，無法直接入帳。請在網頁確認卡調整或直接回覆正確帳戶／幣別重新生成草稿。",
                    ephemeral=True,
                )
                return
            try:
                updated = await confirm_transaction_draft(db, draft_id)
            except (FireflyUnavailableError, FireflyValidationError) as exc:
                await interaction.response.send_message(
                    f"❌ 寫入 Firefly III 失敗：{exc.message}",
                    ephemeral=True,
                )
                return
        else:
            updated = await cancel_transaction_draft(db, draft_id)

    if not updated:
        await interaction.response.send_message("⚠️ 更新草稿狀態失敗。", ephemeral=True)
        return

    if view_instance is not None:
        view_instance.disable_all()
    embed = build_draft_embed(updated.model_dump())
    await interaction.response.edit_message(embed=embed, view=view_instance)


def create_draft_confirm_view(draft: dict[str, Any]) -> Any:
    """Create a discord.ui.View instance with Confirm and Cancel buttons (locks confirm if warnings exist)."""
    discord = _load_discord()
    draft_id = int(draft.get("id", 0))
    warnings = list(draft.get("validation_warnings") or [])
    is_locked = bool(warnings) or not bool(draft.get("is_valid", True)) or draft.get("status") != "pending"

    class DraftConfirmView(discord.ui.View):
        def __init__(self) -> None:
            super().__init__(timeout=3600)
            self.confirm_btn = discord.ui.Button(
                label="✅ 確認入帳",
                style=discord.ButtonStyle.success,
                disabled=is_locked,
            )
            self.cancel_btn = discord.ui.Button(
                label="❌ 取消",
                style=discord.ButtonStyle.secondary,
                disabled=draft.get("status") != "pending",
            )
            self.confirm_btn.callback = self._on_confirm
            self.cancel_btn.callback = self._on_cancel
            self.add_item(self.confirm_btn)
            self.add_item(self.cancel_btn)

        def disable_all(self) -> None:
            for item in self.children:
                item.disabled = True

        async def _on_confirm(self, interaction: Any) -> None:
            await handle_draft_button_action(interaction, draft_id, "confirm", self)

        async def _on_cancel(self, interaction: Any) -> None:
            await handle_draft_button_action(interaction, draft_id, "cancel", self)

    return DraftConfirmView()
