# Design notes

A record of the decisions behind MUTE-Sampler, why alternatives were rejected,
and where conventions came from. This is not user documentation; that is in
[docs/](docs/) and the notebooks in [examples/](examples/). `README.md` used to
be this document.

## Physics decisions

### A flat overburden fills the same two tables as a mountain

There is no map, and nothing in the overburden depends on the azimuth, so the
same two tables are built with every azimuth column identical: `mtc.angles` for
the zenith and one degree steps for the azimuth, `X = vertical_depth / cos θ`,
and the intensity from `calc_u_intensities(method="sd")`.

A table of 100 by 360 doubles is 300 kB, so the duplication costs nothing and
buys a single code path downstream. **A flat overburden is a mountain whose map
does not depend on the azimuth.** That is the whole difference.

The azimuth is not collapsed to a single column to save the duplication: a
cuboid breaks the azimuthal symmetry through `A_perp` even when the overburden
does not, so the grid still has to resolve it.

### Use MUTE's interpolation, not a better one

MUTE evaluates the intensity by linear interpolation of `log(u_fluxes)` on the
`(X, E, θ)` grid. The sampler uses the same scheme everywhere. The goal is to
reproduce MUTE, not to improve on it; a more accurate interpolation would only
produce a difference that has to be explained later.

Note that the zenith angle enters twice: once through the slant depth
`X(θ, φ)`, and once as a coordinate in itself, because the surface flux depends
on the atmospheric path length.

### The azimuth wrap, and why the rate sits above MUTE

The grid stops at 359°, and interpolation from 359° back to 0° must wrap.
**MUTE does not wrap it.** `calc_u_tot_flux` and `calc_u_ang_dist` integrate
with Simpson over 0 to 359°, so they never count the cell from 359° back to 0°,
one bin in 360.

This sampler does count it, because the sky is there. Integrating the same
intensity map both ways:

| integral of the same intensity map | ratio to MUTE |
| --- | --- |
| trapezoid, azimuth left open | 0.99968 |
| trapezoid, azimuth closed | 1.00405 |

The integration rule accounts for 0.03 % of the difference, so the rest is the
missing wedge. The wrap is kept, and the sampled rate is expected to sit about
0.4 % above `calc_u_tot_flux`.

### The rock between the sampling surface and the detector is ignored

MUTE gives the flux as it arrives at the lab point, after all the rock in
`X(θ, φ)`, so a muon injected on the sampling surface must not cross rock MUTE
has already accounted for, or the energy loss is counted twice.

In practice the surface sits about 2 m outside the detector. Gran Sasso rock is
2.72 g cm⁻³, so 2 m is 544 g cm⁻², and for a 300 GeV muon that is about
1.9 GeV — below 1 % of the energy and far below the MUTE uncertainty.

It stops being negligible if the simulation volume grows to tens of metres of
rock. The fix is to generate at a reduced slant depth,
`X_gen = X_map − ρ t(θ, φ)`, with `t` the rock thickness inside the simulation.
The flux tensor already supports any `X`, so this needs no new physics.

### Live time falls out of the angular weights

    T = N / ∫ I(θ, φ) A_perp(θ, φ) dΩ

The integrand is `(cm² s sr)⁻¹` times `cm²`, so the area cancels and the
integral comes out in `s⁻¹`, a rate. Dividing a count by it gives seconds. For a
sphere this is `T = N / (π R² Φ_tot)`, with `Φ_tot` straight from
`calc_u_tot_flux`.

## Method decisions

### Interpolate the density, never the CDF

A cubic spline through CDF points is not guaranteed to increase monotonically.
Where it dips, the implied density is negative and the sampler is wrong.
Interpolating the density avoids the question, because the CDF that follows is
then monotone by construction.

### One density, everywhere

Any integral over a grid cell must use the same interpolated density the
sampler draws from inside that cell. For bilinear interpolation the integral
over a cell is the **mean of the four corner values** times the solid angle, not
the centre value times the solid angle.

Mixing the two describes a piecewise constant density in one place and a
bilinear one in the other. It fails by about a percent, and it shows up as a
chi-square that grows with the sample size and never settles.

### The grid is not assumed to be uniform

The LNGS map happens to be uniform in `cos θ` and in `φ`, but a user-supplied
map does not have to be. Cell edges are taken from the grid itself: zenith edges
at the midpoints between neighbouring `cos θ` values, azimuth edges at the
midpoints between neighbouring `φ` values with the first and last wrapped across
0°.

Three traps that follow:

- The zenith grid increases in `θ`, so `cos θ` **decreases**. Any cumulative sum
  or `searchsorted` needs the array reversed first.
- The grid does not have to cover the full sphere. The solid angles do not
  necessarily add up to 4π, or to 2π.
- Interpolation on a non-uniform grid is fine, but it must use the real
  coordinates.

### Reproducibility, and the chunk rule

Fixed in the source and not exposed: the charge ratio, the number of uniform
random numbers each muon consumes and the order they are drawn in, and the chunk
size used for vectorising.

