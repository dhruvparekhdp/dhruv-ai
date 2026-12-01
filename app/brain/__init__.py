"""Brain Core: continuity, reviewable memory, and bounded routing.

Telemetry, semantic memory, and mission state stay separate stores. This
package reads them and writes only its own tables.
"""

from app.brain.candidates import init_db as init_candidates
from app.brain.episodes import init_db as init_episodes
from app.brain.procedures import init_db as init_procedures


def init_db() -> None:
    init_candidates()
    init_episodes()
    init_procedures()
