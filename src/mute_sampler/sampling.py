from __future__ import annotations

from collections import namedtuple

import numpy as np

Muons = namedtuple(
    "Muons",
    (
        "position",
        "direction",
        "energy",
        "pdg",
        "zenith",
        "azimuthal",
        "slant_depth",
        "normalisation",
        "live_time",
    ),
)

Muons.__doc__ = """A sampled set of muons, and what is needed to normalise them."""
Muons.position.__doc__ = "Start position on the sampling surface, (n, 3) in [cm]."
Muons.direction.__doc__ = "Travel direction, (n, 3), a downward unit vector."
Muons.energy.__doc__ = "Kinetic energy, (n,) in [MeV]."
Muons.pdg.__doc__ = "PDG code, (n,). 13 for mu- and -13 for mu+."
Muons.zenith.__doc__ = "Zenith angle arrived from, (n,) in [degrees], 0 is vertical."
Muons.azimuthal.__doc__ = "Azimuth arrived from, (n,) in [degrees], simulation frame."
Muons.slant_depth.__doc__ = "Slant depth traversed, (n,) in [km.w.e.]."
Muons.normalisation.__doc__ = "Rate through the sampling surface, in [s^-1]."
Muons.live_time.__doc__ = "Live time in [s] for this many muons."


_MAX_SLANT_DEPTH = 14.0
_LOG_ZERO = -800.0


# Tables


def _slant_depths_flat(zenith, azimuthal, vertical_depth):
    """Return the slant depth in [km.w.e.] under a flat overburden."""

    cos_zenith = np.cos(np.radians(np.asarray(zenith, dtype=float)))

    with np.errstate(divide="ignore", invalid="ignore"):
        slant_depths = float(vertical_depth) / cos_zenith

    slant_depths = np.nan_to_num(slant_depths, nan=0.0, posinf=0.0, neginf=0.0)
    slant_depths[slant_depths > _MAX_SLANT_DEPTH] = 0.0

    return np.repeat(slant_depths[:, None], len(np.asarray(azimuthal)), axis=1)


def _calc_tables(force=False, **kwargs):
    """
    Return the angular grid and the two tables the sampler reads.

    The result is (zenith, azimuthal, slant_depths, intensities), with the
    angles in [degrees], the slant depths in [km.w.e.] and the intensities in
    [(cm^2 s sr)^-1]. A flat overburden fills the same tables as a mountain,
    with every azimuth column identical.
    """

    import mute.constants as mtc
    import mute.underground as mtu

    if mtc.get_overburden() == "mountain":
        zenith = np.asarray(mtc.mountain.zenith, dtype=float)
        azimuthal = np.asarray(mtc.mountain.azimuthal, dtype=float)
        slant_depths = np.asarray(mtc.mountain.slant_depths, dtype=float)
        intensities = mtu.calc_u_intensities(method="dd", force=force, **kwargs)

    else:
        zenith = np.asarray(mtc.angles, dtype=float)
        azimuthal = np.arange(360.0)
        slant_depths = _slant_depths_flat(zenith, azimuthal, mtc.get_vertical_depth())
        intensities = np.repeat(
            np.asarray(
                mtu.calc_u_intensities(
                    method="sd", angles=zenith, force=force, **kwargs
                ),
                dtype=float,
            )[:, None],
            len(azimuthal),
            axis=1,
        )

    intensities = np.where(slant_depths > 0.0, np.nan_to_num(intensities), 0.0)

    return zenith, azimuthal, slant_depths, intensities


def _calc_a_perp(zenith, azimuthal, volume, radius=None, dimensions=None):
    """
    Return the projected area in [cm^2] of the sampling surface.

    The result has shape (len(zenith), len(azimuthal)), with the angles in
    [degrees].
    """

    zenith = np.radians(np.asarray(zenith, dtype=float))[:, None]
    azimuthal = np.radians(np.asarray(azimuthal, dtype=float))[None, :]

    if volume == "sphere":
        if radius is None:
            raise ValueError("A sphere needs a radius.")

        return np.full(
            (zenith.shape[0], azimuthal.shape[1]), np.pi * float(radius) ** 2
        )

    if volume == "cuboid":
        if dimensions is None:
            raise ValueError("A cuboid needs dimensions.")

        x, y, z = (float(d) for d in dimensions)

        return (
            y * z * np.abs(np.sin(zenith) * np.cos(azimuthal))
            + x * z * np.abs(np.sin(zenith) * np.sin(azimuthal))
            + x * y * np.abs(np.cos(zenith) * np.ones_like(azimuthal))
        )

    raise ValueError(f'"{volume}" is not a valid volume. Use "sphere" or "cuboid".')


