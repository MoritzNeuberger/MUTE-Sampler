# How it works

Each section below is a short summary. The notebook it points to carries the
derivation, the checks and the rest of the figures.

## The sampling method

An initial muon is defined by three numbers: the azimuth $\phi$ and the zenith angle $\theta$ it
arrives from, and its energy $E$. The zenith angle is measured from the
vertical, and the azimuth runs from the +x axis of the simulation towards +y.

The three depend on each other. The slant depth depends on both angles, and the
energy spectrum depends on the slant depth. To sample the joint distribution,
the sampler uses the chain rule to factor it into three conditional
distributions:

$$p(\phi, \theta, E) = p(\phi)\; p(\theta \mid \phi)\; p(E \mid \theta, \phi)$$

### The inputs

MUTE's flux tensor $f(X, E, \theta)$ does not depend on the azimuth. The
mountain supplies it with the slant depth map, $X(\theta, \phi)$. The intensity
$I(\theta, \phi)$ is the tensor integrated over energy and read at that slant
depth.

![The slant depth map and the intensity read through it](../examples/figs/method_tables.png)

Provided a sampling surface, to get the probability distribution over solid
angle, the intensity is multiplied by the projected area of the surface in that
direction, $A_\perp(\theta, \phi)$, resulting in the weights

$$w(\theta, \phi) = I(\theta, \phi)\; A_\perp(\theta, \phi)$$

![The projected area of a sphere and a cuboid](../examples/figs/method_sampling_surface.png)

For a sphere $A_\perp = \pi R^2$ in every direction, so the weights are the
intensity rescaled. A cuboid departs from that: see [below](#the-sampling-surfaces).

### The three steps

1. Azimuth, from the weights integrated over $\cos\theta$. Piecewise linear,
   so the inverse is the quadratic formula.
2. Zenith, given that azimuth. The azimuth falls between two columns of the
   map and the conditional is their blend, sampled by picking one column with
   the right probability and inverting it.
3. Energy, given that direction. The slant depth comes from a bilinear
   interpolation of the map. The energy is sampled from the tensor at that slant depth and zenith.

{doc}`/notebooks/example_sampling_method` takes each step through both a distribution and a single fixed
uniform number.

### The sampling surfaces

The number of muons crossing the sampling surface is

$$\frac{\mathrm{d}N}{\mathrm{d}t} = \int I(\theta,\phi,E)\;
A_\perp(\theta,\phi)\;\mathrm{d}\Omega\,\mathrm{d}E$$

so the surface enters only through $A_\perp$.

A sphere exposes a disc of area $\pi R^2$ in every direction. A cuboid with sides
$x, y, z$ exposes

$$A_\perp = yz\,|u_x| + xz\,|u_y| + xy\,|u_z|$$

with $u_x$, $u_y$ and $u_z$ the entries of a unit vector pointing in the
direction of the muon.

![Angular distributions for the two surfaces](../examples/figs/surfaces_angles.png)

A cuboid favours directions that see a large face. This is the real geometric
acceptance, but it does mean the sampled angles are no longer MUTE's, so
comparisons to it need the sphere, which leaves the angular distribution
unchanged.

{doc}`/notebooks/example_sampling_surfaces` illustrates sampling surfaces and the effect on the angular distribution.

## Validation

Two independent references: MUTE itself, which computes the same integrals by a
different path, and the published MUSUN figures. The former allows a cross-check
of the implementation, the latter a check against the literature.

### Against MUTE

![Angular distributions against MUTE](../examples/figs/validation_mute_angles.png)

![Energy spectrum against MUTE](../examples/figs/validation_mute_energy.png)

The energy spectrum agrees within the statistical error, with a
Kolmogorov-Smirnov deviation of 0.00073 against a 95 % critical value of
0.00215. The rate sits 0.4 % above MUTE's, because MUTE integrates the azimuth
over 0 to 359 degrees and never counts the cell that wraps back to 0.

### Against MUSUN

![Energy spectrum against MUSUN](../examples/figs/validation_musun_spectrum.png)

![Azimuthal distribution against MUSUN](../examples/figs/validation_musun_azimuth.png)

Traced from [^1]. Both traced curves are MUSUN output. The sampling surface dimensions are not given in the paper, meaning this comparison is only qualitative.

{doc}`/notebooks/example_validation` produces every number and figure above.

## Systematic studies

A systematic scan of MUTE's input allows to study the effect on the resulting
underground muon spectra. The main difference is the muon rate, but the shape of
the spectra can also be affected.

![The rock density scan, energy](../examples/figs/scan_rock_energy.png)

Varying the rock density of LNGS according to the quoted uncertainty of
±0.05 g cm⁻³, the rate changes by −8.9 % to +9.8 %, while the energy spectrum
varies by ∓1.4 % above 1 TeV.

![The daemonflux uncertainty, energy](../examples/figs/scan_daemonflux_energy.png)

Varying the daemonflux input according to its uncertainty band, the rate changes
by ±3.3 %, and the energy spectrum by −4.2 % to +3.9 % above 1 TeV.

![The primary model scan, energy](../examples/figs/scan_primary_energy.png)

Varying the primary model, the rate drops by 19 % to 24 % with respect to
daemonflux, while the energy spectrum varies by −9.2 % to +4.9 % above 1 TeV.

![The interaction model scan, energy](../examples/figs/scan_interaction_energy.png)

Varying the hadronic interaction model, the rate drops by 14 % to 26 % with
respect to daemonflux, while the energy spectrum stays within −1.1 % to +2.4 %
above 1 TeV.

Below 1 TeV every variation leaves the spectrum within 1 %. The high energy
region can still matter for the showers the muons induce.

{doc}`/notebooks/example_input_scans` runs all four scans.


[^1]: V.A. Kudryavtsev, Computer Physics Communications, Volume 180, Issue 3, 2009 (10.1016/j.cpc.2008.10.013)
