"""
Labelled synthetic data (CLAUDE.md rule 4).

Every generator here returns data that carries its own label, so results
derived from it can be identified as synthetic downstream:

- DataFrames get ``df.attrs["synthetic"] = True`` and a human-readable
  ``df.attrs["source"]`` describing how they were generated.
- Scripts that use synthetic data call ``print_synthetic_banner`` so the
  label also appears in their output.

Use ``is_synthetic`` to check a DataFrame.
"""

import numpy as np
import pandas as pd


SYNTHETIC_ATTR = "synthetic"
SOURCE_ATTR = "source"


def label_synthetic(
    frame: pd.DataFrame,
    description: str,
) -> pd.DataFrame:
    """Mark ``frame`` as synthetic, in place, and return it."""

    if not description.strip():
        raise ValueError("A synthetic-data description is required.")

    frame.attrs[SYNTHETIC_ATTR] = True
    frame.attrs[SOURCE_ATTR] = f"SYNTHETIC: {description}"

    return frame


def is_synthetic(frame: pd.DataFrame) -> bool:
    return bool(frame.attrs.get(SYNTHETIC_ATTR, False))


def synthetic_normal_returns(
    *,
    assets: dict[str, tuple[float, float]],
    observations: int,
    seed: int,
    start: str | None = None,
    freq: str = "B",
) -> pd.DataFrame:
    """
    SYNTHETIC i.i.d. normal daily returns, one column per asset.

    ``assets`` maps column name to (daily mean, daily volatility), both in
    decimals. Columns are drawn in the order given, one column at a time,
    from a single ``np.random.default_rng(seed)``, so the output is
    reproducible and independent of pandas internals.

    ``start`` gives a date index (``pd.date_range(start, periods, freq)``).
    Without it the index is a plain RangeIndex.
    """

    if not assets:
        raise ValueError("At least one asset is required.")

    if observations <= 0:
        raise ValueError("Observations must be positive.")

    for name, (_, volatility) in assets.items():
        if volatility < 0:
            raise ValueError(
                f"Volatility for {name} must be non-negative."
            )

    rng = np.random.default_rng(seed)

    data = {
        name: rng.normal(mean, volatility, observations)
        for name, (mean, volatility) in assets.items()
    }

    index = (
        pd.date_range(start=start, periods=observations, freq=freq)
        if start is not None
        else None
    )

    frame = pd.DataFrame(data, index=index)

    description = (
        f"i.i.d. normal daily returns, seed={seed}, "
        f"{observations} observations, "
        + ", ".join(
            f"{name}(mu={mean}, sigma={volatility})"
            for name, (mean, volatility) in assets.items()
        )
    )

    return label_synthetic(frame, description)


def synthetic_banner(what: str) -> str:
    line = "!" * 65

    return (
        f"{line}\n"
        f"SYNTHETIC DATA: {what}\n"
        f"Results below are NOT derived from real market data.\n"
        f"{line}"
    )


def print_synthetic_banner(what: str) -> None:
    print(synthetic_banner(what))