def calc_u_ang_weights(force=False, **kwargs):
    """
    Calculate the angular sampling weights in units of [(s sr)^-1].

    The weight of a grid point is the underground intensity multiplied by the
    projected area of the sampling surface. The integral of the weights over
    the solid angle is the rate through that volume.

    Returns
    -------
    zenith : NumPy ndarray
        The zenith angles of the grid in [degrees].

    azimuthal : NumPy ndarray
        The azimuthal angles of the grid in [degrees].

    slant_depths : NumPy ndarray
        The slant depths in [km.w.e.], of shape (len(zenith), len(azimuthal)).

    weights : NumPy ndarray
        The weights in [(s sr)^-1], of the same shape. The projected area is
        in [cm^2] and the intensity in [(cm^2 s sr)^-1], so the area cancels.
    """

    import mute_sampler.constants as mtsc

    zenith, azimuthal, slant_depths, intensities = _calc_tables(force=force, **kwargs)

    a_perp = _calc_a_perp(
        zenith,
        azimuthal + mtsc.get_azimuth_offset(),
        mtsc.get_volume(),
        radius=mtsc.get_radius(),
        dimensions=mtsc.get_dimensions(),
    )

    return zenith, azimuthal, slant_depths, intensities * a_perp


def _solid_angles(zenith, azimuthal):
    """Return the solid angle in [sr] of every cell of the angular grid."""

    cos_zenith = np.cos(np.radians(np.asarray(zenith, dtype=float)))
    azimuthal = np.radians(np.asarray(azimuthal, dtype=float))

    d_cos_zenith = -np.diff(cos_zenith)
    d_azimuthal = np.diff(np.append(azimuthal, azimuthal[0] + 2.0 * np.pi))

    return d_cos_zenith[:, None] * d_azimuthal[None, :]


def _calc_normalisation(zenith, azimuthal, weights):
    """
    Return the integral of the weights over the solid angle in [s^-1].

    The density is bilinear between the grid points, so the integral over a cell
    is the mean of its four corner values times its solid angle. This is the
    same density the sampler draws from.
    """

    corners = 0.25 * (
        weights[:-1, :]
        + weights[1:, :]
        + np.roll(weights[:-1, :], -1, axis=1)
        + np.roll(weights[1:, :], -1, axis=1)
    )

    return float(np.sum(corners * _solid_angles(zenith, azimuthal)))


# Inverse transform sampling


def _pick_bin(cumulative, content, u):
    """Return the bin each `u` falls into, and how far into that bin it reaches."""

    filled = np.nonzero(content > 0.0)[0]

    if len(filled) == 0:
        raise ValueError("The density is zero everywhere, so it cannot be sampled.")

    target = np.asarray(u, dtype=float) * cumulative[-1]
    i = np.searchsorted(cumulative, target, side="right") - 1
    i = np.clip(i, filled[0], filled[-1])

    return i, target - cumulative[i]


def _sample_piecewise_linear(x, f, u):
    """
    Return samples drawn from a piecewise linear density by inverting its CDF.

    The density takes the values `f` at the points `x` and is linear between
    them, so the CDF is piecewise quadratic and the inverse is in closed form.
    `f` does not have to be normalised.
    """

    x = np.asarray(x, dtype=float)
    f = np.asarray(f, dtype=float)
    u = np.asarray(u, dtype=float)

    width = np.diff(x)
    content = 0.5 * (f[:-1] + f[1:]) * width
    cumulative = np.concatenate([[0.0], np.cumsum(content)])

    i, into = _pick_bin(cumulative, content, u)

    # Solve f_i s + (f_i+1 - f_i) s^2 / (2 h) = t for s in [0, h]
    # The form 2t / (b + sqrt(b^2 + 4 a t)) stays stable as a goes to zero

    h = width[i]
    b = f[i]
    a = (f[i + 1] - f[i]) / (2.0 * h)

    root = np.sqrt(np.maximum(b**2 + 4.0 * a * into, 0.0))
    denominator = b + root
    s = np.divide(
        2.0 * into, denominator, out=np.zeros_like(into), where=denominator > 0
    )

    return np.clip(x[i] + s, x[i], x[i + 1])


