"""Settings: where things live, and what each stall's file looks like.

The stalls are described in stalls.toml at the top of the repo. Keys and
the notify address come from the environment (in the nightly job they are
repository secrets).
"""

import os
import tomllib
from dataclasses import dataclass
from pathlib import Path

HOME_CURRENCY = "EUR"


class ConfigError(Exception):
    pass


@dataclass(frozen=True)
class Stall:
    slug: str
    name: str
    owner: str
    currency: str
    delimiter: str
    date_format: str
    decimal: str
    amount_is: str  # "total" or "unit"
    date_column: str
    item_column: str
    qty_column: str
    amount_column: str
    encoding: str = "utf-8-sig"


@dataclass(frozen=True)
class Settings:
    root: Path
    rates_key: str
    notify_url: str
    notify_token: str

    @property
    def inbox(self):
        return self.root / "inbox"

    @property
    def data(self):
        return self.root / "data"

    @property
    def reports(self):
        return self.root / "reports"

    @property
    def database(self):
        return self.data / "tally.db"


def load_settings(root, env=None):
    env = os.environ if env is None else env
    return Settings(
        root=Path(root),
        rates_key=env.get("TALLY_RATES_KEY", ""),
        notify_url=env.get("TALLY_NOTIFY_URL", ""),
        notify_token=env.get("TALLY_NOTIFY_TOKEN", ""),
    )


def load_stalls(path):
    try:
        with open(path, "rb") as fh:
            raw = tomllib.load(fh)
    except FileNotFoundError:
        raise ConfigError(f"no stall file at {path}")
    except tomllib.TOMLDecodeError as exc:
        raise ConfigError(f"{path}: {exc}")

    stalls = []
    for slug, table in raw.items():
        try:
            stall = Stall(slug=slug, **table)
        except TypeError as exc:
            raise ConfigError(f"stall {slug}: {exc}")
        if stall.amount_is not in ("total", "unit"):
            raise ConfigError(f"stall {slug}: amount_is must be total or unit")
        stalls.append(stall)
    if not stalls:
        raise ConfigError(f"{path} lists no stalls")
    return stalls
