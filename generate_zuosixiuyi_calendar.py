#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass
from datetime import date, datetime, timedelta
from pathlib import Path
from typing import Dict, Iterable, List
from zoneinfo import ZoneInfo

import sxtwl


TZ = ZoneInfo("Asia/Shanghai")
JIEQI_NAMES = [
    "冬至",
    "小寒",
    "大寒",
    "立春",
    "雨水",
    "惊蛰",
    "春分",
    "清明",
    "谷雨",
    "立夏",
    "小满",
    "芒种",
    "夏至",
    "小暑",
    "大暑",
    "立秋",
    "处暑",
    "白露",
    "秋分",
    "寒露",
    "霜降",
    "立冬",
    "小雪",
    "大雪",
]
HOU_NAMES = {
    1: "初候",
    2: "二候",
    3: "三候",
}
PHASES = {
    1: ("高能", "专注推进最重要的硬任务，适合开工、攻坚、输出。"),
    2: ("高能", "继续拉高产出密度，保持节奏，不轻易切换主题。"),
    3: ("高能", "完成本轮关键收口，把能交付的部分尽量交付出去。"),
    4: ("收敛", "总结、规划、沟通、校准，把分散事项重新收束。"),
}
REST_PHASE = ("沐浴", "休息、放空、恢复感受力，给下一轮留出余地。")


@dataclass(frozen=True)
class JieBoundary:
    when: datetime
    jie_index: int
    jie_name: str


@dataclass(frozen=True)
class HouSegment:
    start_date: date
    end_date: date
    jie_name: str
    next_jie_name: str
    hou_index: int

    @property
    def length_days(self) -> int:
        return (self.end_date - self.start_date).days + 1


def iter_dates(start: date, end: date) -> Iterable[date]:
    current = start
    while current <= end:
        yield current
        current += timedelta(days=1)


def jd_to_local_datetime(jd: float) -> datetime:
    t = sxtwl.JD2DD(jd)
    second = int(round(t.s))
    minute = int(t.m)
    hour = int(t.h)
    year = int(t.Y)
    month = int(t.M)
    day = int(t.D)
    if second == 60:
        second = 0
        minute += 1
    if minute == 60:
        minute = 0
        hour += 1
    if hour == 24:
        base = datetime(year, month, day, tzinfo=TZ) + timedelta(days=1)
        return base.replace(hour=0, minute=minute, second=second)
    return datetime(year, month, day, hour, minute, second, tzinfo=TZ)


def collect_jie_boundaries(year: int) -> List[JieBoundary]:
    start = date(year - 1, 12, 1)
    end = date(year + 1, 1, 31)
    boundaries: List[JieBoundary] = []
    for current in iter_dates(start, end):
        day = sxtwl.fromSolar(current.year, current.month, current.day)
        if not day.hasJieQi():
            continue
        jie_index = day.getJieQi()
        boundaries.append(
            JieBoundary(
                when=jd_to_local_datetime(day.getJieQiJD()),
                jie_index=jie_index,
                jie_name=JIEQI_NAMES[jie_index],
            )
        )
    boundaries.sort(key=lambda item: item.when)
    return boundaries


def build_hou_segments(year: int) -> List[HouSegment]:
    boundaries = collect_jie_boundaries(year)
    segments: List[HouSegment] = []

    for current, following in zip(boundaries, boundaries[1:]):
        start_date = current.when.date()
        end_exclusive = following.when.date()
        if end_exclusive <= start_date:
            continue

        cut_1 = start_date + timedelta(days=5)
        cut_2 = start_date + timedelta(days=10)
        ranges = [
            (start_date, min(cut_1, end_exclusive), 1),
            (max(start_date, cut_1), min(cut_2, end_exclusive), 2),
            (max(start_date, cut_2), end_exclusive, 3),
        ]
        for left, right_exclusive, hou_index in ranges:
            if left >= right_exclusive:
                continue
            segments.append(
                HouSegment(
                    start_date=left,
                    end_date=right_exclusive - timedelta(days=1),
                    jie_name=current.jie_name,
                    next_jie_name=following.jie_name,
                    hou_index=hou_index,
                )
            )

    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)
    return [
        segment
        for segment in segments
        if not (segment.end_date < year_start or segment.start_date > year_end)
    ]


