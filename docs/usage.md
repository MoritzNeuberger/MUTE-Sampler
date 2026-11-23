# Usage

## Installation

Not on PyPI yet, so install from the repository:

```bash
pip install git+https://github.com/mneuberger/mute_sampler
```

For HDF5 output:

```bash
pip install "mute_sampler[hdf5] @ git+https://github.com/mneuberger/mute_sampler"
```

This pulls MUTE, which brings MCEq and daemonflux. MUTE then downloads its
survival probability tensors and mountain profiles on first use, so the first
run of a new configuration needs network access.

### PROPOSAL

Only needed when MUTE has to build a tensor it does not ship, such as one for an
unusual rock density. It is optional in MUTE and never imported by
`mute_sampler`:

```bash
pip install proposal==7.6.2
```

## Command line

```bash
mute-sample [config.yaml] [options] -o output
```

Every option is a flag and a YAML key, and the setter, the key and the flag
are the same word, e.g., `set_n_sample`, `n_sample`, and `--n-sample`. A flag overrides
the config file. MUTE's own options are passed straight through, so a new MUTE model name works
here without a change.

### Site

| flag | meaning |
| --- | --- |
| `--lab` | The name of the laboratory. |
| `--overburden` | Either `flat` or `mountain`. |
| `--mountain` | A mountain profile name or file, for `mountain`. |
| `--vertical-depth` | In km.w.e., for `flat`. |
| `--medium` | The rock or water above the laboratory. |
| `--density` | In g cm⁻³. |
| `--scale` | Scale every slant depth. This is how a density uncertainty enters. |

### Surface flux

Passed to MUTE. Ignored when the model is `daemonflux`, which fixes the primary
and interaction models itself.

| flag | meaning |
| --- | --- |
| `--model` | `daemonflux` (default) or `mceq`. |
| `--primary-model` | `gsf`, `h3a`, `gst3`, … |
| `--interaction-model` | `sibyll23c`, `qgsjetii04`, `eposlhc`, `dpmjetiii191`, … |
| `--atmosphere` | `msis00` for seasonal variations, `corsika` otherwise. |
| `--location` | A name such as `USStd` or `SanGrasso`, or `lat,lon` in degrees. |
| `--month` | Only with the `msis00` atmosphere. |

`daemonflux` is the default here, although MUTE's own default is still `mceq`.

### Sampler

| flag | default | meaning |
| --- | --- | --- |
| `--volume` | `sphere` | `sphere` or `cuboid`. |
| `--radius` | 1000 | In cm, for a sphere. |
| `--dimensions x y z` | 1000 1000 1000 | In cm, for a cuboid. |
| `--azimuth-offset` | 0 | In degrees. |
| `--n-sample` | 1000000 | |
| `--seed` | 0 | |

### Output

`-o`, `--output`. The suffix selects the format: `.dat` and `.tsv` for the nine
text columns, `.hdf5` and `.h5` in the Geant4 ntuple layout. See
[the output formats below](#output-formats).

### Examples

A million muons at LNGS on a 10 m sphere:

```bash
mute-sample --lab LNGS --overburden mountain --mountain lngs \
    --medium rock --density 2.72 \
    --volume sphere --radius 1000 \
    --n-sample 1000000 --seed 42 -o lngs_muons.hdf5
```

The same from a config file:

```yaml
# lngs.yaml
lab: LNGS
overburden: mountain
mountain: lngs
medium: rock
density: 2.72
volume: sphere
radius: 1000.0
n_sample: 1000000
seed: 42
output: lngs_muons.hdf5
```

```bash
mute-sample lngs.yaml
mute-sample lngs.yaml --seed 43 -o lngs_43.hdf5          # override
mute-sample lngs.yaml --volume cuboid --dimensions 2000 2000 1000
mute-sample lngs.yaml --model mceq --primary-model gst3
```

## Output formats

The suffix of the output file selects the format.

| suffix | format |
| --- | --- |
| `.dat`, `.tsv` | nine fixed-width text columns (MUSUN convention) |
| `.hdf5`, `.h5` | HDF5 in the Geant4 ntuple layout |

### The tab-separated value (tsv) output

| column | meaning | unit |
| --- | --- | --- |
| 1 | muon number, from 1 | |
| 2 | particle code, **10 for mu+ and 11 for mu-** | |
| 3 | kinetic energy | GeV |
| 4, 5, 6 | x, y, z | cm |
| 7, 8, 9 | cx, cy, cz, the direction cosines | |

Column 2 is a legacy code, not PDG, and **10 is positive**. This follows the convention
defined by MUSUN and can be used with the MUSUN readers. Note that the positions are in centimetres here.
In addition to the tsv file, a second file `<name>.yaml` is written beside it, holding the run settings and the normalisation and live time. 

### The HDF5 output

The file has the layout that Geant4 writes with `G4Hdf5AnalysisManager` and
reads with `G4Hdf5AnalysisReader`: one ntuple `kin` in the directory `vtx`.

```
/vtx/kin
├── ekin               [MeV]
├── g4_pid             PDG code, 13 for mu- and -13 for mu+
├── px, py, pz         unit momentum vector
├── time               [ns], all zero
├── xloc, yloc, zloc   [m]
└── n_part             particles in the event, always 1
```

Each column is a group that holds the values in the dataset `pages` and their
number in `entries`. The ntuple group lists the column names and types in
`names` and `forms`. These are the parts that `G4Hdf5AnalysisReader` reads. The
bookkeeping groups and attributes that Geant4 itself writes are left out.

Plain HDF5 carries no unit metadata, so the units are fixed by convention. Note
that positions are in meters here. The run settings, the normalisation and the
live time are attributes of the file root. Geant4 ignores them.

To use the file in remage, give it the suffix `.hdf5`. remage does not accept
`.h5`. Then use:

```text
/RMG/Generator/Select FromFile
/RMG/Generator/FromFile/IncludePosition true
/RMG/Generator/FromFile/FileName lngs_muons.hdf5
```

### Energy and charge

The energy is the kinetic energy of the muon in both formats.
MUTE propagates only negative muons and so carries no charge information. The
charge comes from a fixed ratio of 1.38, giving a negative muon with probability 
$1/2.38 = 0.4202$. It is an internal constant, not a setting.

### Normalisation and live time

The sampled muons start from the sampling surface that defines an expected rate of muons passing through it, i.e., a `normalisation`.
The `live_time` covered by the total number of muon sampled is `n_sample / normalisation`.
