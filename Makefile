PYTHON ?= python3
PORT ?= 4174

.PHONY: check validate test index progress serve new-experiment new-resource new-style-direction

check: validate test index

validate:
	$(PYTHON) scripts/validate_repo.py

test:
	$(PYTHON) -m unittest discover -s tests -v

index:
	$(PYTHON) scripts/build_index.py

progress:
	$(PYTHON) scripts/progress_report.py

serve: index
	$(PYTHON) -m http.server $(PORT) --directory site

new-experiment:
	@echo 'Usage: $(PYTHON) scripts/new_experiment.py "Experiment title" --capability CAP-0002 --style-direction SD-0001'

new-resource:
	@echo 'Usage: $(PYTHON) scripts/new_resource.py "Resource name" --category generative-image --type hosted-service --url https://example.com/'

new-style-direction:
	@echo 'Usage: $(PYTHON) scripts/new_style_direction.py "Direction name" --resource RES-0001'
