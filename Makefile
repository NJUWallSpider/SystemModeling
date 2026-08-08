MPLCONFIGDIR ?= /tmp/systemmodeling-mpl
UV_RUN = uv run

.PHONY: sync lint unit verify test quick experiment replication paper reproduce

sync:
	uv sync --frozen

lint:
	$(UV_RUN) ruff check dro_portfolio.py reproduce_yang2006.py scripts/verify_artifacts.py tests

unit:
	$(UV_RUN) pytest -q

verify:
	$(UV_RUN) python scripts/verify_artifacts.py

test: lint unit verify

quick:
	MPLCONFIGDIR=$(MPLCONFIGDIR) $(UV_RUN) python dro_portfolio.py --quick --output /tmp/systemmodeling-quick

experiment:
	MPLCONFIGDIR=$(MPLCONFIGDIR) $(UV_RUN) python dro_portfolio.py

replication:
	MPLCONFIGDIR=$(MPLCONFIGDIR) $(UV_RUN) python reproduce_yang2006.py

paper:
	cd paper && latexmk -pdf -interaction=nonstopmode -halt-on-error cifer2026_paper.tex

reproduce: experiment replication paper test
