.RECIPEPREFIX = >
.PHONY: run local test

run:
> docker build -t bond-engine .
> docker run --rm -v "$(CURDIR)/out:/app/out" bond-engine

local:
> PYTHONPATH=src python -m bond_engine --input data/sample_bonds.json --output out/results.json

test:
> PYTHONPATH=src python -m pytest -q
