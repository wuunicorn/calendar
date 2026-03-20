#!/usr/bin/env python3
from __future__ import annotations

import argparse
import hashlib
from dataclasses import dataclass
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Iterable, List, Sequence
from zoneinfo import ZoneInfo

import sxtwl


TZ = ZoneInfo("Asia/Shanghai")
RESULTS = ["大安", "留连", "速喜", "赤口", "小吉", "空亡"]
STEMS = ["甲", "乙", "丙", "丁", "戊", "己", "庚", "辛", "壬", "癸"]
EARTHLY_BRANCHES = ["子", "丑", "寅", "卯", "辰", "巳", "午", "未", "申", "酉", "戌", "亥"]
BRANCHES = [
    ("子", 23),
    ("丑", 1),
    ("寅", 3),
    ("卯", 5),
    ("辰", 7),
    ("巳", 9),
    ("午", 11),
    ("未", 13),
    ("申", 15),
    ("酉", 17),
    ("戌", 19),
    ("亥", 21),
]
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
# 按“交节”为界的月建口径：立春起正月，小寒起十二月。
JIE_MONTH_MAP = {
    23: 11,  # 大雪
    1: 12,   # 小寒
    3: 1,    # 立春
    5: 2,    # 惊蛰
    7: 3,    # 清明
    9: 4,    # 立夏
    11: 5,   # 芒种
    13: 6,   # 小暑
    15: 7,   # 立秋
    17: 8,   # 白露
    19: 9,   # 寒露
    21: 10,  # 立冬
}
RESULT_DETAILS = {
    "大安": (
        "吉",
        "事态安稳，适合求稳推进。",
        "此为吉卦，主平稳、安定、顺遂。虽然不是骤然见喜，但利于守成、求财、谈事、见贵人，适合按计划稳步推进，越沉着越容易成事。",
    ),
    "留连": (
        "凶",
        "事情拖延，反复迟滞。",
        "此卦主拖延、牵扯、反复，常见于进展不顺、消息迟来、合作卡顿。并非绝对无成，但多半需要耐心等待，强行推进反而更易生枝节。",
    ),
    "速喜": (
        "吉",
        "喜讯来得快，事情容易见成效。",
        "此为吉卦，主喜庆、进展快、消息到。适合沟通、见面、推进事务，往往很快能看到反馈或阶段成果，但也要注意节奏过快时的疏漏。",
    ),
    "赤口": (
        "凶",
        "口舌是非较多，容易起冲突。",
        "此卦主争执、误会、口舌、情绪对撞。做决定或沟通时要特别谨慎，宜少争辩、多核实，避免因为一句话或一个细节引发矛盾。",
    ),
    "小吉": (
        "吉",
        "小有喜事，合作顺利。",
        "此为吉卦，虽不如速喜来得快，但代表事情正在朝好的方向发展。特别有利于合作、合伙项目，能得到贵人相助。事情虽有小成，但已是很好的开端，未来可期。",
    ),
    "空亡": (
        "凶",
        "事情落空，宜观望少动。",
        "此卦主虚、空、无着落，容易出现计划赶不上变化、期待落空、表面热闹却难落地的情况。宜先观察、先保守，待时机明朗后再动。",
    ),
}


@dataclass(frozen=True)
class JieBoundary:
    when: datetime
    jie_index: int
    jie_name: str
    month_number: int


@dataclass(frozen=True)
class Segment:
    start: datetime
    end: datetime
    month_number: int
    jie_name: str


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
        if jie_index not in JIE_MONTH_MAP:
            continue
        boundaries.append(
            JieBoundary(
                when=jd_to_local_datetime(day.getJieQiJD()),
                jie_index=jie_index,
                jie_name=JIEQI_NAMES[jie_index],
                month_number=JIE_MONTH_MAP[jie_index],
            )
        )
    boundaries.sort(key=lambda item: item.when)
    return boundaries


