from __future__ import annotations

import numpy as np
import pytest

pytestmark = pytest.mark.slow


def _setup(n_sample=200000):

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


def test_total_flux_matches_mute():

    import mute.underground as mtu

    import mute_sampler.sampling as mtss

    _setup(n_sample=10)

    muons = mtss.sample_u_muons()

    # The sphere has a constant projected area, so the normalisation is the
    # MUTE total flux multiplied by pi R^2

    expected = mtu.calc_u_tot_flux(model="daemonflux") * np.pi * 1000.0**2
    result = muons.normalisation

    # MUTE integrates the azimuth over 0 to 359 degrees, so it never counts the
    # cell that wraps from 359 back to 0. The sampler does count it, which makes
    # it about 0.4 % larger.

    np.testing.assert_allclose(result, expected, rtol=6e-3)
    assert result > expected


def test_zenith_distribution_matches_mute():

    import mute.constants as mtc
    import mute.underground as mtu

    import mute_sampler.sampling as mtss

    _setup()

    muons = mtss.sample_u_muons()
    expected_curve = mtu.calc_u_ang_dist("zenith", model="daemonflux")

    zenith = np.asarray(mtc.mountain.zenith, dtype=float)
    edges = np.concatenate(
        [[zenith[0]], 0.5 * (zenith[:-1] + zenith[1:]), [zenith[-1]]]
    )
    counts, _ = np.histogram(muons.zenith, bins=edges)

    # Compare shapes, as a density over cos(zenith)

    cos_edges = np.cos(np.radians(edges))
    density = counts / np.abs(np.diff(cos_edges))
    density = density / density.sum()

    expected = expected_curve / expected_curve.sum()

    # Drop the outer half bins, which hold the edge of the grid

    result = density[1:-1] / density[1:-1].sum()
    expected = expected[1:-1] / expected[1:-1].sum()

    assert np.max(np.abs(result - expected)) < 0.01


def test_energy_spectrum_matches_mute():

    import mute.constants as mtc
    import mute.underground as mtu

    import mute_sampler.sampling as mtss

    _setup()

    muons = mtss.sample_u_muons()
    spectrum = np.asarray(mtu.calc_u_e_spect(model="daemonflux"), dtype=float)

    # Build the reference with the interpolation the sampler uses, which is
    # the one MUTE uses: log(f) linear in E, so the density is an exponential
    # inside each bin. A trapezoid reference assumes f is linear in E instead,
    # and that difference alone is a 0.3 % bias in the cumulative distribution.

    energies = mtc.ENERGIES
    width = np.diff(energies)
    f_low, f_high = spectrum[:-1], spectrum[1:]
    filled = (f_low > 0.0) & (f_high > 0.0)

    with np.errstate(divide="ignore", invalid="ignore"):
        k = np.where(filled, np.log(f_high / f_low) / width, 0.0)

    small = np.abs(k * width) < 1e-12
    content = np.where(small, f_low * width, (f_high - f_low) / np.where(small, 1.0, k))
    content = np.where(filled, content, 0.0)

    expected = np.concatenate([[0.0], np.cumsum(content)])
    expected = expected / expected[-1]

    result = np.searchsorted(np.sort(muons.energy), energies) / len(muons.energy)

    # The Kolmogorov-Smirnov statistic, against its 95 % critical value

    deviation = np.max(np.abs(result - expected))

    assert deviation < 1.36 / np.sqrt(len(muons.energy))


def test_mean_energy_matches_mute():

    import mute.underground as mtu

    import mute_sampler.sampling as mtss

    _setup()

    muons = mtss.sample_u_muons()
    expected = mtu.calc_u_mean_e(model="daemonflux")

    mean = np.mean(muons.energy)
    median = np.median(muons.energy)

    np.testing.assert_allclose(mean, expected[0], rtol=0.03)
    np.testing.assert_allclose(median, expected[1], rtol=0.03)
