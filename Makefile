# Catppuccin for Grafana (unofficial).
#   make up      Grafana with the theme and a sample board on http://127.0.0.1:3000
#   make build   regenerate themes/ and the plugin from palette/palette.json
#   make test    validate the theme definitions

GRAFANA_PORT ?= 3000
export GRAFANA_PORT

.PHONY: build test up down

build:
	python3 scripts/build.py

# Needs uv (https://docs.astral.sh/uv/) for the one test dependency. The first
# run downloads Grafana's theme schema into .cache/.
test:
	uv run --no-project --with jsonschema==4.26.0 python -m unittest discover -s tests -v

up:
	docker compose up -d --wait
	@echo "Grafana: http://127.0.0.1:$(GRAFANA_PORT)"

down:
	docker compose down