def month_from_jie(moment: datetime, boundaries: Sequence[JieBoundary]) -> JieBoundary:
    current = None
    for boundary in boundaries:
        if boundary.when <= moment:
            current = boundary
        else:
            break
    if current is None:
        raise ValueError(f"未找到 {moment.isoformat()} 之前的交节边界")
    return current


def xiaoliu_result(month_number: int, lunar_day: int, branch_index: int) -> str:
    idx = (month_number - 1 + lunar_day - 1 + branch_index - 1) % 6
    return RESULTS[idx]


def advance_result(start_result: str, steps: int) -> str:
    start_idx = RESULTS.index(start_result)
    return RESULTS[(start_idx + steps - 1) % 6]


def ics_escape(text: str) -> str:
    return (
        text.replace("\\", "\\\\")
        .replace(";", r"\;")
        .replace(",", r"\,")
        .replace("\n", r"\n")
    )


def format_dt(dt: datetime) -> str:
    return dt.strftime("%Y%m%dT%H%M%S")


def format_lunar_month(day: sxtwl.Day) -> str:
    prefix = "闰" if day.isLunarLeap() else ""
    return f"{prefix}{day.getLunarMonth()}月"


def format_cn_month(month_number: int) -> str:
    names = {
        1: "正月",
        2: "二月",
        3: "三月",
        4: "四月",
        5: "五月",
        6: "六月",
        7: "七月",
        8: "八月",
        9: "九月",
        10: "十月",
        11: "冬月",
        12: "腊月",
    }
    return names[month_number]


