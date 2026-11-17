"""Matplotlib style: Paul Tol colors, small type for column-width figures.

Copy this file next to the notebooks that use it, then:

    import mnplotstyle as mps
    plt.style.use(mps.STYLE)
    c = mps.cset("bright")
"""

from __future__ import annotations

import warnings
from pathlib import Path

import matplotlib.pyplot as plt

# tol_colors calls set_bad on every colormap it builds, which matplotlib now
# warns about. It does this at import, and again on every lookup, because the
# mapping returns a fresh copy each time. The call is theirs, not ours, so hide
# that one warning and let every other one through.
_SET_BAD = dict(
    action="ignore", message=".*set_bad.*", category=PendingDeprecationWarning
)

with warnings.catch_warnings():
    warnings.filterwarnings(**_SET_BAD)
    import tol_colors

__all__ = [
    "STYLE",
    "cset",
    "cmap",
    "figsize",
    "save",
    "PRLSingleCol",
    "PRLDoubleCol",
    "ElsevierSingleCol",
    "ElsevierDoubleCol",
    "Beamer169SingleCol",
    "Beamer169DoubleCol",
]

# ---------------------------------------------------------------------------
# figure sizes
# ---------------------------------------------------------------------------
# Column widths in inches, as the journals specify them.

PRLSingleCol = (3.386, 2.5395)
PRLDoubleCol = (2 * 3.386, 2.5395)
ElsevierSingleCol = (3.543, 2.657)
ElsevierDoubleCol = (2 * 3.543, 2.657)
Beamer169SingleCol = (2.756, 0.9 * 3.16)
Beamer169DoubleCol = (2 * 2.756, 0.9 * 3.16)


# ---------------------------------------------------------------------------
# Paul Tol palettes
# ---------------------------------------------------------------------------
# tol_colors changed its API in 2.0. These two functions work with both.


def cset(name: str = "bright"):
    """Return a Paul Tol qualitative color set. Access colors by name: c.red.

    Set names use "_" in tol-colors 2.x and "-" in 1.x. Both spellings work here.

    Note that "bright" has no black in 2.x. Use the matplotlib color "black".
    """
    try:
        return tol_colors.colorsets[name.replace("-", "_")]
    except AttributeError:
        return tol_colors.tol_cset(name.replace("_", "-"))


def cmap(name: str = "sunset"):
    """Return a Paul Tol colormap."""
    with warnings.catch_warnings():
        warnings.filterwarnings(**_SET_BAD)
        try:
            return tol_colors.colormaps[name]
        except AttributeError:
            return tol_colors.tol_cmap(name)


# ---------------------------------------------------------------------------
# the style
# ---------------------------------------------------------------------------

STYLE = {
    "savefig.dpi": 1000,
    "figure.dpi": 300,
    "figure.constrained_layout.use": True,
    # 8 pt keeps labels legible when the figure goes into a column at its true
    # width. Scaling a figure in LaTeX is what makes text too small to read.
    "font.size": 8,
    "axes.titlesize": 8,
    "axes.labelsize": 8,
    "xtick.labelsize": 8,
    "ytick.labelsize": 8,
    "legend.fontsize": 8,
    "legend.frameon": False,
    "legend.fancybox": False,
    "axes.titlelocation": "left",
    "xaxis.labellocation": "right",
    "yaxis.labellocation": "top",
    # A dotted grey grid reads under the data instead of competing with it.
    "axes.grid": True,
    "grid.color": "grey",
    "grid.linestyle": ":",
    "grid.alpha": 0.5,
    # Anything plotted without a named color stays on the Tol palette.
    "axes.prop_cycle": plt.cycler("color", list(cset("bright"))),
}


# ---------------------------------------------------------------------------
# helpers
# ---------------------------------------------------------------------------


def figsize(base=PRLSingleCol, ratio: float | None = None) -> tuple[float, float]:
    """Return a figure size in inches. ratio is height/width; None keeps the default."""
    if ratio is None:
        return tuple(base)
    return (base[0], base[0] * ratio)


def save(fig, name: str, directory: str | Path = "figs", tight: bool = True) -> Path:
    """Write the figure as a PNG. Return its path.

    Set tight=False to keep the exact figure width. bbox_inches="tight" crops to
    the content and changes the width, which breaks a match to a column width.
    """
    directory = Path(directory)
    directory.mkdir(parents=True, exist_ok=True)
    kwargs = {"bbox_inches": "tight"} if tight else {}
    path = directory / f"{name}.png"
    fig.savefig(path, **kwargs)
    return path