def day_assignment(year: int) -> Dict[date, HouSegment]:
    assignments: Dict[date, HouSegment] = {}
    for segment in build_hou_segments(year):
        left = max(segment.start_date, date(year, 1, 1))
        right = min(segment.end_date, date(year, 12, 31))
        for current in iter_dates(left, right):
            assignments[current] = segment
    return assignments


def ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace("\n", r"\n")
    )


def format_date_value(value: date) -> str:
    return value.strftime("%Y%m%d")


def build_phase(segment: HouSegment, current_date: date) -> tuple[str, str, int]:
    day_in_segment = (current_date - segment.start_date).days + 1
    if segment.length_days == 4 and day_in_segment == 4:
        phase_name, advice = REST_PHASE
    elif day_in_segment in PHASES:
        phase_name, advice = PHASES[day_in_segment]
    else:
        phase_name, advice = REST_PHASE
    return phase_name, advice, day_in_segment


def build_event(current_date: date, segment: HouSegment) -> str:
    phase_name, advice, day_in_segment = build_phase(segment, current_date)
    summary = f"{phase_name}日 {segment.jie_name}·{HOU_NAMES[segment.hou_index]}"
    description = "\n".join(
        [
            (
                f"节气: {segment.jie_name} -> {segment.next_jie_name}，"
                f"{segment.jie_name}·{HOU_NAMES[segment.hou_index]} "
                f"第 {day_in_segment} 天 / 共 {segment.length_days} 天"
            ),
            "",
            f"今日状态: {phase_name}",
            f"建议: {advice}",
        ]
    )
    uid_seed = (
        f"{current_date.isoformat()}|{segment.jie_name}|"
        f"{segment.hou_index}|{phase_name}|{day_in_segment}"
    )
    uid = hashlib.md5(uid_seed.encode("utf-8")).hexdigest()
    dtstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    return "\r\n".join(
        [
            "BEGIN:VEVENT",
            f"UID:{uid}@zuosixiuyi-calendar",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART;VALUE=DATE:{format_date_value(current_date)}",
            f"DTEND;VALUE=DATE:{format_date_value(current_date + timedelta(days=1))}",
            f"SUMMARY:{ics_escape(summary)}",
            f"DESCRIPTION:{ics_escape(description)}",
            "END:VEVENT",
        ]
    )


def build_ics(year: int) -> str:
    assignments = day_assignment(year)
    year_start = date(year, 1, 1)
    year_end = date(year, 12, 31)

    missing = [current for current in iter_dates(year_start, year_end) if current not in assignments]
    if missing:
        first = missing[0]
        raise ValueError(f"{first.isoformat()} 未找到对应的节气/候区间")

    events = [build_event(current, assignments[current]) for current in iter_dates(year_start, year_end)]
    calendar_lines = [
        "BEGIN:VCALENDAR",
        "PRODID:-//Codex//ZuoSiXiuYi Calendar//CN",
        "VERSION:2.0",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:做四休一全年日历",
        "X-WR-TIMEZONE:Asia/Shanghai",
        "BEGIN:VTIMEZONE",
        "TZID:Asia/Shanghai",
        "X-LIC-LOCATION:Asia/Shanghai",
        "BEGIN:STANDARD",
        "TZOFFSETFROM:+0800",
        "TZOFFSETTO:+0800",
        "TZNAME:CST",
        "DTSTART:19700101T000000",
        "END:STANDARD",
        "END:VTIMEZONE",
        *events,
        "END:VCALENDAR",
    ]
    return "\r\n".join(calendar_lines) + "\r\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="生成做四休一全年 ICS 日历")
    parser.add_argument("year", type=int, help="要生成的公历年份，例如 2026")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="输出文件路径，默认写到当前目录",
    )
    args = parser.parse_args()

    output = args.output or Path(f"zuosixiuyi_{args.year}.ics")
    output.write_text(build_ics(args.year), encoding="utf-8")
    print(f"已生成 {output}")


if __name__ == "__main__":
    main()
