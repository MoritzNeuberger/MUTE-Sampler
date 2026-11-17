from __future__ import annotations

# Fixed in the source and not exposed to the user. The charge ratio comes from
# the MUSUN source, which draws a negative muon with probability 1 / 2.38.

_CHARGE_RATIO = 1.38
_CHUNK_SIZE = 100000

_volume = "sphere"
_radius = 1000.0
_dimensions = (1000.0, 1000.0, 1000.0)
_azimuth_offset = 0.0
_n_sample = 1000000
_seed = 0

_accepted_volumes = ["sphere", "cuboid"]


def set_volume(volume):
    """Set the sampling surface to "sphere" or "cuboid"."""

    global _volume

    assert (
        volume in _accepted_volumes
    ), '"{0}" is not a valid volume. Use "sphere" or "cuboid".'.format(volume)

    _volume = volume


def get_volume():
    """Return the shape of the sampling surface."""

    return _volume


def set_radius(radius):
    """Set the radius of the sampling sphere in [cm]."""

    global _radius

    assert radius > 0, "radius must be positive."

    _radius = float(radius)


def get_radius():
    """Return the radius of the sampling sphere in [cm]."""

    return _radius


def set_dimensions(dimensions):
    """Set the (x, y, z) side lengths of the sampling cuboid in [cm]."""

    global _dimensions

    assert len(dimensions) == 3, "dimensions must have three elements."
    assert all(d > 0 for d in dimensions), "All dimensions must be positive."

    _dimensions = tuple(float(d) for d in dimensions)


def get_dimensions():
    """Return the side lengths of the sampling cuboid in [cm]."""

    return _dimensions


def set_azimuth_offset(azimuth_offset):
    """Set the angle in [degrees] added to the map azimuth to give the simulation one."""

    global _azimuth_offset

    _azimuth_offset = float(azimuth_offset)


def get_azimuth_offset():
    """Return the rotation from map azimuth to simulation azimuth in [degrees]."""

    return _azimuth_offset


def set_n_sample(n_sample):
    """
    Set the number of muons to generate.

    This is not mtc.set_n_muon(), which is the number of muons PROPOSAL
    propagates to build a survival probability tensor.
    """

    global _n_sample

    assert n_sample > 0, "n_sample must be positive."

    _n_sample = int(n_sample)


def get_n_sample():
    """Return the number of muons to generate."""

    return _n_sample


def set_seed(seed):
    """Set the seed of the random number generator."""

    global _seed

    _seed = int(seed)


def get_seed():
    """Return the seed of the random number generator."""

    return _seed


def clear():
    """Reset all of the values set in mute_sampler to their defaults."""

    global _volume
    global _radius
    global _dimensions
    global _azimuth_offset
    global _n_sample
    global _seed

    _volume = "sphere"
    _radius = 1000.0
    _dimensions = (1000.0, 1000.0, 1000.0)
    _azimuth_offset = 0.0
    _n_sample = 1000000
    _seed = 0
