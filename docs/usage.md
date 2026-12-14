# Usage

## Installation

```bash
pip install mute_sampler
```

For the version that is not released yet, install from the repository:

```bash
pip install git+https://github.com/MoritzNeuberger/MUTE-Sampler
```

This pulls MUTE, which brings MCEq and daemonflux. MUTE then downloads its
survival probability tensors and mountain profiles on first use, so the first
run of a new configuration needs network access.

### PROPOSAL

MUTE ships survival probability tensors for rock at several densities. PROPOSAL is needed only to build a tensor for a density or a medium
outside that list. It is optional in MUTE and `mute_sampler` never imports it:

```bash
pip install proposal==7.6.2
```

## Command line

```bash
mute-sample [config.yaml] [options] -o output
```

Every option is a flag and a YAML key, written with dashes on the command line
and underscores in the file, such as `--n-sample` and `n_sample`. A flag
overrides the config file.

The six sampler options also have a setter of the same name, such as
`mtsc.set_n_sample`. The site and flux options do not. They go to MUTE, which
names some of them differently: `--density` sets `mtc.set_reference_density`,
and `--mountain` calls `mtc.load_mountain`.

`mute_sampler` does not check the values of MUTE's options. A new MUTE model
name therefore works here without a change, and MUTE reports a name it does not
know.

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

Passed to MUTE. The four MCEq options are rejected when the model is
`daemonflux`, which fixes the primary and interaction models itself. Pass
`--model mceq` to use them.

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

