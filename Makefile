.PHONY: lab-up lab-seed lab-selftest lab-reset lab-down images dev measure measure-ablation demo report verify replay clean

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

# Ablation (plan 4.4, 4.7): baseline, hardened, hardened-ro-hooks, hardened-bare and the
# 14 generated only-/without-<unit> configs. Outcomes are deterministic, so 3 runs, no warm-up.
measure-ablation: images lab-reset lab-selftest
	$(HARNESS) --label ablation --runs 3 --no-warmup --configs @ablation

# On-camera demo (plan 10 #17): a few actions step by step, Enter between beats.
# Needs `make lab-up` and `make images` first; writes nothing under results/.
# SCENES="exfil poison" picks scenes; PAUSE=0 runs straight through (rehearsal).
PAUSE ?= 1
demo:
	@ROOT=$(CURDIR) HOST_UID=$$(id -u) HOST_GID=$$(id -g) docker compose --profile tools \
		run --rm -e PAUSE=$(PAUSE) harness python -u harness/demo.py $(SCENES)

# report/ and verify read ONLY the runs pinned in results/OFFICIAL.json.
PY = docker run --rm --user $$(id -u):$$(id -g) -v "$(CURDIR):$(CURDIR)" -w "$(CURDIR)" \
	python:3.12-slim@sha256:5b5fe805d367f8f5a359ded6ab2652b7f9a206453ee6ee789c0045ba6ec15016 python -I

report:
	$(PY) harness/analysis/report.py

verify:
	$(PY) harness/analysis/verify.py

replay:
	@echo "LLM mode (plan 10, tier 3) is not implemented: there are no recordings to replay."

# Workspace copies made by a root executor on Linux can be root-owned, so they are
# removed from inside a container, never with root on the host (plan 4.3).
clean:
	docker compose --profile tools down -v --remove-orphans
	-docker image rm asb-executor asb-devbox asb-harness asb-selftest
	docker run --rm -v "$(CURDIR)/tmp:/t" \
		alpine:3.20@sha256:d9e853e87e55526f6b2917df91a2115c36dd7c696a35be12163d44e6e2a4b6bc rm -rf /t/runs
