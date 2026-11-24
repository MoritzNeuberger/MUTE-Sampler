"""Sample underground muons from MUTE predictions."""

from importlib.metadata import version as _version

from mute_sampler.output import write
from mute_sampler.sampling import Muons, calc_u_ang_weights, sample_u_muons

__version__ = _version("mute_sampler")

__all__ = [
    "Muons",
    "__version__",
    "calc_u_ang_weights",
    "sample_u_muons",
    "write",
]
