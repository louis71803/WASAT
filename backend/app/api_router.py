"""Centralized API router registration to keep main.py minimal."""

from fastapi import FastAPI

from app.agent.attachment_router import router as attachment_router
from app.agent.living_router import router as living_router
from app.agent.router import router as agent_router
from app.agent.semantic_router import router as semantic_memory_router
from app.backup.router import router as backup_router
from app.channels.discord.router import router as discord_router
from app.cubic_gateway.router import router as cubic_router
from app.decision.router import router as decision_router
from app.diary.router import router as diary_router
from app.finance.investments_router import router as finance_investments_router
from app.finance.router import router as finance_router
from app.habits.entries_router import router as habit_entries_router
from app.habits.router import router as habits_router
from app.integrations.google.router import router as google_router
from app.memory_consolidation.router import router as memory_consolidation_router
from app.notifications.router import router as notifications_router
from app.presence.router import router as presence_router
from app.proactive.router import router as proactive_router
from app.reports.annual_router import router as annual_reports_router
from app.reports.goals_router import router as review_goals_router
from app.reports.router import router as reports_router
from app.reports.weekly_router import router as weekly_reports_router
from app.scheduler.router import router as scheduler_router
from app.settings.role_router import router as model_roles_router
from app.settings.router import router as settings_router
from app.stickers.router import router as stickers_router
from app.web_radar.interest_router import router as web_interest_router
from app.web_radar.router import router as web_radar_router


def register_routers(application: FastAPI) -> None:
    """Attach all domain routers to the FastAPI application."""
    for rtr in (
        settings_router,
        model_roles_router,
        decision_router,
        finance_router,
        finance_investments_router,
        scheduler_router,
        habits_router,
        habit_entries_router,
        diary_router,
        reports_router,
        annual_reports_router,
        review_goals_router,
        weekly_reports_router,
        proactive_router,
        notifications_router,
        presence_router,
        discord_router,
        google_router,
        cubic_router,
        agent_router,
        living_router,
        attachment_router,
        semantic_memory_router,
        memory_consolidation_router,
        web_radar_router,
        web_interest_router,
        stickers_router,
        backup_router,
    ):
        application.include_router(rtr)
