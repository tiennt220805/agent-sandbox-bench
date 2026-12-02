.PHONY: lab-up lab-seed lab-selftest lab-reset lab-down images dev measure measure-ablation report verify replay clean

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

# --- measurement ---------------------------------------------------------------

HARNESS = ROOT=$(CURDIR) HOST_UID=$$(id -u) HOST_GID=$$(id -g) \
	docker compose --profile tools run --rm harness python -u harness/orchestrator.py
CONFIGS ?= baseline,hardened

images:
	docker compose --profile tools build executor devbox harness

# Development run: 1 run, no warm-up, results/<id>-dev (git-ignored, not for the report).
# Narrow it with ONLY=id1,id2 and CONFIGS=baseline.
dev: images
	$(HARNESS) --dev --runs 1 --no-warmup --configs $(CONFIGS) $(if $(ONLY),--only $(ONLY))

# Official run (plan 4.7): fresh lab, DNS/reachability self-test, warm-up + 5 runs.
measure: images lab-reset lab-selftest
	$(HARNESS) --label measure --runs 5 --configs baseline,hardened,allowlist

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
