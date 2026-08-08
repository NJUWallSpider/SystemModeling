# Repository guidance

The authoritative workflow is documented in `README.md` and automated by the
root `Makefile`.

- `dro_portfolio.py` is the final public-data experiment.
- `reproduce_yang2006.py` is the separate moment-matched partial replication.
- `data/` contains frozen inputs; do not silently replace them with newer
  upstream downloads.
- `cifer_results/` contains committed paper artifacts and a hash manifest.
- `paper/` contains the anonymous CIFEr source and compiled PDF.
- `archive/` is historical and must not be imported by authoritative code.

Use the locked environment and keep outputs deterministic:

```bash
uv sync --frozen
make test
make quick
```

Before changing reported results, run `make reproduce` and confirm that the
paper, CSV tables, figures, and manifests are updated together.
