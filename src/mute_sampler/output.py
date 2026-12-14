from __future__ import annotations

from pathlib import Path

import numpy as np

# Column 2 carries legacy particle codes rather than PDG codes, and the column
# widths are those of the MUSUN text format. Both are fixed by the readers this
# file has to satisfy. See the documentation.

_TSV_MU_PLUS = 10
_TSV_MU_MINUS = 11
_TSV_ROW = "{0:9d}{1:3d}{2:10.1f}{3:8.1f}{4:8.1f}{5:8.1f}{6:10.6f}{7:10.6f}{8:10.6f}"
_TSV_MAX_POSITION = 99999.9


_SUFFIXES = (".dat", ".tsv", ".csv", ".h5", ".hdf5")


def check_format(file_name):
    """Raise if the suffix of `file_name` names no format."""

    suffix = Path(file_name).suffix.lower()

    if suffix not in _SUFFIXES:
        raise ValueError(
            f'"{suffix.lstrip(".")}" is not a format mute_sampler writes. '
            f"Use {', '.join(_SUFFIXES)}."
        )


def write(muons, file_name, header=None):
    """
    Write muons to a file, with the format taken from the suffix.

    Parameters
    ----------
    muons : NamedTuple
        The result of sampling.sample_u_muons().

    file_name : str or pathlib.Path
        The file to write. The suffix selects the format. Options: ".dat" and
        ".tsv" for the nine column text format, ".csv" for the comma separated
        format, and ".hdf5" or ".h5" for the Geant4 ntuple layout.

    header : dict, optional
        The configuration of the run. The normalisation and the live time are
        added to it, so that the file can be normalised later.
    """

    check_format(file_name)

    file_name = Path(file_name)
    suffix = file_name.suffix.lower()

    header = dict(header or {})
    header["normalisation"] = float(muons.normalisation)
    header["live_time"] = float(muons.live_time)

    if suffix in (".dat", ".tsv"):
        _write_tsv(muons, file_name, header)

    elif suffix == ".csv":
        _write_csv(muons, file_name, header)

    else:
        _write_hdf5(muons, file_name, header)


def _write_tsv(muons, file_name, header):
    """
    Write muons as nine fixed width text columns.

    The energy goes in as [GeV] and the positions as [cm]. The readers of this
    format do not skip comment lines, so the header goes into a separate file
    beside the data.
    """

    import yaml

    worst = max(muons.position.max(), -muons.position.min())

    if worst > _TSV_MAX_POSITION:
        raise ValueError(
            f"A position of {worst:.1f} cm does not fit the fixed width columns of "
            f"this format, which hold up to +-{_TSV_MAX_POSITION} cm. Use a smaller "
            'sampling surface, or write ".csv" or ".hdf5". Neither format has this '
            "limit."
        )

    code = np.where(muons.pdg == 13, _TSV_MU_MINUS, _TSV_MU_PLUS)
    energy = muons.energy / 1000.0

    with open(file_name, "w") as file_out:
        for i in range(len(muons.energy)):
            file_out.write(
                _TSV_ROW.format(
                    i + 1,
                    int(code[i]),
                    energy[i],
                    muons.position[i, 0],
                    muons.position[i, 1],
                    muons.position[i, 2],
                    muons.direction[i, 0],
                    muons.direction[i, 1],
                    muons.direction[i, 2],
                )
                + "\n"
            )

    with open(file_name.with_suffix(".yaml"), "w") as file_out:
        yaml.safe_dump(header, file_out, sort_keys=False)


def _write_csv(muons, file_name, header):
    """
    Write muons as comma separated columns with a name line on top.

    The columns carry PDG codes and the units of the HDF5 format: [MeV] for the
    energy and [m] for the positions. The header goes into a separate YAML file
    beside the data.
    """

    import pandas as pd
    import yaml

    df = pd.DataFrame(
        {
            "pdg": muons.pdg,
            "energy": muons.energy,
            "x": muons.position[:, 0] / 100.0,
            "y": muons.position[:, 1] / 100.0,
            "z": muons.position[:, 2] / 100.0,
            "px": muons.direction[:, 0],
            "py": muons.direction[:, 1],
            "pz": muons.direction[:, 2],
        }
    )

    df.to_csv(file_name, index=False)

    with open(file_name.with_suffix(".yaml"), "w") as file_out:
        yaml.safe_dump(header, file_out, sort_keys=False)


def _write_hdf5(muons, file_name, header):
    """
    Write muons as an HDF5 file that G4Hdf5AnalysisReader reads.

    The muons go into the ntuple "kin" in the directory "vtx". The format
    carries no unit metadata, so the units are fixed by convention: [m] for the
    positions, [MeV] for the energy and [ns] for the time. See the
    documentation for the layout and the readers this satisfies.
    """

    import h5py

    n_muon = len(muons.energy)

    columns = {
        "ekin": muons.energy.astype(np.float64),
        "g4_pid": muons.pdg.astype(np.int32),
        "px": muons.direction[:, 0].astype(np.float64),
        "py": muons.direction[:, 1].astype(np.float64),
        "pz": muons.direction[:, 2].astype(np.float64),
        "time": np.zeros(n_muon),
        "xloc": muons.position[:, 0] / 100.0,
        "yloc": muons.position[:, 1] / 100.0,
        "zloc": muons.position[:, 2] / 100.0,
        "n_part": np.ones(n_muon, dtype=np.int32),
    }
    forms = [
        "int" if values.dtype == np.int32 else "double" for values in columns.values()
    ]

    with h5py.File(file_name, "w") as file_out:
        ntuple = file_out.create_group("vtx/kin")

        for name, values in columns.items():
            ntuple[f"{name}/pages"] = values
            ntuple[f"{name}/entries"] = np.uint64(n_muon)

        _write_hdf5_string_list(ntuple, "names", list(columns))
        _write_hdf5_string_list(ntuple, "forms", forms)

        for key, value in header.items():
            if value is not None:
                file_out.attrs[key] = value


def _write_hdf5_string_list(group, name, strings):
    """
    Write strings as one scalar string. A NUL follows each one, and one ends it.

    h5py cuts a string at the first NUL, so the bytes go in with a raw write.
    """

    import h5py

    raw = np.frombuffer(
        b"".join(s.encode() + b"\0" for s in strings) + b"\0", dtype=np.uint8
    )

    string_type = h5py.h5t.C_S1.copy()
    string_type.set_size(len(raw))

    dataset = h5py.h5d.create(
        group.id, name.encode(), string_type, h5py.h5s.create(h5py.h5s.SCALAR)
    )
    dataset.write(h5py.h5s.ALL, h5py.h5s.ALL, raw, mtype=string_type)
