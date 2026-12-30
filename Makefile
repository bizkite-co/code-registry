.PHONY: help test llms search usages

help: ## Show targets
	@awk 'BEGIN {FS = ":.*?## "}; /^[a-zA-Z_-]+:.*?## / {printf "  %-12s %s\n", $$1, $$2}' $(MAKEFILE_LIST)

test: ## Run tests
	uv run pytest

llms: ## Rescan usages and write LLMs.txt and LLMs-full.txt
	uv run cr llms

usages: ## Rescan which repos call shared tools
	uv run cr usages

search: ## Search every root. Usage: make search q=op-hello
	uv run cr search "$(q)"
