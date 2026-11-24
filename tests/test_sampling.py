from __future__ import annotations

import numpy as np

from mute_sampler.sampling import (
    _sample_log_linear,
    _sample_piecewise_linear,
    _slant_depths_flat,
    _solid_angles,
)


def test_piecewise_linear_with_a_flat_density_is_uniform():

    x = np.array([0.0, 1.0, 2.0, 3.0])
    f = np.array([2.0, 2.0, 2.0, 2.0])
    u = np.array([0.0, 0.25, 0.5, 0.75, 1.0])

    expected = np.array([0.0, 0.75, 1.5, 2.25, 3.0])
    result = _sample_piecewise_linear(x, f, u)

    np.testing.assert_allclose(result, expected)


def test_piecewise_linear_inverts_the_square_root():

    # f(x) = x on [0, 1] gives F(x) = x^2, so the inverse is sqrt(u)

    x = np.linspace(0.0, 1.0, 2)
    f = np.array([0.0, 1.0])
    u = np.array([0.0, 0.1, 0.25, 0.5, 0.81, 1.0])

    expected = np.sqrt(u)
    result = _sample_piecewise_linear(x, f, u)

    np.testing.assert_allclose(result, expected)


def test_piecewise_linear_spans_the_whole_range_and_is_monotone():

    x = np.array([-2.0, 0.5, 1.0, 4.0])
    f = np.array([1.0, 7.0, 0.5, 3.0])
    u = np.linspace(0.0, 1.0, 101)

    result = _sample_piecewise_linear(x, f, u)

    np.testing.assert_allclose(result[0], x[0])
    np.testing.assert_allclose(result[-1], x[-1])
    assert np.all(np.diff(result) >= 0)


def test_piecewise_linear_skips_an_empty_region():

    x = np.array([0.0, 1.0, 2.0, 3.0])
    f = np.array([0.0, 0.0, 1.0, 1.0])
    u = np.linspace(0.0, 1.0, 51)

    result = _sample_piecewise_linear(x, f, u)

    assert np.all(result >= 1.0)


def test_log_linear_with_a_flat_spectrum_is_uniform():

    energies = np.array([10.0, 20.0, 40.0])
    f = np.tile([1.0, 1.0, 1.0], (3, 1))
    u = np.array([0.0, 0.5, 1.0])

    expected = np.array([10.0, 25.0, 40.0])
    result = _sample_log_linear(energies, f, u)

    np.testing.assert_allclose(result, expected)


def test_log_linear_inverts_an_exponential_exactly():

    # log(f) linear in E means f = f0 exp(k (E - E0)) inside the bin

    e0, e1 = 100.0, 300.0
    k = -0.01
    f0 = 5.0
    f1 = f0 * np.exp(k * (e1 - e0))

    energies = np.array([e0, e1])
    u = np.array([0.0, 0.2, 0.5, 0.9, 1.0])
    f = np.tile([f0, f1], (len(u), 1))

    content = (f1 - f0) / k
    expected = e0 + np.log1p(k * u * content / f0) / k
    result = _sample_log_linear(energies, f, u)

    np.testing.assert_allclose(result, expected)


def test_log_linear_spans_the_whole_range_and_is_monotone():

    energies = np.logspace(2.0, 7.0, 40)
    u = np.linspace(0.0, 1.0, 101)
    f = np.tile(1e-3 * (energies / 100.0) ** -2.7, (len(u), 1))

    result = _sample_log_linear(energies, f, u)

    np.testing.assert_allclose(result[0], energies[0])
    np.testing.assert_allclose(result[-1], energies[-1])
    assert np.all(np.diff(result) >= 0)


def test_log_linear_drops_bins_that_touch_a_zero():

    energies = np.array([1.0, 2.0, 4.0, 8.0])
    u = np.linspace(0.0, 1.0, 51)
    f = np.tile([1.0, 1.0, 0.0, 0.0], (len(u), 1))

    result = _sample_log_linear(energies, f, u)

    assert np.all(result <= 2.0)


def test_solid_angles_cover_the_hemisphere():

    zenith = np.degrees(np.arccos(np.linspace(1.0, 0.0, 100)))
    azimuthal = np.arange(360.0)

    result = _solid_angles(zenith, azimuthal)

    assert result.shape == (len(zenith) - 1, len(azimuthal))
    np.testing.assert_allclose(result.sum(), 2.0 * np.pi)


