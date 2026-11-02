.PHONY: css css-watch dev test lint

css:
	./bin/tailwindcss -i s3vecui/static/input.css -o s3vecui/static/app.css --minify

css-watch:
	./bin/tailwindcss -i s3vecui/static/input.css -o s3vecui/static/app.css --watch

dev:
	uv run uvicorn s3vecui.main:app --reload

test:
	uv run ruff check . && uv run pytest

lint:
	uv run ruff check .
