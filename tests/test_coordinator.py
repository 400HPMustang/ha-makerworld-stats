"""Regression tests for MakerWorld coordinator failure handling.

Run from the repository root in a Home Assistant Python environment:
    python -m unittest discover -s tests -v

All HTTP responses, persistence and HA event delivery are mocked.
"""
from __future__ import annotations

import asyncio
from datetime import datetime, timezone
from email.utils import format_datetime
from types import SimpleNamespace
import unittest
from unittest.mock import AsyncMock, Mock, patch

from homeassistant.exceptions import ConfigEntryAuthFailed
from homeassistant.helpers.update_coordinator import UpdateFailed

from custom_components.makerworld import coordinator as mw


class FakeResponse:
    def __init__(self, status=200, payload=None, headers=None):
        self.status = status
        self.payload = payload
        self.headers = headers or {}

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False

    async def json(self, **kwargs):
        return self.payload


class FakeSession:
    def __init__(self, *responses):
        self.get = Mock(side_effect=responses)

    async def __aenter__(self):
        return self

    async def __aexit__(self, *exc):
        return False


def model(design_id, downloads=10):
    return {
        "designId": str(design_id),
        "title": f"Model {design_id}",
        "download": downloads,
        "like": 2,
        "print": 3,
        "boost": 1,
    }


def make_coordinator(*, previous=None, watched=(), monitor_all=False):
    # Exercise the real coordinator methods without starting HA's scheduler.
    c = object.__new__(mw.MakerWorldDataUpdateCoordinator)
    c.hass = SimpleNamespace(bus=SimpleNamespace(async_fire=Mock()))
    c.entry = SimpleNamespace(
        data={mw.CONF_MONITOR_ALL_MODELS: monitor_all},
        options={mw.CONF_WATCHED_MODELS: list(watched)},
    )
    c.token = "test-only"
    c.data = {"models": previous or {}}
    c._fetch_semaphore = asyncio.Semaphore(mw.MAX_CONCURRENT_MODEL_FETCHES)
    c._point_history = []
    c._gift_card_target = 490
    c._gift_card_value = 40
    c._currency = "$ - USA"
    c._async_ensure_store_loaded = AsyncMock()
    c._async_save_store = AsyncMock()
    c._async_fetch_published_boosts = AsyncMock(return_value={})
    return c


class RetryAfterTests(unittest.TestCase):
    def test_delay_seconds(self):
        self.assertEqual(mw.MakerWorldDataUpdateCoordinator._retry_after_seconds("8"), 8)

    def test_missing_or_invalid_header(self):
        for value in (None, "", "not-a-date"):
            with self.subTest(value=value):
                self.assertEqual(mw.MakerWorldDataUpdateCoordinator._retry_after_seconds(value), 2)

    def test_http_date(self):
        with patch.object(mw.time, "time", return_value=1000000):
            date = format_datetime(datetime.fromtimestamp(1000012, timezone.utc), usegmt=True)
            self.assertEqual(mw.MakerWorldDataUpdateCoordinator._retry_after_seconds(date), 12)

    def test_past_date(self):
        with patch.object(mw.time, "time", return_value=1000000):
            date = format_datetime(datetime.fromtimestamp(999999, timezone.utc), usegmt=True)
            self.assertEqual(mw.MakerWorldDataUpdateCoordinator._retry_after_seconds(date), 0)