def _sample_log_linear(energies, f, u):
    """
    Return one energy in [MeV] per row, each drawn from the spectrum of that row.

    The logarithm of the spectrum is linear in energy, which is the
    interpolation MUTE itself uses, so the density is an exponential inside each
    bin and the inverse CDF is in closed form. Every row carries a separate
    spectrum, so a chunk of muons with different directions is handled at once.
    Bins that touch a zero hold no content, because the logarithm is undefined
    there. The spectra do not have to be normalised.
    """

    energies = np.asarray(energies, dtype=float)
    f = np.asarray(f, dtype=float)
    u = np.asarray(u, dtype=float)

    width = np.diff(energies)[None, :]
    f_low = f[:, :-1]
    f_high = f[:, 1:]
    filled = (f_low > 0.0) & (f_high > 0.0)

    with np.errstate(divide="ignore", invalid="ignore"):
        k = np.log(f_high / f_low) / width

    k = np.where(filled, k, 0.0)
    small = np.abs(k * width) < 1e-12

    content = np.where(small, f_low * width, (f_high - f_low) / np.where(small, 1.0, k))
    content = np.where(filled, content, 0.0)

    cumulative = np.concatenate(
        [np.zeros((len(f), 1)), np.cumsum(content, axis=1)], axis=1
    )

    if np.any(cumulative[:, -1] <= 0.0):
        raise ValueError("A sampled direction has an empty spectrum.")

    target = u * cumulative[:, -1]

    i = np.sum(cumulative[:, 1:] < target[:, None], axis=1)

    n_bin = content.shape[1]
    first = np.argmax(filled, axis=1)
    last = n_bin - 1 - np.argmax(filled[:, ::-1], axis=1)
    i = np.clip(i, first, last)

    rows = np.arange(len(f))
    into = target - cumulative[rows, i]
    k_i = k[rows, i]
    small_i = small[rows, i]
    f_i = f_low[rows, i]

    step = np.where(
        small_i,
        into / f_i,
        np.log1p(k_i * into / f_i) / np.where(small_i, 1.0, k_i),
    )

    return np.clip(energies[i] + step, energies[i], energies[i + 1])


# The three sampling steps


def _column_content(zenith, weights):
    """Return the content of each azimuth column, integrated over the zenith."""

    cos_zenith = np.cos(np.radians(zenith))

    return np.abs(np.trapezoid(weights, x=cos_zenith, axis=0))


def _sample_azimuthal(azimuthal, column_content, u):
    """Return azimuth angles in [degrees] drawn from the marginal."""

    x = np.append(azimuthal, azimuthal[0] + 360.0)
    f = np.append(column_content, column_content[0])

    return _sample_piecewise_linear(x, f, u)


def _sample_zenith(
    zenith, weights, column_content, azimuthal, sampled, u_pick, u_zenith
):
    """
    Return zenith angles in [degrees] drawn from the conditional at `sampled`.

    The conditional is a weighted sum of the two bracketing columns, so it is
    sampled by choosing one column and inverting it, and never has to be built.
    """

    x = np.append(azimuthal, azimuthal[0] + 360.0)
    index = np.clip(
        np.searchsorted(x, sampled, side="right") - 1, 0, len(azimuthal) - 1
    )
    alpha = (sampled - x[index]) / (x[index + 1] - x[index])

    n_azimuthal = len(azimuthal)
    low = index
    high = (index + 1) % n_azimuthal

    content_low = (1.0 - alpha) * column_content[low]
    content_high = alpha * column_content[high]
    total = content_low + content_high

    column = np.where(u_pick * total < content_low, low, high)

    cos_zenith = np.cos(np.radians(zenith))[::-1]
    reversed_weights = weights[::-1, :]

    sampled_cos = np.empty_like(u_zenith)

    for k in np.unique(column):
        in_column = column == k
        sampled_cos[in_column] = _sample_piecewise_linear(
            cos_zenith, reversed_weights[:, k], u_zenith[in_column]
        )

    return np.degrees(np.arccos(np.clip(sampled_cos, -1.0, 1.0)))