**The chunk size is a performance knob and must never change the output.** So a
fixed number of uniforms is drawn per muon in a fixed order, up front, and the
chunk size only decides how many muons are processed at a time
(`sampling.py`, `_CHUNK_SIZE`). A seed plus a version then reproduces a file
exactly.

## Provenance and conventions

### MUTE's energies are kinetic

`mtc.ENERGIES` is kinetic energy in MeV. MUTE proves it in
`propagation._propagation_loop`, which adds the muon mass before handing the
value to PROPOSAL, which wants total energy. Both output formats want kinetic
energy too, so the conversion is a change of unit and nothing more. The mass is
not subtracted a second time.

### Why the format is called `tsv`

The code calls it `tsv` throughout, because a text file of fixed width columns
is what it is. MUSUN is where the column convention comes from, not what the
writer is tied to, and naming it in the documentation rather than in the source
keeps that distinction visible. The same applies to HDF5: the code names no
reader.

### Why the nine column form is written

An eight column variant of the text format exists, with the zenith and azimuth
in radians in place of the three direction cosines. The cosines are unambiguous,
so the nine column form is the one written here.

The two public Geant4 readers of the eight column form build the direction
differently from each other and from the convention written here:

| | charge code 10 | direction built as |
| --- | --- | --- |
| the convention written here | mu+ | `(-sin θ cos φ, -sin θ sin φ, -cos θ)` |
| `WLGDPrimaryGeneratorAction.cc` | mu+ | `(+sin θ cos φ, +sin θ sin φ, -cos θ)` |
| `RMGGeneratorMUSUNCosmicMuons.cc` | **mu-** | `(+sin θ cos φ, +sin θ sin φ, +cos θ)` |

So one rotates the azimuth by 180° and the other inverts the direction and swaps
the charge as well. Both apply only to the eight column path; the nine column
path uses the cosines directly. This has not been confirmed by a test, so it is
a reason to prefer the nine column form rather than a finding.

The old 10 and 11 particle codes stay for backwards compatibility, and only in
this format. Every other format uses PDG codes.

MUSUN treats muons as ultrarelativistic, so total and kinetic energy are the
same there. The two differ by 105.7 MeV, below the printed precision of 0.1 GeV,
so the MUTE kinetic energy is written directly.

### The azimuth frame

`mtc.mountain.azimuthal` is in the frame of the map, which is geographic, while
a simulation has its own x axis. `set_azimuth_offset` rotates one into the
other, and without it the mountain points the wrong way.

Measured against the published MUSUN azimuthal distribution, the offset is
**181°** with the same handedness: the shape distance drops to 0.015 there
against about 0.6 everywhere else. That is close enough to a convention flip,
where one of the two maps indexes the direction the muon travels towards rather
than the direction it arrives from, rather than a site rotation, which would be
an arbitrary angle.

A conversion of 141.6° between the LVD and geographic frames is quoted for
LNGS. It answers a different question and does not enter here.

**Measure the offset again for any new mountain map** rather than assuming this
carries over.

## Interface conventions

**Follow MUTE in everything**: names, units, module layout, configuration style,
docstring format and file naming, so a MUTE user has nothing new to learn.

| aspect | rule, taken from MUTE |
| --- | --- |
| configuration | module state in `constants.py`, one `set_x` / `get_x` pair per value |
| function names | `calc_` to compute, `load_` to read a file, verb_object otherwise |
| infixes | `u_` for underground, `s_` for surface |
| private names | a leading underscore |
| compound returns | a `namedtuple` with lowercase fields, as `Mountain` is |
| checks | `assert` with a message that names the valid options |
| docstrings | NumPy style, with units in square brackets |
| units | MeV, degrees, km.w.e., g cm⁻³, and cm for positions |
| imports | `mtc`, `mts`, `mtp`, `mtu`, and `mtsc`, `mtss` here |

### Scope

**The source holds the sampling and nothing else.** Every piece of physics comes
from MUTE: the flux tensor, the mountain profile, the survival probabilities,
the surface flux models, and all the configuration MUTE already has a setter
for. If a function in MUTE-Sampler computes a flux, it is in the wrong place.

### Keep the internals pure

The module state is MUTE's style and it stays in the public interface, but it is
a poor fit for systematics scans, because nothing in a function signature says
what a function depends on. So the globals are read once, at the top of
`sample_u_muons`, and the values passed down as arguments. The package then
feels like MUTE from outside and stays testable inside.

### `src/` layout

MUTE uses the `setuptools` backend and keeps its source under `src/`. Both are
followed. A `src/` layout means the tests run against the installed package
rather than the working directory, which catches a broken packaging
configuration before a user does.

## Licence

**BSD 3-Clause**, matching MUTE.

| package | licence | what it means here |
| --- | --- | --- |
| MUTE | BSD 3-Clause | permissive, imposes nothing here |
| MCEq | BSD 3-Clause | same |
| daemonflux | BSD 3-Clause | same |
| PROPOSAL | LGPL-3.0 | weak copyleft, and never imported here |

