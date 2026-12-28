"""Curated Trilingual speaking and reading drills across three difficulty tiers."""

from __future__ import annotations

from dataclasses import dataclass

from .converter import convert
from .models import ConvertOptions


@dataclass(frozen=True)
class DrillItem:
    id: str
    level: str  # basic | intermediate | tricky
    source: str
    focus: str


DRILLS: tuple[DrillItem, ...] = (
    DrillItem(
        id="B1",
        level="basic",
        source="新しいプロジェクトのスケジュールを確認します。",
        focus="Classic 3-stratum split: kun'yomi (新しい) + katakana EN (プロジェクト/スケジュール) + on'yomi ZH (確認) + JA grammar (の/を/します).",
    ),
    DrillItem(
        id="B2",
        level="basic",
        source="カフェでコーヒーを飲みながら、日本語の文法を練習している。",
        focus="Daily flow: cafe/coffee in English, 日本語/文法/練習 in Mandarin, 飲みながら/している in Japanese.",
    ),
    DrillItem(
        id="B3",
        level="basic",
        source="このシステムはシンプルで便利だから、チーム全体で共有しよう。",
        focus="Adjectival balance: simple (EN), 便利/全体/共有 (ZH), この/は/で/だから/しよう (JA).",
    ),
    DrillItem(
        id="I1",
        level="intermediate",
        source="今日のミーティングで、重大なバグの解決方法を説明する予定です。",
        focus="Jukujikun trap: 今日 stays きょう (Japanese!), while 重大/解決方法/説明/予定 switch to Chinese.",
    ),
    DrillItem(
        id="I2",
        level="intermediate",
        source="ちょっとバタバタしてるけど、スマホで連絡すれば準備は完了するよ。",
        focus="Katakana traps: バタバタ is onomatopoeia (stays JA!), スマホ is wasei-eigo (smartphone).",
    ),
    DrillItem(
        id="I3",
        level="intermediate",
        source="コードレビューでフィードバックをもらって、リファクタリングを完了した。",
        focus="Compound katakana split (コードレビュー -> code review) + tech loanwords + kango 完了.",
    ),
    DrillItem(
        id="T1",
        level="tricky",
        source="部屋でコーヒーを飲みながら、日本語を勉強すれば大丈夫かな。",
        focus="Double trap: 部屋 is jukujikun (へや, JA!), while 勉強 and 大丈夫 are Sino-Japanese false friends (compare literal vs semantic mode!).",
    ),
    DrillItem(
        id="T2",
        level="tricky",
        source="職場の場所を確認してから、手紙と荷物を準備して、コンビニでパンを買った。",
        focus="Mixed readings (職場, 場所, 荷物) + kun'yomi compound (手紙 = てがみ!) + non-English katakana (パン -> bread) + wasei (コンビニ -> convenience store).",
    ),
    DrillItem(
        id="T3",
        level="tricky",
        source="マジでドキドキしたけど、エラーをググってみたらアッサリ解決できてスッキリした！",
        focus="Katakana traps everywhere: マジ/ドキドキ/アッサリ/スッキリ stay Japanese; エラー -> error; ググってみたら -> google ってみたら; 解決 -> jiějué.",
    ),
    DrillItem(
        id="T4",
        level="tricky",
        source="残業でテンションが下がったから、遠慮しないで休憩しよう。明日のプレゼンは余裕だよ。",
        focus="False friends (残業, 遠慮, 休憩, 余裕) + wasei-eigo (テンション -> mood, プレゼン -> presentation) + jukujikun (明日 -> あした).",
    ),
)


def get_drills(level: str = "all", count: int | None = None) -> list[DrillItem]:
    items = [d for d in DRILLS if level == "all" or d.level == level]
    if count is not None and count > 0:
        return items[:count]
    return items


def format_drills(
    level: str = "all",
    count: int | None = None,
    false_friends: str = "literal",
) -> str:
    items = get_drills(level=level, count=count)
    opts = ConvertOptions(format="natural", false_friends=false_friends)
    lines = [f"# Trilingual Practice Drills (level={level}, false_friends={false_friends})", ""]
    for item in items:
        res = convert(item.source, options=opts)
        lines.extend(
            [
                f"## [{item.id}] ({item.level})",
                f"- **Japanese:** {item.source}",
                f"- **Focus:** {item.focus}",
                f"- **Natural:** {res.natural}",
                f"- **Ruby:** {res.ruby}",
                f"- **Spoken:** {res.spoken}",
                "",
            ]
        )
    return "\n".join(lines).rstrip() + "\n"
