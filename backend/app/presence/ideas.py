"""Zero-LLM curated evidence-based micro-break (20-20-20) and long stretch ideas."""

from dataclasses import dataclass

from app.presence.schemas import BreakAvatarAction, BreakType


@dataclass(frozen=True, slots=True)
class BreakIdea:
    """Compact wellness break prompt sized for HoloCubic 68x46mm display."""

    title: str
    suggestion: str
    avatar_action: BreakAvatarAction


MICRO_BREAK_IDEAS: tuple[BreakIdea, ...] = (
    BreakIdea(
        title="20-20-20 護眼",
        suggestion="眺望遠方 6 公尺外 20 秒，讓睫狀肌徹底放鬆。",
        avatar_action="look_far",
    ),
    BreakIdea(
        title="護眼喝口水",
        suggestion="視線離開螢幕看遠處，順手喝兩口溫水潤潤喉。",
        avatar_action="drink_water",
    ),
    BreakIdea(
        title="眨眼深呼吸",
        suggestion="緩慢深呼吸三次、輕輕眨眼十次，舒緩眼睛乾澀。",
        avatar_action="breathe",
    ),
    BreakIdea(
        title="遠眺放鬆肩頸",
        suggestion="看向窗外遠方並輕轉肩膀，把緊繃的眉頭鬆開。",
        avatar_action="look_far",
    ),
)

LONG_BREAK_IDEAS: tuple[BreakIdea, ...] = (
    BreakIdea(
        title="久坐起身伸展",
        suggestion="站起來伸個大懶腰、走動倒杯水，活動腰背與雙腿。",
        avatar_action="stretch",
    ),
    BreakIdea(
        title="肩頸手腕伸展",
        suggestion="離開座位 5 分鐘，輕輕伸展手腕、頸側與上背肌群。",
        avatar_action="stretch",
    ),
    BreakIdea(
        title="起來走走補水",
        suggestion="已連續坐滿一小時，起身散步並補充一杯水吧。",
        avatar_action="drink_water",
    ),
)


def pick_break_idea(break_type: BreakType, index: int) -> BreakIdea:
    """Return a rotating zero-LLM wellness break idea for micro or long breaks."""
    pool = LONG_BREAK_IDEAS if break_type == "long" else MICRO_BREAK_IDEAS
    return pool[index % len(pool)]
