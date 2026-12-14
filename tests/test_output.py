from __future__ import annotations

import numpy as np
import yaml

from mute_sampler.output import write
from mute_sampler.sampling import Muons

# The muon mass in [MeV], as MUTE defines it

_MU_MASS = 105.6583745


def _muons():

    position = np.array([[10.0, -20.0, 500.0], [-1.5, 2.5, -500.0]])
    direction = np.array([[0.3, 0.4, -np.sqrt(0.75)], [0.0, 0.0, -1.0]])
    energy = np.array([250000.0, 1000.0])
    pdg = np.array([13, -13])
    zenith = np.array([30.0, 0.0])
    azimuthal = np.array([53.130102, 0.0])
    slant_depth = np.array([4.1, 3.9])

    return Muons(
        position, direction, energy, pdg, zenith, azimuthal, slant_depth, 0.25, 8.0
    )


def _header():

    return {"model": "daemonflux", "seed": 42, "n_sample": 2}


def test_tsv_has_nine_fixed_width_columns(tmp_path):

    path = tmp_path / "muons.dat"
    muons = _muons()

    write(muons, path, header=_header())

    rows = [line.split() for line in path.read_text().splitlines()]

    assert len(rows) == 2
    assert all(len(row) == 9 for row in rows)

    # Column 1 is the muon number, counted from one

    assert [int(row[0]) for row in rows] == [1, 2]

    # Column 2 is 10 for mu+ and 11 for mu-, the legacy codes

    assert [int(row[1]) for row in rows] == [11, 10]

    # Column 3 is the kinetic energy in GeV

    np.testing.assert_allclose([float(row[2]) for row in rows], [250.0, 1.0], atol=0.05)

    # Columns 4 to 6 are the position in cm

    np.testing.assert_allclose(
        [[float(v) for v in row[3:6]] for row in rows], muons.position, atol=0.05
    )

    # Columns 7 to 9 are the direction cosines

    np.testing.assert_allclose(
        [[float(v) for v in row[6:9]] for row in rows], muons.direction, atol=1e-6
    )


def test_tsv_writes_the_header_beside_the_data(tmp_path):

    path = tmp_path / "muons.dat"

    write(_muons(), path, header=_header())

    sidecar = path.with_suffix(".yaml")

    assert sidecar.exists()

    result = yaml.safe_load(sidecar.read_text())

    assert result["seed"] == 42
    np.testing.assert_allclose(result["normalisation"], 0.25)
    np.testing.assert_allclose(result["live_time"], 8.0)


def test_csv_has_a_name_line_and_eight_columns(tmp_path):

    path = tmp_path / "muons.csv"
    muons = _muons()

    write(muons, path, header=_header())

    lines = path.read_text().splitlines()

    assert lines[0].split(",") == ["pdg", "energy", "x", "y", "z", "px", "py", "pz"]
    assert len(lines) == 3

    rows = [[float(v) for v in line.split(",")] for line in lines[1:]]

    # PDG codes, not the legacy ones of the text format

    assert [int(row[0]) for row in rows] == [13, -13]

    # The units of the HDF5 format: MeV and m, not GeV and cm

    np.testing.assert_allclose([row[1] for row in rows], muons.energy)
    np.testing.assert_allclose(
        [row[2:5] for row in rows], muons.position / 100.0, atol=1e-9
    )
    np.testing.assert_allclose([row[5:8] for row in rows], muons.direction, atol=1e-9)


def test_csv_writes_the_header_beside_the_data(tmp_path):

    path = tmp_path / "muons.csv"

    write(_muons(), path, header=_header())

    sidecar = path.with_suffix(".yaml")

    assert sidecar.exists()

    result = yaml.safe_load(sidecar.read_text())

    assert result["seed"] == 42
    np.testing.assert_allclose(result["normalisation"], 0.25)
    np.testing.assert_allclose(result["live_time"], 8.0)


def test_csv_takes_a_position_the_text_columns_refuse(tmp_path):

    # The fixed width limit of the text format does not apply here.

    muons = _muons()._replace(
        position=np.array([[10.0, -20.0, 500.0], [-1.0e6, 0.0, 0.0]])
    )

    path = tmp_path / "muons.csv"
    write(muons, path)

    result = float(path.read_text().splitlines()[2].split(",")[2])

    np.testing.assert_allclose(result, -1.0e4)


