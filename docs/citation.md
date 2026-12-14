# Citation

Three things need a citation: MUTE-Sampler, MUTE, and the mountain map.

## MUTE-Sampler

The repository holds a
[`CITATION.cff`](https://github.com/MoritzNeuberger/MUTE-Sampler/blob/main/CITATION.cff)
file. On GitHub, use the "Cite this repository" button in the sidebar, which
makes a BibTeX or an APA entry from it.

Give the version you used. `mute-sample` writes it into the output header as
`mute_sampler_version`, and `mute_sampler.__version__` reports it.

```bibtex
@software{MUTE-Sampler,
  author  = {Neuberger, Moritz},
  title   = {MUTE-Sampler},
  url     = {https://github.com/MoritzNeuberger/MUTE-Sampler},
  version = {0.1.0},
  year    = {2026}
}
```

MUTE-Sampler has no DOI yet.

## MUTE

MUTE calculates the intensities that MUTE-Sampler draws muons from, so a
result that uses MUTE-Sampler is a result that uses MUTE. MUTE asks for the
following.

> Please cite <https://inspirehep.net/literature/1927720> for MUTE v1-2 and
> <https://inspirehep.net/literature/2799258> for MUTE v3.
>
> The current version of MUTE can be cited with the
> [Zenodo DOI](https://zenodo.org/record/5791812).
>
> The citations for the models and propagation tools used by MUTE can be found
> in the [MCEq](https://github.com/afedynitch/MCEq#please-cite-our-work) and
> [PROPOSAL](https://github.com/tudo-astroparticlephysics/PROPOSAL#how-to-cite-proposal)
> documentation.

The two records are:

```bibtex
@article{Fedynitch:2021ima,
    author = "Fedynitch, Anatoli and Woodley, William and Piro, Marie-Cecile",
    title = "{On the Accuracy of Underground Muon Intensity Calculations}",
    eprint = "2109.11559",
    archivePrefix = "arXiv",
    primaryClass = "astro-ph.HE",
    doi = "10.3847/1538-4357/ac5027",
    journal = "Astrophys. J.",
    volume = "928",
    number = "1",
    pages = "27",
    year = "2022"
}

@article{Woodley:2024eln,
    author = "Woodley, William and Fedynitch, Anatoli and Piro, Marie-C{\'e}cile",
    title = "{Cosmic ray muons in laboratories deep underground}",
    eprint = "2406.10339",
    archivePrefix = "arXiv",
    primaryClass = "hep-ph",
    doi = "10.1103/PhysRevD.110.063006",
    journal = "Phys. Rev. D",
    volume = "110",
    number = "6",
    pages = "063006",
    year = "2024"
}
```

The default surface flux model is `daemonflux`, which has its own citation.
See the [daemonflux repository](https://github.com/mceq-project/daemonflux).

## The mountain map

MUTE asks that the mountain profile be cited as well. The profile is the map
that `--mountain` loads, and each one has its own source. MUTE lists them in
its documentation.

A run with `--overburden flat` uses no map and needs no such citation.