def _interpolate_slant_depths(zenith_grid, azimuthal_grid, table, zenith, azimuthal):
    """Return the slant depth in [km.w.e.] at each sampled direction."""

    import scipy.interpolate as sciint

    closed = np.append(azimuthal_grid, azimuthal_grid[0] + 360.0)
    wrapped = np.concatenate([table, table[:, :1]], axis=1)

    interpolator = sciint.RegularGridInterpolator(
        (zenith_grid, closed),
        wrapped,
        method="linear",
        bounds_error=False,
        fill_value=None,
    )

    return interpolator(np.column_stack([zenith, azimuthal]))


def _sample_energies(slant_depths, zenith, u, u_fluxes=None, force=False, **kwargs):
    """
    Return kinetic energies in [MeV] drawn from the spectrum at each direction.

    The spectrum is the MUTE flux tensor, interpolated linearly in the
    logarithm on the (slant depth, energy, zenith) grid, which makes the density
    an exponential inside each energy bin.
    """

    import mute.constants as mtc
    import mute.underground as mtu
    import scipy.interpolate as sciint

    import mute_sampler.constants as mtsc

    if u_fluxes is None:
        u_fluxes = mtu.calc_u_fluxes(full_tensor=True, force=force, **kwargs)

    u_fluxes = np.asarray(u_fluxes, dtype=float)
    log_fluxes = np.full(u_fluxes.shape, _LOG_ZERO)
    np.log(u_fluxes, out=log_fluxes, where=u_fluxes > 0.0)

    interpolator = sciint.RegularGridInterpolator(
        (mtc._SLANT_DEPTHS, mtc.ENERGIES, mtc.ANGLES_FOR_S_FLUXES),
        log_fluxes,
        method="linear",
        bounds_error=False,
        fill_value=_LOG_ZERO,
    )

    energies = mtc.ENERGIES
    n_energy = len(energies)
    sampled = np.empty(len(u))

    for start in range(0, len(u), mtsc._CHUNK_SIZE):
        stop = min(start + mtsc._CHUNK_SIZE, len(u))
        n_chunk = stop - start

        points = np.empty((n_chunk * n_energy, 3))
        points[:, 0] = np.repeat(slant_depths[start:stop], n_energy)
        points[:, 1] = np.tile(energies, n_chunk)
        points[:, 2] = np.repeat(zenith[start:stop], n_energy)

        spectra = np.exp(interpolator(points)).reshape(n_chunk, n_energy)

        sampled[start:stop] = _sample_log_linear(energies, spectra, u[start:stop])

    return sampled


# Start positions


def _directions(zenith, azimuthal):
    """Return downward unit direction vectors for angles in [degrees]."""

    zenith = np.radians(np.asarray(zenith, dtype=float))
    azimuthal = np.radians(np.asarray(azimuthal, dtype=float))

    return np.column_stack(
        [
            -np.sin(zenith) * np.cos(azimuthal),
            -np.sin(zenith) * np.sin(azimuthal),
            -np.cos(zenith) * np.ones_like(azimuthal),
        ]
    )