def test_hdf5_geant4_ntuple_layout(tmp_path):

    import h5py

    path = tmp_path / "muons.hdf5"
    muons = _muons()

    write(muons, path, header=_header())

    with h5py.File(path, "r") as f:

        ntuple = f["vtx/kin"]

        expected = [
            "ekin",
            "g4_pid",
            "px",
            "py",
            "pz",
            "time",
            "xloc",
            "yloc",
            "zloc",
            "n_part",
        ]

        # Geant4 finds the columns through these two NUL separated lists

        result = ntuple["names"].id.get_type().get_size()
        assert result == sum(len(name) + 1 for name in expected) + 1

        for name in expected:
            assert ntuple[name]["entries"][()] == 2

        # No unit metadata, so m, MeV and ns by convention

        np.testing.assert_allclose(ntuple["ekin/pages"][:], muons.energy)
        np.testing.assert_allclose(
            ntuple["xloc/pages"][:], muons.position[:, 0] / 100.0
        )
        np.testing.assert_allclose(ntuple["pz/pages"][:], muons.direction[:, 2])

        # PDG codes, not the legacy ones, and one muon per event

        np.testing.assert_array_equal(ntuple["g4_pid/pages"][:], muons.pdg)
        assert ntuple["g4_pid/pages"].dtype == np.int32
        np.testing.assert_array_equal(ntuple["n_part/pages"][:], [1, 1])
        np.testing.assert_allclose(ntuple["time/pages"][:], np.zeros(2))

        assert f.attrs["seed"] == 42


def test_hdf5_names_and_forms_hold_every_column(tmp_path):

    import h5py

    path = tmp_path / "muons.hdf5"

    write(_muons(), path, header=_header())

    with h5py.File(path, "r") as f:
        names = f["vtx/kin/names"]
        raw = np.zeros(names.id.get_type().get_size(), dtype=np.uint8)
        names.id.read(h5py.h5s.ALL, h5py.h5s.ALL, raw, mtype=names.id.get_type())

    result = raw.tobytes().split(b"\0")
    expected = [
        b"ekin",
        b"g4_pid",
        b"px",
        b"py",
        b"pz",
        b"time",
        b"xloc",
        b"yloc",
        b"zloc",
        b"n_part",
    ]

    assert result[: len(expected)] == expected


def test_an_unknown_suffix_is_refused(tmp_path):

    path = tmp_path / "muons.root"

    try:
        write(_muons(), path, header=_header())
    except ValueError as error:
        assert "root" in str(error)
    else:
        raise AssertionError("An unknown suffix must be refused.")


def test_hdf5_accepts_a_header_with_unset_options(tmp_path):

    import h5py

    path = tmp_path / "muons.hdf5"

    write(_muons(), path, header={"lab": "LNGS", "month": None})

    with h5py.File(path, "r") as f:
        result = dict(f.attrs)

    assert result["lab"] == "LNGS"
    assert "month" not in result


def test_a_position_too_large_for_the_text_columns_is_refused(tmp_path):

    # The column widths are fixed by the readers, so a position that does not
    # fit has to be refused rather than silently shifting every later column.

    muons = _muons()._replace(
        position=np.array([[10.0, -20.0, 500.0], [-1.0e6, 0.0, 0.0]])
    )

    try:
        write(muons, tmp_path / "muons.dat")
    except ValueError as error:
        assert "hdf5" in str(error).lower()
    else:
        raise AssertionError("A position that overflows the column must be refused.")


def test_a_large_but_representable_position_is_written(tmp_path):

    muons = _muons()._replace(
        position=np.array([[99999.9, -2.0e4, 500.0], [0.0, 0.0, 0.0]])
    )

    path = tmp_path / "muons.dat"
    write(muons, path)

    lines = path.read_text().splitlines()
    assert all(len(line) == 76 for line in lines)


def test_check_format_refuses_an_unknown_suffix(tmp_path):

    from mute_sampler.output import check_format

    try:
        check_format(tmp_path / "muons.xyz")
    except ValueError as error:
        assert "xyz" in str(error)
    else:
        raise AssertionError("An unknown suffix must be refused.")
