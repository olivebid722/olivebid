"""The demonstration feed — a static portal served from ``data/seed/pages``.

Mechanically identical to :class:`FixtureConnector`; everything it does is
inherited. What differs is **where it reads from, and what that means**.

``fixture`` points at ``tests/fixtures/pages``. Runtime images exclude
``tests/``, so it reports ``fixtures_unavailable`` outside a dev checkout, and
the health screen says as much. That is correct for a test double and useless
for a demonstration: a source that is unavailable in the image is not a source
anyone can show.

``seed`` points at ``data/seed/``, which ships with the application and is
mounted read-only into every container. The brief allows detection from
"public datasets, simulated feeds, or structured inputs"; this is the
simulated feed, and it is part of the product rather than part of the test
suite.

The two are kept apart rather than merged because they answer to different
masters. Tests need their pages frozen — changing one to improve a demo would
break assertions that have nothing to do with the demo. The seed corpus needs
to grow whenever the service catalogue does. Sharing a directory would couple
those two pressures, and the test fixtures would lose every argument.

Content and provenance live in ``scripts/build_seed_feed.py``.
"""

from __future__ import annotations

from pathlib import Path

from app.connectors.fixture.connector import FixtureConnector
from app.connectors.registry import register
from app.core.config import BACKEND_ROOT
from app.core.exceptions import SourceUnavailableError

__all__ = ["SeedConnector"]

#: Used when a config omits ``fixtures_dir``. Spelled out rather than inherited
#: so that a seed connector never silently falls back to the *test* pages — the
#: failure would look like a working demo serving the wrong corpus, which is
#: worse than a connector that refuses to start.
_DEFAULT_DIR = "data/seed/pages"


@register("seed")
class SeedConnector(FixtureConnector):
    """Reads the demonstration corpus instead of the test fixtures."""

    @classmethod
    def fixtures_dir(cls, config) -> Path:
        return (BACKEND_ROOT / (config.get("fixtures_dir") or _DEFAULT_DIR)).resolve()

    async def setup(self) -> None:
        await super().setup()
        # `FixtureConnector.setup` falls back to the TEST pages when the key is
        # absent. In a dev checkout that directory exists, so the fallback
        # succeeds and quietly serves the wrong corpus — a demo running on test
        # data, with nothing anywhere saying so. Re-resolving through this
        # class's own default turns that into a refusal at startup.
        #
        # (`self.config` is a `ConnectorConfig`, not a dict: it exposes `get`
        # and no `setdefault`, so the default belongs here rather than mutated
        # into the config.)
        self._fixtures_dir = self.fixtures_dir(self.config)
        if not self._fixtures_dir.is_dir():
            raise SourceUnavailableError(
                "Seed corpus directory does not exist. "
                "Run `python scripts/build_seed_feed.py` from `backend/`.",
                connector=self.key,
                context={"path": str(self._fixtures_dir)},
            )
