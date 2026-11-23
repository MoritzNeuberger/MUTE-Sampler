from __future__ import annotations
import argparse

_FLUX_KEYS = (
    "model",
    "primary_model",
    "interaction_model",
    "atmosphere",
    "location",
    "month",
)


def _location(value):
    """Return a named location, or a (latitude, longitude) pair in [degrees]."""

    if "," not in value:
        return value

    latitude, longitude = value.split(",")

    return (float(latitude), float(longitude))


def _defaults():
    """Return the default value of every option, taken from the setters."""

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    return {
        "lab": mtc.get_lab(),
        "overburden": mtc.get_overburden(),
        "mountain": None,
        "vertical_depth": mtc.get_vertical_depth(),
        "medium": mtc.get_medium(),
        "density": mtc.get_reference_density(),
        "scale": 1.0,
        "model": "daemonflux",
        "primary_model": None,
        "interaction_model": None,
        "atmosphere": None,
        "location": None,
        "month": None,
        "volume": mtsc.get_volume(),
        "radius": mtsc.get_radius(),
        "dimensions": list(mtsc.get_dimensions()),
        "azimuth_offset": mtsc.get_azimuth_offset(),
        "n_sample": mtsc.get_n_sample(),
        "seed": mtsc.get_seed(),
        "output": "muons.hdf5",
    }


def _build_parser():
    """Return the argument parser, grouped by where each option goes."""

    parser = argparse.ArgumentParser(
        prog="mute-sample",
        description="Generate underground muons from the MUTE flux.",
    )
    parser.add_argument("config", nargs="?", help="A YAML file of options.")

    site = parser.add_argument_group(
        "site", "The laboratory and the rock above it. Passed to MUTE."
    )
    site.add_argument("--lab", help="The name of the laboratory.")
    site.add_argument("--overburden", help="Either flat or mountain.")
    site.add_argument("--mountain", help="A mountain profile name or file.")
    site.add_argument("--vertical-depth", type=float, help="In [km.w.e.].")
    site.add_argument("--medium", help="The rock or water above the laboratory.")
    site.add_argument("--density", type=float, help="In [g cm^-3].")
    site.add_argument(
        "--scale",
        type=float,
        help="Scale every slant depth. This is how a density uncertainty enters.",
    )

    flux = parser.add_argument_group(
        "surface flux",
        "Passed to MUTE. The MCEq options are ignored when the model is "
        "daemonflux, which fixes the primary and interaction models itself.",
    )
    flux.add_argument("--model", help="Either daemonflux or mceq.")
    flux.add_argument(
        "--primary-model",
        help="The primary cosmic ray flux model in MCEq, such as gsf, h3a or gst3.",
    )
    flux.add_argument(
        "--interaction-model",
        help="The hadronic interaction model in MCEq, such as sibyll23c, "
        "qgsjetii04, eposlhc or dpmjetiii191.",
    )
    flux.add_argument(
        "--atmosphere",
        help="Use msis00 for seasonal variations and corsika otherwise.",
    )
    flux.add_argument(
        "--location",
        type=_location,
        help="A name such as USStd or SanGrasso, or a latitude and longitude "
        "as lat,lon in [degrees].",
    )
    flux.add_argument("--month", help="Only with the msis00 atmosphere.")

    sampler = parser.add_argument_group(
        "sampler", "The sampling surface and the run. Specific to mute_sampler."
    )
    sampler.add_argument("--volume", choices=["sphere", "cuboid"])
    sampler.add_argument("--radius", type=float, help="In [cm].")
    sampler.add_argument("--dimensions", type=float, nargs=3, help="In [cm].")
    sampler.add_argument("--azimuth-offset", type=float, help="In [degrees].")
    sampler.add_argument("--n-sample", type=int, help="The number of muons.")
    sampler.add_argument("--seed", type=int)

    output = parser.add_argument_group("output")
    output.add_argument(
        "-o",
        "--output",
        help="The file to write. The suffix selects the format.",
    )

    return parser


def _parse(argv):
    """
    Return the options of a run, from a config file and the command line.

    A flag overrides the config file, so a scan over a seed or a density is a
    loop in the shell and needs no edited file.
    """

    import yaml

    arguments = _build_parser().parse_args(argv)
    options = _defaults()

    if arguments.config is not None:
        with open(arguments.config) as file_in:
            from_file = yaml.safe_load(file_in) or {}

        unknown = set(from_file) - set(options)

        if unknown:
            raise ValueError(
                "{0} {1} not an option. Run mute-sample --help.".format(
                    ", ".join(sorted(unknown)),
                    "is" if len(unknown) == 1 else "are",
                )
            )

        options.update(from_file)

    for key, value in vars(arguments).items():
        if key != "config" and value is not None:
            options[key] = value

    return options


def _flux_kwargs(options):
    """Return the surface flux options, in the form MUTE takes them."""

    return {key: options[key] for key in _FLUX_KEYS if options[key] is not None}


def _apply(options):
    """Set the site and sampler options on the two constants modules."""

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    mtc.set_output(False)

    mtc.set_lab(options["lab"])
    mtc.set_overburden(options["overburden"])
    mtc.set_medium(options["medium"])
    mtc.set_reference_density(options["density"])

    if options["overburden"] == "mountain":
        if options["mountain"] is None:
            msg = "A mountain overburden needs a profile. Pass --mountain."
            raise ValueError(msg)

        mtc.load_mountain(options["mountain"], scale=options["scale"])

    else:
        # Scaling every slant depth is scaling the vertical depth, since
        # X = X_v / cos(theta). This is how a density uncertainty enters a flat
        # overburden, the way scale enters load_mountain for a mountain.

        mtc.set_vertical_depth(options["vertical_depth"] * options["scale"])

    mtsc.set_volume(options["volume"])
    mtsc.set_radius(options["radius"])
    mtsc.set_dimensions(options["dimensions"])
    mtsc.set_azimuth_offset(options["azimuth_offset"])
    mtsc.set_n_sample(options["n_sample"])
    mtsc.set_seed(options["seed"])


def main(argv=None):
    """Generate muons and write them to a file."""

    from importlib.metadata import version

    import mute_sampler
    import mute_sampler.output as mtso
    import mute_sampler.sampling as mtss

    options = _parse(argv)

    # Check the output format before the MUTE calculation, not after it

    mtso.check_writable(options["output"])

    _apply(options)

    muons = mtss.sample_u_muons(**_flux_kwargs(options))

    header = dict(options)
    header["mute_sampler_version"] = mute_sampler.__version__
    header["mute_version"] = version("mute")

    mtso.write(muons, options["output"], header=header)

    print(f"Wrote {options['n_sample']} muons to {options['output']}.")
