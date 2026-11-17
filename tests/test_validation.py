from __future__ import annotations

import numpy as np
import pytest

from mute_sampler.sampling import _LOG_ZERO

pytestmark = pytest.mark.slow


def _setup(n_sample):

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    mtc.clear()
    mtsc.clear()

    mtc.set_verbose(0)
    mtc.set_output(False)
    mtc.set_lab("LNGS")
    mtc.set_overburden("mountain")
    mtc.set_medium("rock")
    mtc.set_reference_density(2.72)
    mtc.load_mountain("lngs")

    mtsc.set_volume("sphere")
    mtsc.set_radius(1000.0)
    mtsc.set_n_sample(n_sample)
    mtsc.set_seed(42)


def _expected_mean_energy(slant_depth, zenith, u_fluxes):
    """Return the mean kinetic energy in [MeV] of the spectrum at a direction."""

    import scipy.interpolate as sciint

    import mute.constants as mtc

    log_fluxes = np.full(np.shape(u_fluxes), _LOG_ZERO)
    np.log(u_fluxes, out=log_fluxes, where=np.asarray(u_fluxes) > 0.0)

    interpolator = sciint.RegularGridInterpolator(
        (mtc._SLANT_DEPTHS, mtc.ENERGIES, mtc.ANGLES_FOR_S_FLUXES),
        log_fluxes,
        method="linear",
        bounds_error=False,
        fill_value=_LOG_ZERO,
    )

    energies = mtc.ENERGIES
    points = np.column_stack(
        [
            np.full(len(energies), slant_depth),
            energies,
            np.full(len(energies), zenith),
        ]
    )
    spectrum = np.exp(interpolator(points))

    # Use the same exponential bins the sampler uses, so this is the mean of
    # the distribution the sampler actually draws from

    width = np.diff(energies)
    f_low, f_high = spectrum[:-1], spectrum[1:]
    filled = (f_low > 0.0) & (f_high > 0.0)

    with np.errstate(divide="ignore", invalid="ignore"):
        k = np.where(filled, np.log(f_high / f_low) / width, 0.0)

    small = np.abs(k * width) < 1e-12
    k_safe = np.where(small, 1.0, k)

    content = np.where(small, f_low * width, (f_high - f_low) / k_safe)
    content = np.where(filled, content, 0.0)

    # The first moment of f_i exp(k (E - E_i)) over the bin

    first = np.where(
        small,
        f_low * width * 0.5 * (energies[:-1] + energies[1:]),
        (f_high * energies[1:] - f_low * energies[:-1]) / k_safe - content / k_safe,
    )
    first = np.where(filled, first, 0.0)

    return float(np.sum(first) / np.sum(content))


def test_the_angular_map_matches_the_expected_cell_counts():

    import mute_sampler.sampling as mtss

    _setup(400000)

    muons = mtss.sample_u_muons()
    zenith, azimuthal, _, weights = mtss.calc_u_ang_weights()

    # The expected counts come from the same bilinear density the sampler draws
    # from, integrated cell by cell

    corners = 0.25 * (
        weights[:-1, :]
        + weights[1:, :]
        + np.roll(weights[:-1, :], -1, axis=1)
        + np.roll(weights[1:, :], -1, axis=1)
    )
    cell = corners * mtss._solid_angles(zenith, azimuthal)

    # Bin on the grid itself, in blocks of whole cells. Binning anywhere else
    # splits a cell between two bins, and assigning it by its centre is then a
    # 20 % error on that bin. That alone pushes the chi-square to 1.9.

    blocks = (11, 9, 36, 10)
    expected = cell.reshape(blocks).sum(axis=(1, 3))

    counts, _, _ = np.histogram2d(
        muons.zenith,
        muons.azimuthal,
        bins=[zenith[:: blocks[1]], np.append(azimuthal[:: blocks[3]], 360.0)],
    )
    expected = expected / expected.sum() * counts.sum()

    use = expected > 20
    chi_square = np.sum((counts[use] - expected[use]) ** 2 / expected[use])
    ndf = np.count_nonzero(use) - 1

    assert 0.85 < chi_square / ndf < 1.2


def test_the_energy_follows_the_slant_depth():

    import mute.underground as mtu

    import mute_sampler.sampling as mtss

    _setup(400000)

    u_fluxes = mtu.calc_u_fluxes(full_tensor=True, model="daemonflux")
    muons = mtss.sample_u_muons(u_fluxes=u_fluxes, model="daemonflux")

    edges = np.array([3.8, 4.2, 4.8, 5.6, 7.0, 10.0])
    ratios = []

    for low, high in zip(edges[:-1], edges[1:]):

        in_band = (muons.slant_depth >= low) & (muons.slant_depth < high)

        if np.count_nonzero(in_band) < 2000:
            continue

        expected = _expected_mean_energy(
            np.mean(muons.slant_depth[in_band]),
            np.mean(muons.zenith[in_band]),
            u_fluxes,
        )
        ratios.append(np.mean(muons.energy[in_band]) / expected)

    assert len(ratios) >= 4
    np.testing.assert_allclose(ratios, 1.0, rtol=0.05)

    shallow = muons.energy[muons.slant_depth < edges[1]]
    deep = muons.energy[muons.slant_depth >= edges[-2]]

    assert np.mean(deep) > np.mean(shallow)


def test_a_rejection_sampler_gives_the_same_angles():

    import mute_sampler.sampling as mtss

    _setup(200000)

    muons = mtss.sample_u_muons()
    zenith, azimuthal, _, weights = mtss.calc_u_ang_weights()

    import scipy.interpolate as sciint

    closed_phi = np.append(azimuthal, 360.0)
    closed_weights = np.concatenate([weights, weights[:, :1]], axis=1)
    density = sciint.RegularGridInterpolator(
        (np.cos(np.radians(zenith))[::-1], closed_phi),
        closed_weights[::-1, :],
        method="linear",
        bounds_error=False,
        fill_value=0.0,
    )

    rng = np.random.default_rng(7)
    cos_low = np.cos(np.radians(zenith[-1]))
    majorant = closed_weights.max() * 1.01

    kept_cos = []
    kept_phi = []

    while sum(len(k) for k in kept_cos) < 100000:

        trial_cos = rng.uniform(cos_low, 1.0, 400000)
        trial_phi = rng.uniform(0.0, 360.0, 400000)
        accept = rng.uniform(0.0, majorant, 400000) < density(
            np.column_stack([trial_cos, trial_phi])
        )
        kept_cos.append(trial_cos[accept])
        kept_phi.append(trial_phi[accept])

    reference_cos = np.concatenate(kept_cos)
    reference_phi = np.concatenate(kept_phi)

    sampled_cos = np.cos(np.radians(muons.zenith))

    for sampled, reference in (
        (sampled_cos, reference_cos),
        (muons.azimuthal, reference_phi),
    ):

        grid = np.linspace(reference.min(), reference.max(), 200)
        cdf_sampled = np.searchsorted(np.sort(sampled), grid) / len(sampled)
        cdf_reference = np.searchsorted(np.sort(reference), grid) / len(reference)

        deviation = np.max(np.abs(cdf_sampled - cdf_reference))
        critical = 1.36 * np.sqrt(1.0 / len(sampled) + 1.0 / len(reference))

        assert deviation < critical
