from __future__ import annotations

import numpy as np

from mute_sampler.sampling import _calc_a_perp, _directions, _sample_positions


def test_directions_point_downward():

    zenith = np.array([0.0, 30.0, 60.0, 89.0])
    azimuthal = np.array([0.0, 90.0, 180.0, 270.0])

    result = _directions(zenith, azimuthal)

    assert np.all(result[:, 2] < 0)
    np.testing.assert_allclose(np.linalg.norm(result, axis=1), 1.0)


def test_a_perp_sphere_is_constant():

    zenith = np.linspace(0.0, 90.0, 19)
    azimuthal = np.linspace(0.0, 359.0, 24)
    radius = 1000.0

    result = _calc_a_perp(zenith, azimuthal, "sphere", radius=radius)

    assert result.shape == (len(zenith), len(azimuthal))
    np.testing.assert_allclose(result, np.pi * radius**2)


def test_a_perp_cuboid_matches_formula():

    zenith = np.array([0.0, 45.0, 90.0])
    azimuthal = np.array([0.0, 90.0])
    dimensions = (100.0, 200.0, 300.0)

    x, y, z = dimensions
    t = np.radians(zenith)[:, None]
    p = np.radians(azimuthal)[None, :]
    expected = (
        y * z * np.abs(np.sin(t) * np.cos(p))
        + x * z * np.abs(np.sin(t) * np.sin(p))
        + x * y * np.abs(np.cos(t))
    )

    result = _calc_a_perp(zenith, azimuthal, "cuboid", dimensions=dimensions)

    np.testing.assert_allclose(result, expected)


def test_sphere_positions_lie_on_the_surface():

    rng = np.random.default_rng(0)
    radius = 700.0
    zenith = rng.uniform(0.0, 90.0, 20000)
    azimuthal = rng.uniform(0.0, 360.0, 20000)
    direction = _directions(zenith, azimuthal)

    result = _sample_positions(direction, "sphere", rng, radius=radius)

    np.testing.assert_allclose(np.linalg.norm(result, axis=1), radius)

    assert np.all(np.sum(result * direction, axis=1) < 0)


def test_cuboid_positions_lie_on_an_exposed_face():

    rng = np.random.default_rng(0)
    dimensions = (400.0, 600.0, 800.0)
    half = np.array(dimensions) / 2.0

    zenith = rng.uniform(0.0, 90.0, 20000)
    azimuthal = rng.uniform(0.0, 360.0, 20000)
    direction = _directions(zenith, azimuthal)

    result = _sample_positions(direction, "cuboid", rng, dimensions=dimensions)

    on_face = np.isclose(np.abs(result), half[None, :], rtol=0, atol=1e-9)
    assert np.all(on_face.sum(axis=1) >= 1)
    assert np.all(np.abs(result) <= half[None, :] + 1e-9)

    face = np.argmax(on_face, axis=1)
    rows = np.arange(len(face))
    outward = np.sign(result[rows, face])
    assert np.all(direction[rows, face] * outward < 0)


def test_cuboid_face_fractions_match_the_projected_areas():

    rng = np.random.default_rng(1)
    dimensions = (400.0, 600.0, 800.0)
    x, y, z = dimensions
    half = np.array(dimensions) / 2.0

    zenith = np.full(60000, 50.0)
    azimuthal = np.full(60000, 20.0)
    direction = _directions(zenith, azimuthal)

    result = _sample_positions(direction, "cuboid", rng, dimensions=dimensions)

    on_face = np.isclose(np.abs(result), half[None, :], rtol=0, atol=1e-9)
    face = np.argmax(on_face, axis=1)
    fractions = np.array([np.mean(face == i) for i in range(3)])

    areas = np.array([y * z, x * z, x * y]) * np.abs(direction[0])
    expected = areas / areas.sum()

    np.testing.assert_allclose(fractions, expected, atol=0.01)
