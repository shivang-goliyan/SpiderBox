# Deployment Guide

## Project: spiderbox
## Target: PyPI package + Docker image (local tool, no server deployment)
## Date: March 12, 2026

---

## What "Deployment" Means for spiderbox

spiderbox is a CLI tool, not a web service. "Deployment" means:
1. Making it `pip install`-able (local or from PyPI)
2. Providing a Docker image for environments where system dependencies are tricky
3. Setting up the GitHub repo for a professional open-source project

There is no server to deploy, no hosting to configure, no domain to set up.

---

## Prerequisites

- [ ] Python 3.12+ installed
- [ ] Git installed
- [ ] GitHub account
- [ ] (Optional) Docker installed
- [ ] (Optional) PyPI account for publishing

---

## Local Development Setup

### 1. Clone and install
```bash
git clone https://github.com/REPLACE_WITH_GITHUB_NAME/spiderbox.git
cd spiderbox
python -m venv .venv
source .venv/bin/activate  # Linux/Mac
pip install -e ".[dev]"
```

### 2. Install Playwright browsers
```bash
playwright install chromium
```
This downloads ~100MB. Only Chromium is needed — don't install all browsers.

### 3. Set up environment
```bash
cp .env.example .env
# Edit .env if you have proxy credentials or 2Captcha key
```

### 4. Initialize database
```bash
spiderbox --version  # First run creates ~/.spiderbox/data.db
```

### 5. Verify
```bash
spiderbox --help
spiderbox detect https://example.com
```

---

## Running Tests

```bash
# All tests
pytest

# With coverage
pytest --cov=spiderbox

# Type checking
mypy spiderbox --strict

# Linting
ruff check spiderbox
ruff format --check spiderbox
```

---

## Docker Setup

### Build
```bash
docker build -t spiderbox .
```

### Run
```bash
# Basic usage
docker run spiderbox detect https://example.com

# With proxy configuration
docker run -v ~/.spiderbox:/home/app/.spiderbox spiderbox crawl https://example.com

# Interactive
docker run -it -v $(pwd)/output:/output spiderbox crawl https://example.com --output json --output-dir /output
```

### docker-compose (for V2 with Redis)
```bash
docker-compose up -d  # Starts Redis
docker-compose run spiderbox crawl https://example.com
```

---

## Building for Distribution

### Build wheel
```bash
pip install build
python -m build
# Creates dist/spiderbox-0.1.0-py3-none-any.whl and .tar.gz
```

### Test the built package
```bash
# Create a fresh venv to test
python -m venv /tmp/test-venv
source /tmp/test-venv/bin/activate
pip install dist/spiderbox-0.1.0-py3-none-any.whl
playwright install chromium
spiderbox --version
spiderbox detect https://example.com
```

### Publish to PyPI (when ready)
```bash
pip install twine
twine upload dist/*
```

### Publish to TestPyPI first (recommended)
```bash
twine upload --repository testpypi dist/*
pip install --index-url https://test.pypi.org/simple/ spiderbox
```

---

## GitHub Repository Setup

### 1. Create repo
- Public repository
- No template
- Add .gitignore for Python (already in project)
- MIT License (already in project)

### 2. Push initial code
```bash
git remote add origin https://github.com/REPLACE_WITH_GITHUB_NAME/spiderbox.git
git push -u origin main
```

### 3. GitHub Actions CI
Already configured in `.github/workflows/ci.yml`. Runs on push and PR:
- pytest on Python 3.12
- mypy strict
- ruff check + format

### 4. Repository settings
- Enable Issues
- Add topics: python, web-scraping, anti-detection, playwright, scraping-framework
- Add description: "Intelligent web scraping framework with anti-detection engine"

### 5. Releases
When tagging a release:
```bash
git tag v0.1.0
git push origin v0.1.0
```
Create a GitHub release from the tag with changelog.

---

## Environment Variables Reference

| Variable | Purpose | Default | Required |
|----------|---------|---------|----------|
| SPIDERBOX_DB_PATH | SQLite database location | ~/.spiderbox/data.db | No |
| SPIDERBOX_PROXY_FILE | Path to proxy list (one per line) | — | No |
| SPIDERBOX_2CAPTCHA_KEY | 2Captcha API key (V2 feature) | — | No |
| SPIDERBOX_LOG_LEVEL | Override log level | INFO | No |
| SPIDERBOX_CONFIG | Custom config file path | ./spiderbox.toml | No |

---

## Troubleshooting

**"playwright not found" after pip install:**
Run `playwright install chromium` separately. Playwright doesn't auto-download browsers on pip install.

**curl_cffi build fails:**
Requires C compiler and libcurl development headers. On Ubuntu: `apt install build-essential libcurl4-openssl-dev`. On Mac: `brew install curl`. Docker image handles this automatically.

**Permission denied on ~/.spiderbox/:**
spiderbox creates this directory with 0700 permissions. Ensure your user owns the home directory. Override with `SPIDERBOX_DB_PATH`.

**CI failing on Playwright tests:**
Playwright needs `playwright install --with-deps chromium` in CI (the `--with-deps` flag installs system libraries). This is configured in the CI workflow.
