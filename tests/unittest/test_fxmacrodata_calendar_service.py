"""
Unit tests for the FXMacroData release-calendar service.
"""

import os
import unittest
from unittest.mock import Mock, patch

from harvest.services import FXMacroDataCalendarService

PLACEHOLDER_KEY = "test-placeholder-key"


def _response(events: list[dict]) -> Mock:
    """Build a fake requests response carrying the given calendar rows."""
    response = Mock()
    response.raise_for_status.return_value = None
    response.json.return_value = {"data": events}
    return response


class TestFXMacroDataCalendarService(unittest.TestCase):
    """Request construction and filtering for FXMacroDataCalendarService."""

    def _fetch(
        self,
        env: dict[str, str],
        events: list[dict] | None = None,
        limit: int = 50,
        min_tier: int | None = 2,
    ):
        """Run the sync fetch with requests.get mocked; return (rows, mock)."""
        service = FXMacroDataCalendarService()
        with (
            patch.dict(os.environ, env, clear=True),
            patch(
                "harvest.services.fxmacrodata_calendar_service.requests.get",
                return_value=_response(events or []),
            ) as get,
        ):
            rows = service._fetch_release_calendar_sync("USD", limit, min_tier)
        return rows, get

    def test_api_key_sent_in_header_not_url(self):
        """The key is sent as X-API-Key and never in the URL or params."""
        _, get = self._fetch({"FXMACRODATA_API_KEY": PLACEHOLDER_KEY})
        get.assert_called_once()
        args, kwargs = get.call_args
        self.assertEqual(args[0], "https://api.fxmacrodata.com/v1/calendar/usd")
        self.assertEqual(kwargs["headers"], {"X-API-Key": PLACEHOLDER_KEY})
        self.assertNotIn("api_key", kwargs["params"])
        self.assertNotIn(PLACEHOLDER_KEY, args[0])
        self.assertNotIn(PLACEHOLDER_KEY, str(kwargs["params"]))

    def test_no_key_sends_no_auth_header(self):
        """Without a key the request carries no auth header (USD is keyless)."""
        _, get = self._fetch({})
        kwargs = get.call_args.kwargs
        self.assertEqual(kwargs["headers"], {})
        self.assertEqual(kwargs["params"], {"limit": "50"})

    def test_limit_clamped_and_tier_filtered(self):
        """limit is clamped to 100 and rows above min_tier are dropped."""
        events = [
            {"release": "cpi", "market_tier": 1},
            {"release": "minor", "market_tier": 3},
            {"release": "untiered"},
        ]
        rows, get = self._fetch({}, events, limit=500, min_tier=2)
        self.assertEqual(get.call_args.kwargs["params"], {"limit": "100"})
        self.assertEqual([row["release"] for row in rows], ["cpi"])


if __name__ == "__main__":
    unittest.main()
