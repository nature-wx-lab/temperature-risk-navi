import importlib.util
import sys
import tempfile
import unittest
from datetime import date
from pathlib import Path


SCRIPT = Path(__file__).parents[1] / "scripts" / "update_current_observations.py"
SPEC = importlib.util.spec_from_file_location("update_current_observations", SCRIPT)
MODULE = importlib.util.module_from_spec(SPEC)
assert SPEC.loader is not None
sys.modules[SPEC.name] = MODULE
SPEC.loader.exec_module(MODULE)


class FreshnessPolicyTests(unittest.TestCase):
    def stations(self, count: int) -> list:
        return [
            MODULE.Station(
                station_key=f"station-{index}",
                prec_no="01",
                block_no=str(index),
                name=f"地点{index}",
            )
            for index in range(count)
        ]

    def test_accepts_one_explicit_official_missing_station(self) -> None:
        stations = self.stations(156)
        latest_dates = {station.station_key: "2026-08-29" for station in stations}
        latest_dates["station-55"] = "2026-08-27"
        fetched = {
            "station-55": {8: {29: {"max": None, "min": None}}},
        }

        freshness = MODULE.evaluate_freshness(
            stations,
            fetched,
            latest_dates,
            date(2026, 8, 29),
        )

        self.assertTrue(freshness["freshness_ok"])
        self.assertEqual(freshness["freshness_status"], "official_missing_within_limit")
        self.assertEqual(freshness["fresh_station_count"], 155)
        self.assertEqual(freshness["official_missing_station_count"], 1)
        self.assertEqual(freshness["allowed_official_missing_station_count"], 2)

    def test_missing_required_row_remains_a_hard_failure(self) -> None:
        stations = self.stations(3)
        latest_dates = {station.station_key: "2026-08-29" for station in stations}
        latest_dates["station-1"] = "2026-08-28"

        freshness = MODULE.evaluate_freshness(
            stations,
            {},
            latest_dates,
            date(2026, 8, 29),
        )

        self.assertFalse(freshness["freshness_ok"])
        self.assertEqual(freshness["freshness_status"], "stale")
        self.assertEqual(freshness["official_missing_station_count"], 0)

    def test_too_many_official_missing_stations_remain_a_hard_failure(self) -> None:
        stations = self.stations(156)
        latest_dates = {station.station_key: "2026-08-29" for station in stations}
        fetched = {}
        for index in range(3):
            station_key = f"station-{index}"
            latest_dates[station_key] = "2026-08-28"
            fetched[station_key] = {8: {29: {"max": None, "min": None}}}

        freshness = MODULE.evaluate_freshness(
            stations,
            fetched,
            latest_dates,
            date(2026, 8, 29),
        )

        self.assertFalse(freshness["freshness_ok"])
        self.assertEqual(freshness["freshness_status"], "stale")
        self.assertEqual(freshness["official_missing_station_count"], 3)
        self.assertEqual(freshness["allowed_official_missing_station_count"], 2)

    def test_complete_freshness_is_success(self) -> None:
        stations = self.stations(2)
        latest_dates = {station.station_key: "2026-08-29" for station in stations}

        freshness = MODULE.evaluate_freshness(
            stations,
            {},
            latest_dates,
            date(2026, 8, 29),
        )

        self.assertTrue(freshness["freshness_ok"])
        self.assertEqual(freshness["freshness_status"], "complete")
        self.assertEqual(freshness["fresh_station_count"], 2)


class ObservationRolloverTests(unittest.TestCase):
    def test_archives_outgoing_year_and_preserves_it_on_later_updates(self) -> None:
        days = [{"month": 1, "day": 1}, {"month": 12, "day": 30}, {"month": 12, "day": 31}]
        day_index = {(1, 1): 0, (12, 30): 1, (12, 31): 2}
        station = MODULE.Station("station-1", "44", "47662", "東京")
        with tempfile.TemporaryDirectory() as directory:
            station_dir = Path(directory)
            file = station_dir / "station-1.json"
            MODULE.dump_json(file, {
                "years": {"2025": {"max": [12, 8, 9], "min": [1, 0, 1]}},
                "current_year": {
                    "year": 2026, "latest_date": "2026-12-30",
                    "max": [11, 11.4, None], "min": [0, 2.3, None],
                },
            })
            MODULE.update_station_file(station, station_dir, {}, days, day_index, 2027, date(2027, 1, 1), False)
            rolled = MODULE.load_json(file)
            self.assertEqual(rolled["current_year"], {"year": 2027, "max": [None] * 3, "min": [None] * 3})
            self.assertEqual(rolled["years"]["2026"]["latest_date"], "2026-12-30")
            self.assertEqual(rolled["years"]["2026"]["max"], [11, 11.4, None])

            december = {12: {31: {"max": 7.8, "min": 4.1}}}
            self.assertEqual(
                MODULE.update_station_file(station, station_dir, december, days, day_index, 2026, date(2026, 12, 31), False),
                (True, "2026-12-31"),
            )
            january = {1: {1: {"max": 16.9, "min": 4.2}}}
            MODULE.update_station_file(station, station_dir, january, days, day_index, 2027, date(2027, 1, 2), False)
            self.assertEqual(
                MODULE.update_station_file(station, station_dir, december, days, day_index, 2026, date(2026, 12, 31), False),
                (False, "2026-12-31"),
            )
            saved = MODULE.load_json(file)
            self.assertEqual(saved["years"]["2026"]["max"], [11, 11.4, 7.8])
            self.assertEqual(saved["years"]["2026"]["min"], [0, 2.3, 4.1])
            self.assertEqual(saved["years"]["2025"], rolled["years"]["2025"])
            self.assertEqual(saved["current_year"]["latest_date"], "2027-01-01")
            self.assertEqual(saved["current_year"]["max"][0], 16.9)


if __name__ == "__main__":
    unittest.main()
