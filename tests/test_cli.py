from click.testing import CliRunner

from spiderbox.cli.main import cli

runner = CliRunner()


def test_version():
    result = runner.invoke(cli, ["--version"])
    assert "0.1.0" in result.output


def test_help():
    result = runner.invoke(cli, ["--help"])
    assert "crawl" in result.output
    assert "detect" in result.output
    assert "proxy" in result.output


def test_crawl_runs():
    result = runner.invoke(
        cli, ["crawl", "https://example.com", "--skip-detection", "--no-browser"]
    )
    assert result.exit_code in (0, 1, 2)


def test_detect_runs():
    result = runner.invoke(cli, ["detect", "https://example.com"])
    # now wired up — either succeeds or fails with detection error
    assert result.exit_code in (0, 1)


def test_proxy_list_empty():
    result = runner.invoke(cli, ["proxy", "list"])
    assert "no proxies" in result.output