The muons start on a sampling surface, a closed shape around the detector.
`--volume` selects its shape. See
[Coordinates and conventions](#coordinates-and-conventions) for where that
surface sits and how the azimuth offset turns it.

| flag | default | meaning |
| --- | --- | --- |
| `--volume` | `sphere` | The shape of the sampling surface, `sphere` or `cuboid`. |
| `--radius` | 1000 | In cm, for a sphere. |
| `--dimensions x y z` | 1000 1000 1000 | In cm, for a cuboid. |
| `--azimuth-offset` | 0 | In degrees, from the map azimuth to the simulation one. |
| `--n-sample` | 1000000 | The number of muons. |
| `--seed` | drawn | The seed of the random number generator. |
| `--verbose` | 2 | How much MUTE and the sampler report. `--quiet` is the same as `--verbose 0`. |

`--radius` applies to a sphere and `--dimensions` to a cuboid. Setting the one
that does not match `--volume` has no effect and raises no error. The run
reports the surface it resolved to before it starts.

The seed is drawn at random when `--seed` is not given, so two runs are
independent. Every run writes its seed to the output header and prints it when
it starts, so a run stays reproducible: pass that seed back with `--seed` to
get the same muons again. Put `seed:` in the config file to fix it in advance.

### Output

`-o`, `--output`. The suffix selects the format: `.dat` and `.tsv` for the nine
text columns, `.csv` for the comma separated columns, `.hdf5` and `.h5` in the
Geant4 ntuple layout. See [the output formats below](#output-formats).

### Examples

A million muons at LNGS on a 10 m sphere. The offset of 181° turns the mountain
to face the simulation; see [Coordinates and
conventions](#coordinates-and-conventions).

```bash
mute-sample --lab LNGS --overburden mountain --mountain lngs \
    --medium rock --density 2.72 \
    --volume sphere --radius 1000 --azimuth-offset 181 \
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
azimuth_offset: 181.0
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

## Coordinates and conventions

A simulation has to place the sampling surface in its own geometryg.

Origin
: Positions are relative to the centre of the sampling surface.

Axes
: The z axis points up. Positions are in cm in the nine column text format,
  and in m in CSV and in HDF5.

Direction
: The zenith angle θ and the azimuth φ are the direction a muon arrives from.
  The direction vector points the way the muon travels, so it points downward
  and its z component is negative.

Azimuth
: φ is measured from the +x axis towards the +y axis. A muon at φ = 0 arrives
  from +x and travels towards −x.

Azimuth offset
: A simulation may have its own x axis. `--azimuth-offset` is the angle
  added to the map azimuth to give the simulation azimuth, and it turns the mountain to face the right way.


## Output formats

The suffix of the output file selects the format.

| suffix | format |
| --- | --- |
| `.dat`, `.tsv` | nine fixed-width text columns (MUSUN convention) |
| `.csv` | comma-separated columns with a name line |
| `.hdf5`, `.h5` | HDF5 in the Geant4 ntuple layout |

### The tab-separated value (tsv) output

| column | meaning | unit |
| --- | --- | --- |
| 1 | muon number, from 1 | |
| 2 | particle code, 10 for mu+ and 11 for mu- | |
| 3 | kinetic energy | GeV |
| 4, 5, 6 | x, y, z | cm |
| 7, 8, 9 | cx, cy, cz, the direction cosines | |

Column 2 is a legacy code, not PDG, and 10 is the positive muon. This follows
the convention MUSUN defines, so the MUSUN readers accept the file. The
positions are in centimetres here.

The readers of this format do not skip comment lines, so the run settings
cannot go in the file. A second file `<name>.yaml` is written beside the data
instead. It holds the settings, the normalisation and the live time.

Each position field is eight characters wide, which holds ±99999.9 cm. A
sampling surface larger than about 1 km does not fit. Write CSV or HDF5
instead. Neither format has this limit.

### The comma-separated value (csv) output

The first line holds the column names. One muon follows per line.

| column | meaning | unit |
| --- | --- | --- |
| `pdg` | PDG code, 13 for mu- and -13 for mu+ | |
| `energy` | kinetic energy | MeV |
| `x`, `y`, `z` | position | m |
| `px`, `py`, `pz` | unit momentum vector | |

The columns carry the same numbers as the HDF5 output: PDG codes, MeV and
metres. The text format above is the one that uses legacy codes, GeV and 
centimetres.

The run settings do not go in the file, because a reader of a CSV file does not
expect a comment line. A second file `<name>.yaml` is written beside the data
instead, as for the text format.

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

Plain HDF5 carries no unit metadata, so the units are fixed by convention. The
positions are in metres here, not centimetres. The run settings, the
normalisation and the live time are attributes of the file root. Geant4 ignores
them.

To use the file in remage, give it the suffix `.hdf5`. remage does not accept
`.h5`. Then use:

```text
/RMG/Generator/Select FromFile
/RMG/Generator/FromFile/IncludePosition true
/RMG/Generator/FromFile/FileName lngs_muons.hdf5
```

### Energy and charge

The energy is the kinetic energy of the muon in every format. MUTE propagates
only negative muons, so it carries no charge information. The charge comes from
a fixed ratio of 1.38, which gives a negative muon with probability
$1/2.38 = 0.4202$. It is an internal constant, not a setting.

### Normalisation and live time

`normalisation` is the rate of muons through the sampling surface, in s⁻¹. It
is the integral of the intensity times the projected area over the solid angle,
so the area cancels and a rate is left.

`live_time` is `n_sample / normalisation`, in seconds. It is the time the
sampled muons stand for, and it is how a count in the simulation becomes a rate.

At LNGS, with a 10 m sphere and daemonflux, the rate is 0.1023 s⁻¹. One million
muons are then 9.77 × 10⁶ s, about 113 days of live time.

## Known limitations

No muon bundles
: MUTE is a single muon flux. A study of coincidences or of multiplicity
  cannot use these muons.

No time structure
: The atmosphere is fixed for a run, so a seasonal study means one run per
  month.

No event times
: The `time` column is zero for every muon. The live time is in the header, so
  a Poisson time structure can be added afterwards. The sampler leaves it out
  to avoid a second, conflicting time from the simulation.

A fixed charge ratio
: 1.38 everywhere, with no dependence on energy or direction, because MUTE
  carries no charge information.

## Troubleshooting

`A mountain overburden needs a profile. Pass --mountain.`
: `--overburden mountain` needs a map. Give a profile name such as `lngs`, or a
  file.

`daemonflux refuses the MCEq options ...`
: daemonflux fixes the primary and interaction models itself. Remove the
  option, or pass `--model mceq`.

`A position of ... cm does not fit the fixed width columns`
: The text format holds ±99999.9 cm. Use a smaller sampling surface, or write
  `.csv` or `.hdf5`.

The first run stops with a download error
: MUTE fetches its data files on first use. The run needs network access once
  per configuration.

The muons arrive from the wrong side of the detector
: Check `--azimuth-offset`. See
  [Coordinates and conventions](#coordinates-and-conventions).

## The example notebooks

Four notebooks in `examples/` work through the method, the sampling surfaces,
the validation and the input scans. To run them:

```bash
pip install -e ".[examples]"
jupyter lab
```

Start JupyterLab in the `examples` directory, not in the repository root. A
notebook imports `mnplotstyle` from beside it.

## Development

```bash
pip install -e ".[dev,docs]"
pre-commit install
```

The test suite is split by what it needs. A bare `pytest` runs the fast tests,
which need nothing but the package:

```bash
pytest                 # the fast tests
pytest -m slow         # the comparisons against MUTE and MUSUN
pytest -m ""           # everything
```

The slow tests sample muons and compare them against MUTE and against the
published MUSUN figures, so they need MUTE's data files and a few minutes.

`pre-commit` runs black, isort and a few file checks. It needs git 2.31 or
newer. Run it over the whole repository with:

```bash
pre-commit run --all-files
```

The notebooks are committed with their output, because the documentation
renders them without executing them. Do not add `nbstripout`.
