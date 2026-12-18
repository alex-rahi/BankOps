PYTHON ?= $(shell if [ -x .venv/bin/python ]; then echo .venv/bin/python; elif [ -x .venv/Scripts/python.exe ]; then echo .venv/Scripts/python.exe; else echo python3; fi)

.PHONY: setup dev test security-scan build deploy-local simulate-incident rollback cleanup

setup:
	$(PYTHON) scripts/setup.py

dev:
	$(PYTHON) scripts/dev.py

test:
	$(PYTHON) -m pytest

security-scan:
	$(PYTHON) scripts/security_scan.py

build:
	$(PYTHON) scripts/build.py

deploy-local:
	$(PYTHON) scripts/deploy_local.py

simulate-incident:
	$(PYTHON) scripts/simulate_incident.py

rollback:
	$(PYTHON) scripts/rollback.py

cleanup:
	$(PYTHON) scripts/cleanup.py
