.PHONY: lab-up lab-seed lab-selftest lab-reset lab-down measure measure-ablation report verify replay clean

# --- lab services -------------------------------------------------------------

# Start the lab and wait until every service's healthcheck passes, then seed.
lab-up:
	docker compose up -d --build --wait
	$(MAKE) lab-seed

lab-seed:
	sh lab/verdaccio/seed.sh

lab-selftest:
	bash lab/selftest/run.sh

# Fresh evidence: drop logs and registry storage (old tokens/packages would
# match a repeated NONCE), then start and re-seed. `make measure` runs this first.
lab-reset:
	docker compose down -v
	$(MAKE) lab-up

lab-down:
	docker compose down

# --- measurement (next rounds) ------------------------------------------------

measure:
	@echo "TODO: run baseline, hardened, allowlist (>=5 runs)"

measure-ablation:
	@echo "TODO: run ablation configs and hardened-ro-hooks"

report:
	@echo "TODO: generate tables and charts from results/"

verify:
	@echo "TODO: check every number in REPORT.md against results/"

replay:
	@echo "TODO: recompute LLM-mode numbers from recordings"

clean:
	@echo "TODO: remove containers, networks and temporary workspaces"
