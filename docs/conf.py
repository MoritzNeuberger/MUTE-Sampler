from __future__ import annotations

from importlib.metadata import version as _version

project = "MUTE-Sampler"
copyright = "2026, Moritz Neuberger"
author = "Moritz Neuberger"
release = _version("mute_sampler")
version = release

extensions = [
    "sphinx.ext.autodoc",
    "sphinx.ext.napoleon",
    "sphinx.ext.mathjax",
    "sphinx_copybutton",
    "sphinx_togglebutton",
    "sphinx_inline_tabs",
    # myst_nb only. It loads myst_parser itself and re-registers ".md" with
    # override=True, so listing myst_parser as well raises
    # "source_suffix '.md' is already registered".
    "myst_nb",
]

myst_enable_extensions = [
    "colon_fence",
    "substitution",
    "attrs_block",
    "deflist",
    "dollarmath",
]
myst_heading_anchors = 3

# The notebooks are committed with their output. Executing them needs the MUTE
# data files, which is a long download and a long calculation, so the build
# renders what is stored.
nb_execution_mode = "off"
nb_merge_streams = True

napoleon_numpy_docstring = True
napoleon_google_docstring = False

autodoc_default_options = {
    "members": True,
    "member-order": "bysource",
    "show-inheritance": False,
}
autodoc_typehints = "description"
add_module_names = False


html_theme = "furo"
html_title = f"{project} {version}"
html_theme_options = {
    "source_repository": "https://github.com/MoritzNeuberger/MUTE-Sampler",
    "source_branch": "main",
    "source_directory": "docs",
}

exclude_patterns = ["_build", "**.ipynb_checkpoints"]
nitpicky = False