def test_solid_angles_wrap_the_azimuth():

    zenith = np.array([0.0, 90.0])
    azimuthal = np.array([0.0, 90.0, 180.0, 270.0])

    result = _solid_angles(zenith, azimuthal)

    np.testing.assert_allclose(result, np.pi / 2.0)


def test_solid_angles_handle_a_non_uniform_grid():

    zenith = np.array([0.0, 30.0, 90.0])
    azimuthal = np.array([0.0, 180.0])

    cos_zenith = np.cos(np.radians(zenith))
    expected = (
        np.array(
            [
                [cos_zenith[0] - cos_zenith[1]] * 2,
                [cos_zenith[1] - cos_zenith[2]] * 2,
            ]
        )
        * np.pi
    )

    result = _solid_angles(zenith, azimuthal)

    np.testing.assert_allclose(result, expected)


def test_flat_slant_depths_follow_the_secant_and_mask_the_deep_cells():

    zenith = np.array([0.0, 60.0, 89.0])
    azimuthal = np.array([0.0, 90.0, 180.0])
    vertical_depth = 3.0

    result = _slant_depths_flat(zenith, azimuthal, vertical_depth)

    assert result.shape == (3, 3)

    np.testing.assert_allclose(result[:, 0], result[:, 1])
    np.testing.assert_allclose(result[:, 0], result[:, 2])

    np.testing.assert_allclose(result[0, 0], 3.0)
    np.testing.assert_allclose(result[1, 0], 6.0)

    np.testing.assert_allclose(result[2, 0], 0.0)


def _flat_sky(monkeypatch, zenith_shape_varies_with_azimuth=True):
    """Install a synthetic map so the sampler runs without MUTE."""

    import mute_sampler.sampling as mtss

    zenith = np.linspace(0.0, 89.0, 30)
    azimuthal = np.arange(0.0, 360.0, 10.0)
    slant_depths = np.full((len(zenith), len(azimuthal)), 4.0)

    if zenith_shape_varies_with_azimuth:
        tilt = 1.0 + 0.9 * np.cos(np.radians(azimuthal))[None, :]
        intensities = np.exp(-(zenith[:, None] / 40.0) * tilt)
    else:
        intensities = np.ones((len(zenith), len(azimuthal)))

    monkeypatch.setattr(
        mtss,
        "_calc_tables",
        lambda **kw: (zenith, azimuthal, slant_depths, intensities),
    )
    monkeypatch.setattr(
        mtss,
        "_sample_energies",
        lambda slant_depth, zenith, u, **kw: np.full(len(zenith), 1.0e4),
    )


def test_a_sphere_does_not_notice_the_azimuth_offset(monkeypatch):

    # A sphere exposes the same area in every direction, so the offset only
    # renames the axes. The map frame result must not move.

    import mute_sampler.constants as mtsc
    import mute_sampler.sampling as mtss

    _flat_sky(monkeypatch)

    def run(offset):
        mtsc.clear()
        mtsc.set_volume("sphere")
        mtsc.set_radius(1000.0)
        mtsc.set_n_sample(20000)
        mtsc.set_seed(7)
        mtsc.set_azimuth_offset(offset)

        muons = mtss.sample_u_muons()

        return np.mod(muons.azimuthal - offset, 360.0), muons

    azimuthal_map, muons = run(0.0)
    rotated_map, rotated = run(90.0)

    mtsc.clear()

    np.testing.assert_allclose(rotated_map, azimuthal_map, atol=1e-9)
    np.testing.assert_allclose(rotated.zenith, muons.zenith, atol=1e-9)
    np.testing.assert_allclose(rotated.normalisation, muons.normalisation)


def test_the_direction_agrees_with_the_reported_azimuth(monkeypatch):

    # The written direction cosines and muons.azimuthal must be the same frame.

    import mute_sampler.constants as mtsc
    import mute_sampler.sampling as mtss

    _flat_sky(monkeypatch)

    mtsc.clear()
    mtsc.set_volume("sphere")
    mtsc.set_radius(1000.0)
    mtsc.set_n_sample(5000)
    mtsc.set_seed(3)
    mtsc.set_azimuth_offset(90.0)

    muons = mtss.sample_u_muons()

    mtsc.clear()

    from_direction = np.degrees(
        np.arctan2(-muons.direction[:, 1], -muons.direction[:, 0])
    )
    difference = np.mod(from_direction - muons.azimuthal + 180.0, 360.0) - 180.0

    assert np.abs(difference).max() < 1e-9