def format_cn_day(day_number: int) -> str:
    prefixes = ["初", "十", "廿", "三"]
    numerals = ["一", "二", "三", "四", "五", "六", "七", "八", "九", "十"]
    if day_number == 10:
        return "初十"
    if day_number == 20:
        return "二十"
    if day_number == 30:
        return "三十"
    prefix = prefixes[(day_number - 1) // 10]
    numeral = numerals[(day_number - 1) % 10]
    return prefix + numeral


def format_gz(gz: sxtwl.GZ) -> str:
    return STEMS[gz.tg] + EARTHLY_BRANCHES[gz.dz]


def build_ganzhi_text(day: sxtwl.Day, branch_index: int) -> str:
    year_gz = format_gz(day.getYearGZ())
    month_gz = format_gz(day.getMonthGZ())
    day_gz = format_gz(day.getDayGZ())
    hour_gz = format_gz(day.getHourGZ(branch_index - 1))
    return f"{year_gz}年 {month_gz}月 {day_gz}日 {hour_gz}时"


def build_process_text(month_number: int, lunar_day_number: int, branch_name: str, branch_index: int) -> List[str]:
    month_result = advance_result("大安", month_number)
    day_result = advance_result(month_result, lunar_day_number)
    final_result = advance_result(day_result, branch_index)
    return [
        f"① 从【大安】起正月，顺数到【{format_cn_month(month_number)}】，落在【{month_result}】",
        f"② 从月上【{month_result}】起初一，顺数到【{format_cn_day(lunar_day_number)}】，落在【{day_result}】",
        f"③ 从日上【{day_result}】起子时，顺数到【{branch_name}时】，最终落在【{final_result}】",
    ]


def split_by_jie(start: datetime, end: datetime, boundaries: Sequence[JieBoundary]) -> List[Segment]:
    points = [start]
    for boundary in boundaries:
        if start < boundary.when < end:
            points.append(boundary.when)
    points.append(end)
    points = sorted(points)

    segments: List[Segment] = []
    for left, right in zip(points, points[1:]):
        boundary = month_from_jie(left, boundaries)
        segments.append(
            Segment(
                start=left,
                end=right,
                month_number=boundary.month_number,
                jie_name=boundary.jie_name,
            )
        )
    return segments


def build_event(
    *,
    start: datetime,
    end: datetime,
    effective_date: date,
    branch_name: str,
    branch_index: int,
    month_number: int,
    jie_name: str,
) -> tuple[datetime, str]:
    lunar_day = sxtwl.fromSolar(effective_date.year, effective_date.month, effective_date.day)
    result = xiaoliu_result(month_number, lunar_day.getLunarDay(), branch_index)
    lunar_month_text = format_lunar_month(lunar_day)
    ganzhi_text = build_ganzhi_text(lunar_day, branch_index)
    process_lines = build_process_text(month_number, lunar_day.getLunarDay(), branch_name, branch_index)
    level, core_meaning, analysis = RESULT_DETAILS[result]
    summary = f"小六壬 {branch_name}时 {result}"
    description = "\n".join(
        [
            "东八区时间（UTC+08:00）",
            f"公历基准日: {effective_date.isoformat()}",
            f"农历: {lunar_month_text}{lunar_day.getLunarDay()}日",
            f"干支历: {ganzhi_text}",
            f"交节定月: {month_number}月（以 {jie_name} 后为界）",
            f"起课方式: 月日时起",
            "子时口径: 23:00 起算次日",
            "",
            "推算过程",
            *process_lines,
            "",
            result,
            level,
            f"核心涵义：{core_meaning}",
            "",
            f"事态分析：{analysis}",
        ]
    )
    uid_seed = f"{start.isoformat()}|{end.isoformat()}|{effective_date.isoformat()}|{branch_name}|{result}"
    uid = hashlib.md5(uid_seed.encode("utf-8")).hexdigest()
    dtstamp = datetime.utcnow().strftime("%Y%m%dT%H%M%SZ")
    event_text = "\r\n".join(
        [
            "BEGIN:VEVENT",
            f"UID:{uid}@xiaoliu-calendar",
            f"DTSTAMP:{dtstamp}",
            f"DTSTART;TZID=Asia/Shanghai:{format_dt(start)}",
            f"DTEND;TZID=Asia/Shanghai:{format_dt(end)}",
            f"SUMMARY:{ics_escape(summary)}",
            f"DESCRIPTION:{ics_escape(description)}",
            "END:VEVENT",
        ]
    )
    return start, event_text


def build_ics(year: int) -> str:
    boundaries = collect_jie_boundaries(year)
    start_day = date(year, 1, 1)
    end_day = date(year, 12, 31)

    events: List[tuple[datetime, str]] = []
    current = start_day
    while current <= end_day:
        for branch_index, (branch_name, hour) in enumerate(BRANCHES, start=1):
            event_start = datetime.combine(current, time(hour=hour), tzinfo=TZ)
            event_end = event_start + timedelta(hours=2)
            effective_date = current + timedelta(days=1) if hour == 23 else current
            for segment in split_by_jie(event_start, event_end, boundaries):
                events.append(
                    build_event(
                        start=segment.start,
                        end=segment.end,
                        effective_date=effective_date,
                        branch_name=branch_name,
                        branch_index=branch_index,
                        month_number=segment.month_number,
                        jie_name=segment.jie_name,
                    )
                )
        current += timedelta(days=1)

    calendar_lines = [
        "BEGIN:VCALENDAR",
        "PRODID:-//Codex//XiaoLiuRen Calendar//CN",
        "VERSION:2.0",
        "CALSCALE:GREGORIAN",
        "METHOD:PUBLISH",
        "X-WR-CALNAME:全年小六壬日历",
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
        *(event for _, event in sorted(events, key=lambda item: item[0])),
        "END:VCALENDAR",
    ]
    return "\r\n".join(calendar_lines) + "\r\n"


def main() -> None:
    parser = argparse.ArgumentParser(description="生成全年小六壬 ICS 日历")
    parser.add_argument("year", type=int, help="要生成的公历年份，例如 2026")
    parser.add_argument(
        "-o",
        "--output",
        type=Path,
        default=None,
        help="输出文件路径，默认写到当前目录",
    )
    args = parser.parse_args()

    output = args.output or Path(f"xiaoliu_{args.year}.ics")
    output.write_text(build_ics(args.year), encoding="utf-8")
    print(f"已生成 {output}")


if __name__ == "__main__":
    main()
