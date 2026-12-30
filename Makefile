# `make help` lists the targets.
.PHONY: help test site book mutation concurrency outputs

LABS = covered coverage reduction evidence properties metamorphic differential fuzzing integration contract security operational schedule one_change

help: ## list the targets
	@grep -E '^[a-z-]+:.*##' $(MAKEFILE_LIST) | sed 's/:.*## /\t/'

test: ## includes, links and chapter shape
	python3 -m unittest discover -t . -s tests

site: ## build the book into book/
	mdbook build

book: ## preview the book
	mdbook serve --open

mutation: ## mutation testing: slow, and its counts differ between runs
	sh lab/mutation.sh

concurrency: ## concurrency bugs: the counts depend on the scheduler
	sh lab/concurrency.sh

outputs: ## run every experiment again and compare with the book
	lab/check.sh $(LABS)
