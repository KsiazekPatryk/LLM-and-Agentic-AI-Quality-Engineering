from pathlib import Path
import pytest
from dotenv import load_dotenv

from synthetic_data.scenarios import make_plans


@pytest.fixture
def plans():
    return make_plans(seed=42)


# Optional local configuration only. Ordinary tests never make API requests.
load_dotenv(Path(__file__).resolve().parents[1] / ".env", override=False)
