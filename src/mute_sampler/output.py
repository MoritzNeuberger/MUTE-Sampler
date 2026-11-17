from __future__ import annotations

from pathlib import Path

import numpy as np

# Column 2 carries legacy particle codes rather than PDG codes, and the column
# widths come from the Fortran format i9, i3, f10.1, 3f8.1, 3f10.6. Both are
# fixed by the readers this file has to satisfy. See the documentation.

_TSV_MU_PLUS = 10
_TSV_MU_MINUS = 11
_TSV_ROW = "{0:9d}{1:3d}{2:10.1f}{3:8.1f}{4:8.1f}{5:8.1f}{6:10.6f}{7:10.6f}{8:10.6f}"


def write(muons, file_name, header=None):
    """
    Write muons to a file, with the format taken from the suffix.

    Parameters
    ----------
    muons : NamedTuple
        The result of sampling.sample_u_muons().

    file_name : str or pathlib.Path
        The file to write. The suffix selects the format. Options: ".dat" and
        ".tsv" for the nine column text format, and ".h5" or ".hdf5" for
        the Geant4 ntuple layout.

    header : dict, optional
        The configuration of the run. The normalisation and the live time are
        added to it, so that the file can be normalised later.
    """

    file_name = Path(file_name)
    suffix = file_name.suffix.lower()

    header = dict(header or {})
    header["normalisation"] = float(muons.normalisation)
    header["live_time"] = float(muons.live_time)

    if suffix in (".dat", ".tsv"):
        _write_tsv(muons, file_name, header)

    elif suffix in (".h5", ".hdf5"):
        _write_hdf5(muons, file_name, header)

    else:
        raise ValueError(
            f'"{suffix.lstrip(".")}" is not a format mute_sampler writes. '
            'Use ".dat", ".tsv", ".h5" or ".hdf5".'
        )


def _write_tsv(muons, file_name, header):
    """
    Write muons as nine fixed width text columns.

    The energy goes in as [GeV] and the positions as [cm]. The readers of this
    format do not skip comment lines, so the header goes into a separate file
    beside the data.
    """

    import yaml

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


def _write_hdf5(muons, file_name, header):
    """
    Write muons as a plain HDF5 file in the Geant4 ntuple layout.

    The format carries no unit metadata, so the units are fixed by convention:
    [m] for the positions, [MeV] for the energy and [ns] for the time. See the
    documentation for the readers this satisfies.
    """

    import h5py

    n_muon = len(muons.energy)

    columns = {
        "ekin": muons.energy,
        "g4_pid": muons.pdg.astype(np.int32),
        "px": muons.direction[:, 0],
        "py": muons.direction[:, 1],
        "pz": muons.direction[:, 2],
        "time": np.zeros(n_muon),
        "xloc": muons.position[:, 0] / 100.0,
        "yloc": muons.position[:, 1] / 100.0,
        "zloc": muons.position[:, 2] / 100.0,
    }

    with h5py.File(file_name, "w") as file_out:
        group = file_out.create_group("primaries")

        for name, values in columns.items():
            group.create_dataset(name, data=values)

        # An option the user did not set is None, which HDF5 has no type for.
        # Leaving the key out says the same thing.

        for key, value in header.items():
            if value is not None:
                file_out.attrs[key] = value