class FetchDesignTests(unittest.IsolatedAsyncioTestCase):
    async def test_success_without_retry(self):
        c = make_coordinator()
        session = FakeSession(FakeResponse(payload={"data": {"id": 1, "downloadCount": 12}}))
        with patch.object(mw.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            result = await c._async_fetch_design(session, "1", {})
        self.assertEqual(result["download"], 12)
        self.assertEqual(session.get.call_count, 1)
        sleep.assert_not_awaited()

    async def test_rate_limit_then_success(self):
        c = make_coordinator()
        session = FakeSession(
            FakeResponse(429, headers={"Retry-After": "7"}),
            FakeResponse(payload={"data": {"id": 1, "downloadCount": 12}}),
        )
        with patch.object(mw.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            result = await c._async_fetch_design(session, "1", {})
        self.assertEqual(result["download"], 12)
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_awaited_once_with(7.0)

    async def test_repeated_rate_limit_stops_after_one_retry(self):
        c = make_coordinator()
        session = FakeSession(FakeResponse(429), FakeResponse(429))
        with patch.object(mw.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            self.assertIsNone(await c._async_fetch_design(session, "1", {}))
        self.assertEqual(session.get.call_count, 2)
        sleep.assert_awaited_once_with(2.0)

    async def test_long_retry_after_is_not_retried_early(self):
        c = make_coordinator()
        session = FakeSession(FakeResponse(429, headers={"Retry-After": "120"}))
        with patch.object(mw.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            self.assertIsNone(await c._async_fetch_design(session, "1", {}))
        self.assertEqual(session.get.call_count, 1)
        sleep.assert_not_awaited()

    async def test_non_retryable_status(self):
        c = make_coordinator()
        session = FakeSession(FakeResponse(500))
        with patch.object(mw.asyncio, "sleep", new_callable=AsyncMock) as sleep:
            self.assertIsNone(await c._async_fetch_design(session, "1", {}))
        self.assertEqual(session.get.call_count, 1)
        sleep.assert_not_awaited()

    async def test_concurrent_requests_are_bounded(self):
        c = make_coordinator()
        active = peak = 0
        release = asyncio.Event()
        at_limit = asyncio.Event()

        class BlockingResponse(FakeResponse):
            async def __aenter__(self):
                nonlocal active, peak
                active += 1
                peak = max(peak, active)
                if active == mw.MAX_CONCURRENT_MODEL_FETCHES:
                    at_limit.set()
                return self

            async def json(self, **kwargs):
                await release.wait()
                return {"data": {"downloadCount": 12}}

            async def __aexit__(self, *exc):
                nonlocal active
                active -= 1
                return False

        session = SimpleNamespace(get=Mock(side_effect=lambda *a, **kw: BlockingResponse()))
        tasks = [
            asyncio.create_task(c._async_fetch_design(session, str(i), {}))
            for i in range(mw.MAX_CONCURRENT_MODEL_FETCHES + 3)
        ]
        try:
            await asyncio.wait_for(at_limit.wait(), timeout=2)
            await asyncio.sleep(0)
            self.assertEqual(session.get.call_count, mw.MAX_CONCURRENT_MODEL_FETCHES)
        finally:
            release.set()
            results = await asyncio.gather(*tasks)
        self.assertEqual(peak, mw.MAX_CONCURRENT_MODEL_FETCHES)
        self.assertTrue(all(r and r["download"] == 12 for r in results))


class UpdateDataTests(unittest.IsolatedAsyncioTestCase):
    async def test_auth_errors_propagate(self):
        for status in (401, 403):
            with self.subTest(status=status):
                c = make_coordinator()
                with patch.object(mw.aiohttp, "ClientSession", return_value=FakeSession(FakeResponse(status))):
                    with self.assertRaises(ConfigEntryAuthFailed):
                        await c._async_update_data()

    async def test_other_profile_errors_remain_update_failures(self):
        c = make_coordinator()
        with patch.object(mw.aiohttp, "ClientSession", return_value=FakeSession(FakeResponse(500))):
            with self.assertRaises(UpdateFailed):
                await c._async_update_data()

    async def test_partial_failure_preserves_previous_model(self):
        old = model("1", 42)
        c = make_coordinator(previous={"1": old}, watched=("1", "2", "3"))
        c._async_fetch_design = AsyncMock(side_effect=[None, model("2", 17), RuntimeError("network")])
        session = FakeSession(FakeResponse(payload={"data": {"point": 492}}))
        with patch.object(mw.aiohttp, "ClientSession", return_value=session):
            result = await c._async_update_data()
        self.assertEqual(result["models"]["1"]["download"], 42)
        self.assertEqual(result["models"]["2"]["download"], 17)
        self.assertNotIn("3", result["models"])
        self.assertNotIn("rank", old)
        c.hass.bus.async_fire.assert_not_called()

    async def test_first_refresh_failure_without_fallback(self):
        c = make_coordinator(watched=("1",))
        c._async_fetch_design = AsyncMock(return_value=None)
        with patch.object(mw.aiohttp, "ClientSession", return_value=FakeSession(FakeResponse(payload={"data": {"point": 492}}))):
            result = await c._async_update_data()
        self.assertEqual(result["models"], {})

    async def test_discovered_models_count_toward_timeout(self):
        # 54 discovered models, no manual IDs: 11 batches at 5 requests.
        discovered = [model(str(i)) for i in range(54)]
        c = make_coordinator(monitor_all=True)
        c._async_fetch_design = AsyncMock(side_effect=lambda session, mid, headers: model(mid))
        session = FakeSession(FakeResponse(payload={"data": {"point": 492}}))
        timeout = asyncio.timeout(60)
        with (
            patch.object(mw.aiohttp, "ClientSession", return_value=session),
            patch.object(mw, "async_fetch_uploaded_models", new=AsyncMock(return_value=discovered)),
            patch.object(mw.asyncio, "timeout", return_value=timeout),
            patch.object(timeout, "reschedule", wraps=timeout.reschedule) as reschedule,
        ):
            result = await c._async_update_data()
        self.assertEqual(len(result["models"]), 54)
        self.assertEqual(c._async_fetch_design.await_count, 54)
        deadline = reschedule.call_args.args[0]
        self.assertAlmostEqual(deadline - asyncio.get_running_loop().time(), 665, delta=2)

    async def test_points_redemption_does_not_erase_velocity(self):
        c = make_coordinator()
        c._point_history = [[0, 480], [86400, 500], [172800, 10], [259200, 40]]
        metrics = c._compute_reward_metrics(40)
        self.assertEqual(metrics["points_velocity"], 16.67)
        self.assertEqual(metrics["points_to_next_card"], 450)
        self.assertNotEqual(metrics["days_to_next_card"], "Waiting for points...")


if __name__ == "__main__":
    unittest.main()