def _sample_positions(direction, volume, rng, radius=None, dimensions=None):
    """Return a start position in [cm] for each direction, on the sampling surface."""

    direction = np.asarray(direction, dtype=float)
    n_muon = direction.shape[0]

    if volume == "sphere":
        if radius is None:
            raise ValueError("A sphere needs a radius.")

        pivot = np.zeros_like(direction)
        pivot[np.arange(n_muon), np.argmin(np.abs(direction), axis=1)] = 1.0

        u_axis = np.cross(direction, pivot)
        u_axis /= np.linalg.norm(u_axis, axis=1)[:, None]
        v_axis = np.cross(direction, u_axis)

        r = float(radius) * np.sqrt(rng.random(n_muon))
        angle = 2.0 * np.pi * rng.random(n_muon)

        on_disc = (r * np.cos(angle))[:, None] * u_axis + (r * np.sin(angle))[
            :, None
        ] * v_axis

        back = np.sqrt(np.maximum(float(radius) ** 2 - r**2, 0.0))

        return on_disc - back[:, None] * direction

    if volume == "cuboid":
        if dimensions is None:
            raise ValueError("A cuboid needs dimensions.")

        half = np.asarray(dimensions, dtype=float) / 2.0

        face_area = np.array(
            [
                dimensions[1] * dimensions[2],
                dimensions[0] * dimensions[2],
                dimensions[0] * dimensions[1],
            ]
        )
        weights = face_area[None, :] * np.abs(direction)
        cumulative = np.cumsum(weights, axis=1)
        face = np.argmax(
            cumulative >= rng.random(n_muon)[:, None] * cumulative[:, -1:], axis=1
        )

        rows = np.arange(n_muon)
        position = (rng.random((n_muon, 3)) - 0.5) * 2.0 * half[None, :]
        position[rows, face] = -np.sign(direction[rows, face]) * half[face]

        return position

    raise ValueError(f'"{volume}" is not a valid volume. Use "sphere" or "cuboid".')


def sample_u_muons(force=False, **kwargs):
    """
    Sample underground muons from the MUTE underground flux.

    Parameters
    ----------
    force : bool
        If True, force the calculation of new matrices and the creation of new
        directories if required.

    Other Parameters
    ----------------
    u_fluxes : NumPy ndarray, optional
        An underground flux tensor of shape (28, 91, 20). Pass one to reuse it
        across calls, such as in a scan over a systematic.

    model : str in {"daemonflux", "mceq"}, optional (default: "daemonflux")
        The model to use to calculate surface fluxes. The four MCEq options
        below are rejected by daemonflux, which fixes the primary and
        interaction models itself.

    primary_model : str, optional (default: None)
        The primary cosmic ray flux model, such as "gsf", "h3a" or "gst3".

    interaction_model : str, optional (default: None)
        The hadronic interaction model, such as "sibyll23c" or "qgsjetii04".

    atmosphere : str, optional (default: None)
        "msis00" for seasonal variations, "corsika" otherwise.

    location : str or tuple, optional (default: None)
        A name such as "USStd", or a (latitude, longitude) pair in [degrees].

    month : str, optional (default: None)
        The month for which to calculate the surface fluxes.

    Returns
    -------
    muons : Muons
        The sampled muons. See :class:`Muons` for the fields, their units and
        the frame they are in.
    """

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    kwargs.setdefault("model", "daemonflux")

    zenith_grid, azimuthal_grid, slant_depth_table, weights = calc_u_ang_weights(
        force=force, **kwargs
    )

    normalisation = _calc_normalisation(zenith_grid, azimuthal_grid, weights)
    n_sample = mtsc.get_n_sample()
    rng = np.random.default_rng(mtsc.get_seed())

    u = rng.random((n_sample, 4))

    column_content = _column_content(zenith_grid, weights)

    azimuthal_map = _sample_azimuthal(azimuthal_grid, column_content, u[:, 0])
    zenith = _sample_zenith(
        zenith_grid,
        weights,
        column_content,
        azimuthal_grid,
        azimuthal_map,
        u[:, 1],
        u[:, 2],
    )

    slant_depth = _interpolate_slant_depths(
        zenith_grid, azimuthal_grid, slant_depth_table, zenith, azimuthal_map
    )

    energy = _sample_energies(slant_depth, zenith, u[:, 3], force=force, **kwargs)

    # The charge ratio is fixed, and MUTE carries no charge information

    pdg = np.where(rng.random(n_sample) < 1.0 / (1.0 + mtsc._CHARGE_RATIO), 13, -13)

    azimuthal = np.mod(azimuthal_map + mtsc.get_azimuth_offset(), 360.0)
    direction = _directions(zenith, azimuthal)
    position = _sample_positions(
        direction,
        mtsc.get_volume(),
        rng,
        radius=mtsc.get_radius(),
        dimensions=mtsc.get_dimensions(),
    )

    if mtc.get_verbose() > 1:
        print(f"Sampled {n_sample} muons.")

    return Muons(
        position,
        direction,
        energy,
        pdg,
        zenith,
        azimuthal,
        slant_depth,
        normalisation,
        n_sample / normalisation,
    )
