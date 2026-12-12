import unittest
from datetime import date, timedelta
from types import SimpleNamespace as NS

from views.start import task_rows, week_days

TODAY = date(2026, 12, 14)   # 월요일


def rec(item, status, order=TODAY, arrive=TODAY + timedelta(days=1), supplier="구드래"):
    return NS(item=item, status=status, order_date=order, arrival_date=arrive, supplier=supplier, order_packs=2)


RECS = [rec("가지", "URGENT", order=TODAY - timedelta(days=1)), rec("무순", "ORDER_NOW"), rec("짜사이", "ORDER_SOON"),
        rec("우유", "ORDER_SOON", order=TODAY + timedelta(days=2)), rec("만두", "ORDER_SOON", order=TODAY - timedelta(days=3), arrive=TODAY),
        rec("쌀", "OK")]


class Tasks(unittest.TestCase):
    def test_order_of_urgency(self):
        waiting = [{"name": "이서연", "day": date(2026, 12, 16), "kind": "휴무", "note": "", "cut_hours": 8.0}]
        alerts = [NS(level="high", title="우유 소진 빠름", detail="", leaf="ai-alerts"), NS(level="info", title="없음", detail="", leaf="x")]
        rows = task_rows(TODAY, RECS, waiting, alerts)
        self.assertEqual([(t.kind, t.tag) for t in rows],
                         [("발주", "긴급"), ("근무", "신청"), ("발주", "지금"), ("발주", "발주"), ("입고", "입고"), ("이상징후", "확인")])
        self.assertEqual(rows[0].tone, "hot")
        self.assertEqual((rows[1].title, rows[1].who, rows[1].qty, rows[1].when), ("휴무 신청", "이서연", "−8시간", "12/16(수)"))
        self.assertEqual((rows[0].who, rows[0].when), ("구드래", "12/15 입고"))

    def test_nothing_to_do(self):
        self.assertEqual(task_rows(TODAY, [rec("쌀", "OK")], [], []), [])


class Week(unittest.TestCase):
    def test_monday_to_sunday_with_today_counts(self):
        days = week_days(TODAY, RECS, lambda d: d.weekday() != 2)        # 수요일 휴무
        self.assertEqual([d["day"].weekday() for d in days], list(range(7)))
        today = days[0]
        self.assertTrue(today["today"])
        self.assertEqual((today["order"], today["urgent"], today["recv"]), (3, 1, 1))   # 기한 지난 긴급·지금 발주도 오늘에 센다
        self.assertEqual(days[1]["recv"], 4)
        self.assertEqual(days[2]["order"], 1)
        self.assertFalse(days[2]["open"])


if __name__ == "__main__":
    unittest.main()
