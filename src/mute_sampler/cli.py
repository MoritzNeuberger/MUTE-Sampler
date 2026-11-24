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

_MCEQ_KEYS = ("primary_model", "interaction_model", "atmosphere", "month")

_DEFAULT_OUTPUT = "muons.hdf5"

_EPILOG = """\
example:
  mute-sample --lab LNGS --overburden mountain --mountain lngs \\
      --medium rock --density 2.72 \\
      --volume sphere --radius 1000 --azimuth-offset 181 \\
      --n-sample 1000000 --seed 42 -o lngs_muons.hdf5

Every option is also a key of the YAML config file, written with underscores
instead of dashes. A flag on the command line overrides the file.
"""


def _location(value):
    """Return a named location, or a (latitude, longitude) pair in [degrees]."""

    if "," not in value:
        return value

    latitude, longitude = value.split(",")

    return (float(latitude), float(longitude))


def _defaults():
    """
    Return the default value of every option, taken from the setters.

    The seed is None, which means that _parse draws one.
    """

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
        "seed": None,
        "verbose": mtc.get_verbose(),
        "output": _DEFAULT_OUTPUT,
    }


def _build_parser():
    """Return the argument parser, grouped by where each option goes."""

    from importlib.metadata import version

    import mute_sampler.constants as mtsc

    parser = argparse.ArgumentParser(
        prog="mute-sample",
        description="Sample underground muons from the MUTE flux.",
        epilog=_EPILOG,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("config", nargs="?", help="A YAML file of options.")
    parser.add_argument("--version", action="version", version=version("mute_sampler"))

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
        "Passed to MUTE. The MCEq options are rejected when the model is "
        "daemonflux, which fixes the primary and interaction models itself.",
    )
    flux.add_argument(
        "--model",
        help="Either daemonflux or mceq. The default here is daemonflux, "
        "although MUTE's own default is mceq.",
    )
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
    sampler.add_argument(
        "--volume",
        choices=["sphere", "cuboid"],
        help=f"The shape of the sampling surface (default: {mtsc.get_volume()}).",
    )
    sampler.add_argument(
        "--radius",
        type=float,
        help=f"In [cm], for a sphere (default: {mtsc.get_radius():g}).",
    )
    sampler.add_argument(
        "--dimensions",
        type=float,
        nargs=3,
        help="In [cm], for a cuboid (default: {0}).".format(
            " ".join(f"{d:g}" for d in mtsc.get_dimensions())
        ),
    )
    sampler.add_argument(
        "--azimuth-offset",
        type=float,
        help="In [degrees], from the map azimuth to the simulation one "
        f"(default: {mtsc.get_azimuth_offset():g}). The default is almost "
        "certainly wrong for a real geometry; see the documentation.",
    )
    sampler.add_argument(
        "--n-sample",
        type=int,
        help=f"The number of muons (default: {mtsc.get_n_sample()}).",
    )
    sampler.add_argument(
        "--seed",
        type=int,
        help="The seed of the random number generator. Drawn at random when "
        "it is not given, and always written to the output header.",
    )

    output = parser.add_argument_group("output")
    output.add_argument(
        "-o",
        "--output",
        help="The file to write. The suffix selects the format "
        f"(default: {_DEFAULT_OUTPUT}).",
    )
    output.add_argument(
        "-v",
        "--verbose",
        type=int,
        choices=[0, 1, 2],
        help="How much MUTE and the sampler report (default: 2).",
    )
    output.add_argument(
        "-q",
        "--quiet",
        action="store_const",
        const=0,
        dest="verbose",
        help="The same as --verbose 0.",
    )

    return parser


def _parse(argv):
    """
    Return the options of a run, from a config file and the command line.

    A flag overrides the config file, so a scan over a seed or a density is a
    loop in the shell and needs no edited file.

    An unset seed is drawn here, not in the sampler, so that the run reports it
    and writes it to the header. Two runs are then independent by default.
    """

    import secrets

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

    if options["seed"] is None:
        options["seed"] = secrets.randbelow(2**32)

    return options


def _flux_kwargs(options):
    """Return the surface flux options, in the form MUTE takes them."""

    return {key: options[key] for key in _FLUX_KEYS if options[key] is not None}


def _apply(options):
    """Set the site and sampler options on the two constants modules."""

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    if options["overburden"] == "mountain" and options["mountain"] is None:
        msg = "A mountain overburden needs a profile. Pass --mountain."
        raise ValueError(msg)

    if options["model"] == "daemonflux":
        named = sorted(key for key in _MCEQ_KEYS if options[key] is not None)

        if named:
            flags = ", ".join("--" + key.replace("_", "-") for key in named)
            msg = (
                f"daemonflux refuses the MCEq options {flags}. "
                "It fixes the primary and interaction models itself. "
                "Remove them, or pass --model mceq."
            )
            raise ValueError(msg)

    mtc.set_verbose(options["verbose"])

    mtc.set_output(False)

    mtc.set_lab(options["lab"])
    mtc.set_overburden(options["overburden"])
    mtc.set_medium(options["medium"])
    mtc.set_reference_density(options["density"])

    if options["overburden"] == "mountain":
        mtc.load_mountain(options["mountain"], scale=options["scale"])

    else:
        mtc.set_vertical_depth(options["vertical_depth"] * options["scale"])

    mtsc.set_volume(options["volume"])
    mtsc.set_radius(options["radius"])
    mtsc.set_dimensions(options["dimensions"])
    mtsc.set_azimuth_offset(options["azimuth_offset"])
    mtsc.set_n_sample(options["n_sample"])
    mtsc.set_seed(options["seed"])


def _describe(options):
    """Return the lines that report the configuration a run resolved to."""

    if options["overburden"] == "mountain":
        site = "mountain {0}".format(options["mountain"])
    else:
        site = "flat, {0} km.w.e.".format(options["vertical_depth"])

    if options["volume"] == "sphere":
        surface = "sphere, radius {0:g} cm".format(options["radius"])
    else:
        surface = "cuboid, {0} cm".format(
            " x ".join("{0:g}".format(d) for d in options["dimensions"])
        )

    return [
        "lab          {0} ({1})".format(options["lab"], site),
        "medium       {0}, {1} g cm^-3, slant depths scaled by {2:g}".format(
            options["medium"], options["density"], options["scale"]
        ),
        "surface flux {0}".format(options["model"]),
        "surface      {0}, azimuth offset {1:g} deg".format(
            surface, options["azimuth_offset"]
        ),
        "sampling     {0} muons, seed {1}".format(options["n_sample"], options["seed"]),
        "output       {0}".format(options["output"]),
    ]


def main(argv=None):
    """Sample muons and write them to a file."""

    from importlib.metadata import version

    import mute_sampler
    import mute_sampler.output as mtso
    import mute_sampler.sampling as mtss

    options = _parse(argv)

    # Check the output format before the MUTE calculation, not after it

    mtso.check_format(options["output"])

    _apply(options)

    if options["verbose"] > 0:
        for line in _describe(options):
            print(line)

    muons = mtss.sample_u_muons(**_flux_kwargs(options))

    header = dict(options)
    header["mute_sampler_version"] = mute_sampler.__version__
    header["mute_version"] = version("mute")

    mtso.write(muons, options["output"], header=header)

    print(
        "Wrote {0} muons to {1}, a live time of {2:.4g} s.".format(
            options["n_sample"], options["output"], muons.live_time
        )
    )
