from __future__ import annotations

import yaml

from mute_sampler.cli import _apply, _parse


def test_the_config_and_the_flags_use_the_same_names(tmp_path):

    config = tmp_path / "run.yaml"
    config.write_text(yaml.safe_dump({"n_sample": 500, "seed": 7, "radius": 250.0}))

    from_config = _parse([str(config)])
    from_flags = _parse(["--n-sample", "500", "--seed", "7", "--radius", "250.0"])

    assert from_config["n_sample"] == from_flags["n_sample"] == 500
    assert from_config["seed"] == from_flags["seed"] == 7
    assert from_config["radius"] == from_flags["radius"] == 250.0


def test_a_flag_overrides_the_config(tmp_path):

    config = tmp_path / "run.yaml"
    config.write_text(yaml.safe_dump({"n_sample": 500, "seed": 7}))

    result = _parse([str(config), "--seed", "99"])

    assert result["seed"] == 99
    assert result["n_sample"] == 500


def test_the_defaults_come_from_the_setters():

    import mute_sampler.constants as mtsc

    mtsc.clear()

    result = _parse([])

    assert result["n_sample"] == mtsc.get_n_sample()
    assert result["volume"] == mtsc.get_volume()
    # daemonflux is the mute_sampler choice. The rest are left for MUTE to
    # default, so that mute_sampler cannot drift away from it.

    assert result["model"] == "daemonflux"

    for key in ("primary_model", "interaction_model", "atmosphere", "location"):
        assert result[key] is None


def test_the_mceq_options_parse():

    result = _parse(
        [
            "--model",
            "mceq",
            "--primary-model",
            "h3a",
            "--interaction-model",
            "qgsjetii04",
            "--location",
            "SanGrasso",
            "--atmosphere",
            "msis00",
            "--month",
            "July",
        ]
    )

    assert result["primary_model"] == "h3a"
    assert result["interaction_model"] == "qgsjetii04"
    assert result["location"] == "SanGrasso"
    assert result["month"] == "July"


def test_a_location_can_be_given_as_coordinates():

    # MCEq takes a (latitude, longitude) pair for a site it does not name

    result = _parse(["--location", "46.472,-81.187"])

    assert result["location"] == (46.472, -81.187)


def test_unset_flux_options_are_left_to_mute():

    from mute_sampler.cli import _flux_kwargs

    result = _flux_kwargs(_parse([]))

    # Only what mute_sampler chose, so MUTE applies the defaults it has

    assert result == {"model": "daemonflux"}


def test_mute_options_are_not_checked_here():

    # MUTE accepts or refuses the values. A name mute_sampler does not
    # recognise has to pass through rather than be rejected at the door.

    result = _parse(["--primary-model", "something_new", "--overburden", "lake"])

    assert result["primary_model"] == "something_new"
    assert result["overburden"] == "lake"


def test_the_flux_options_reach_mute():

    from mute_sampler.cli import _flux_kwargs

    result = _flux_kwargs(
        _parse(["--model", "mceq", "--primary-model", "gst3", "--month", "January"])
    )

    assert result["model"] == "mceq"
    assert result["primary_model"] == "gst3"
    assert result["month"] == "January"
    assert "n_sample" not in result


def test_apply_reaches_both_constants_modules():

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    mtc.clear()
    mtsc.clear()

    _apply(
        _parse(
            [
                "--lab",
                "LNGS",
                "--overburden",
                "flat",
                "--density",
                "2.72",
                "--volume",
                "cuboid",
                "--dimensions",
                "100",
                "200",
                "300",
                "--n-sample",
                "4321",
                "--seed",
                "11",
                "--azimuth-offset",
                "141.6",
            ]
        )
    )

    assert mtc.get_lab() == "LNGS"
    assert mtc.get_overburden() == "flat"
    assert mtsc.get_volume() == "cuboid"
    assert mtsc.get_dimensions() == (100.0, 200.0, 300.0)
    assert mtsc.get_n_sample() == 4321
    assert mtsc.get_seed() == 11
    assert mtsc.get_azimuth_offset() == 141.6


def test_an_unknown_config_key_is_refused(tmp_path):

    config = tmp_path / "run.yaml"
    config.write_text(yaml.safe_dump({"n_sample": 500, "nonsense": 1}))

    try:
        _parse([str(config)])
    except ValueError as error:
        assert "nonsense" in str(error)
    else:
        raise AssertionError("An unknown config key must be refused.")


def test_scale_reaches_a_flat_overburden():

    # Without this --scale is silently ignored for a flat overburden, and a
    # density scan writes identical files.

    import mute.constants as mtc

    import mute_sampler.constants as mtsc

    mtc.clear()
    mtsc.clear()

    _apply(
        _parse(["--overburden", "flat", "--vertical-depth", "3.1", "--scale", "1.06"])
    )

    assert mtc.get_vertical_depth() == 3.1 * 1.06


def test_a_mountain_without_a_profile_is_refused():

    try:
        _apply(_parse(["--overburden", "mountain"]))
    except ValueError as error:
        assert "--mountain" in str(error)
    else:
        raise AssertionError("A mountain overburden needs a profile.")


def test_an_unknown_output_suffix_is_refused_before_sampling(monkeypatch):

    # The point is the ordering: without the check the whole MUTE calculation
    # runs first and is then thrown away.

    import mute_sampler.cli as cli
    import mute_sampler.sampling as mtss

    def fail(*args, **kwargs):
        raise AssertionError("The sampler must not run for a bad output suffix.")

    monkeypatch.setattr(mtss, "sample_u_muons", fail)
    monkeypatch.setattr(cli, "_apply", fail)

    try:
        cli.main(["-o", "muons.xyz"])
    except ValueError as error:
        assert "xyz" in str(error)
    else:
        raise AssertionError("An unknown output suffix must be refused.")


def test_daemonflux_refuses_the_mceq_options():

    import pytest

    with pytest.raises(ValueError, match="daemonflux refuses"):
        _apply(_parse(["--month", "January"]))


def test_the_mceq_model_accepts_the_mceq_options():

    import mute.constants as mtc

    _apply(_parse(["--model", "mceq", "--month", "January", "--primary-model", "gsf"]))

    assert mtc.get_lab()


def test_an_unset_seed_is_drawn_so_two_runs_differ():

    # The seed goes into the output header, so a drawn one is still
    # reproducible. A fixed default would make two runs the same muons.

    first = _parse([])["seed"]
    second = _parse([])["seed"]

    assert first != second
    assert 0 <= first < 2**32


def test_an_explicit_seed_wins_over_the_drawn_one():

    assert _parse(["--seed", "7"])["seed"] == 7
    assert _parse(["--seed", "0"])["seed"] == 0
