# Model and historical analog build

The Dhan index archive and source manifests are retained on the VPS and not included in Git. Run the frozen model export scripts with the archived modules loaded as in the research verification environment. Their parity tests cover 1,416 forecasts per model. The model artifacts in this snapshot are already pinned by the runtime checksum. Do not replace them silently.

With authorized input and the runtime module directory on the Python path:

```sh
PYTHONPATH=src/forecast python3 -B research/model_build/build_analogs.py /path/to/pinned/nifty.json /path/to/analog.json
```

This only accepts the pinned source archive and pre-cutoff development window. No executable fills or trade authority are generated. Without the artefact, the workspace must not display matched-market history.