Nothing is copied or redistributed, so there is no notice to carry. PROPOSAL is
the only copyleft licence in the chain and is the one piece this package never
touches: it is used by `mute.propagation` to build survival probability tensors,
and those ship with MUTE already.

**This stays true only while nothing is copied.** Reimplementing MUTE's
interpolation from its behaviour is fine, because that is a method rather than a
text. Pasting lines out of `mute/underground.py` would pull MUTE's copyright
notice in with them.

## Removed or rejected

**LH5 output.** Supported at one point and removed. It is specific to one
experiment, it pulled in two further dependencies, and the readers that wanted
it read the HDF5 layout anyway. The only thing it added was explicit units,
which a fixed convention gives for free.

**Sampling the angular cell first.** An alternative to steps 1 and 2: flatten
the cell weights, take the cumulative sum, and pick a cell with `searchsorted`,
then place the direction inside it. This is the same sampler inverted in a
different order, not a different distribution. It trades steps 1 and 2 for one
`searchsorted` over 36 000 numbers, which may be faster, but the mixture trick
in step 2 already removed the expensive part, so the baseline has no obvious
bottleneck left. Worth exploring only if profiling says the angular steps
dominate. Both samplers would have to give statistically identical output, which
would make each a strong test of the other.

## Not built yet

- **Continuous integration.** Workflows for the test suite, the documentation
  build, and the formatting checks.
- **`.pre-commit-config.yaml`.** Two decisions already made for whenever it is
  written: use **black** rather than ruff, and do **not** add `nbstripout` — the
  notebooks are committed with their output on purpose, because the
  documentation renders them without executing them (`docs/conf.py`,
  `nb_execution_mode = "off"`).

## To migrate into the documentation

User-facing material that still lives only here.

### The output file header

The authoritative list. A generated file is not much use later without it.

| field | why |
| --- | --- |
| `mute_sampler` version | the sampler changed between runs |
| `mute` version | the physics changed between runs |
| `model`, and the primary and interaction models if `mceq` | the surface flux |
| `atmosphere`, `month` | the seasonal state |
| `overburden`, and the mountain file and `scale`, or the vertical depth | the rock above |
| `medium`, `density` | the rock itself |
| `volume`, and the radius or the dimensions | what `A_perp` was |
| `azimuth_offset` | which way the mountain points |
| `n_sample`, `seed` | reproduce the file exactly |
| the normalisation integral | turn counts into a rate |
| `live_time` | what this many muons mean in seconds |

For HDF5 these are file attributes. For the text format they cannot be comment
lines, because the readers do not skip them, so a second file `<name>.yaml` goes
next to the data.

### Known limitations

- **No muon bundles.** MUTE is a single muon flux. Any study of coincidences or
  multiplicity hits this as a hard limit.
- **No time structure.** The atmosphere is fixed for a run, so seasonal
  variation means running once per month.
- **No event times.** Muons carry no time stamp and the `time` column is zero.
  The live time is in the header, so a Poisson time structure can be put back in
  post-processing. Doing it here would risk the simulation assigning a time as
  well.
- **A fixed charge ratio.** 1.38 everywhere, with no dependence on energy or
  direction, because MUTE carries no charge information.

### Coordinate conventions

- **Azimuth.** As above; the default offset of 0 is almost certainly wrong for
  any real geometry.
- **Direction.** θ is the zenith angle the muon **arrives from**, so the
  direction vector points downward and `d_z < 0`. Writing the travel direction
  instead flips every muon upward.
- **Origin.** Positions are relative to the centre of the sampling surface,
  which is not usually the origin of the simulation geometry.

### PROPOSAL is not needed for LNGS

MUTE ships survival probability tensors for rock at 2.62, 2.65, 2.70, 2.72,
2.80, 2.83, 2.85 and 2.86 g cm⁻³. LNGS uses 2.72. PROPOSAL is only needed to
build a tensor for a density or a medium outside that list.

### Running the notebooks

`pip install -e ".[examples]"`, then start JupyterLab on the `examples`
directory rather than the repository root, so a notebook can import
`mnplotstyle` from beside it.

### What MUTE gives us

One master object, of which everything else in MUTE is an integral:

```python
u_fluxes = mtu.calc_u_fluxes(full_tensor=True)   # shape (28, 91, 20)
```

| axis | grid | size | range |
| --- | --- | --- | --- |
| 0 | `mtc._SLANT_DEPTHS` | 28 | 0.5 to 14 km.w.e. |
| 1 | `mtc.ENERGIES` | 91 | 79 MeV to 1e11 MeV, log spaced |
| 2 | `mtc.ANGLES_FOR_S_FLUXES` | 20 | 0 to 90 deg |

**Use daemonflux.** MUTE still defaults to `mceq`, but Woodley et al. (2024)
show that `model="daemonflux"` is what agrees with the data, and it is the only
option that comes with an uncertainty. MUTE-Sampler sets it explicitly rather
than relying on a default that changes between MUTE versions.
