import pytest

from spiderbox.core.config import SpiderboxConfig, _validate, load_config
from spiderbox.core.exceptions import ConfigError


class TestDefaults:
    def test_default_values(self):
        config = SpiderboxConfig()
        assert config.stealth == "medium"
        assert config.output == "json"
        assert config.depth == 1
        assert config.verbose is False

    def test_load_without_file(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        config = load_config()
        assert config.stealth == "medium"
        assert config.depth == 1


class TestFileLoading:
    def test_reads_toml(self, tmp_path, monkeypatch):
        toml = tmp_path / "spiderbox.toml"
        toml.write_text('[default]\nstealth = "high"\ndepth = 3\n')
        monkeypatch.chdir(tmp_path)

        config = load_config()
        assert config.stealth == "high"
        assert config.depth == 3

    def test_proxy_section(self, tmp_path, monkeypatch):
        toml = tmp_path / "spiderbox.toml"
        toml.write_text("[proxy]\nquarantine_minutes = 60\nmin_score = 0.5\n")
        monkeypatch.chdir(tmp_path)

        config = load_config()
        assert config.proxy_quarantine_minutes == 60
        assert config.proxy_min_score == 0.5

    def test_bad_toml(self, tmp_path, monkeypatch):
        toml = tmp_path / "spiderbox.toml"
        toml.write_text("this is [not valid {toml")
        monkeypatch.chdir(tmp_path)

        with pytest.raises(ConfigError, match="bad config"):
            load_config()

    def test_cwd_over_home(self, tmp_path, monkeypatch):
        home_dir = tmp_path / "home" / ".spiderbox"
        home_dir.mkdir(parents=True)
        (home_dir / "spiderbox.toml").write_text('[default]\nstealth = "low"\n')

        cwd_toml = tmp_path / "spiderbox.toml"
        cwd_toml.write_text('[default]\nstealth = "high"\n')
        monkeypatch.chdir(tmp_path)

        config = load_config()
        assert config.stealth == "high"


class TestEnvOverrides:
    def test_stealth_from_env(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SPIDERBOX_STEALTH", "high")
        config = load_config()
        assert config.stealth == "high"

    def test_depth_from_env(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SPIDERBOX_DEPTH", "5")
        config = load_config()
        assert config.depth == 5

    def test_bad_depth_ignored(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SPIDERBOX_DEPTH", "abc")
        config = load_config()
        assert config.depth == 1

    def test_env_over_file(self, tmp_path, monkeypatch):
        toml = tmp_path / "spiderbox.toml"
        toml.write_text('[default]\nstealth = "low"\n')
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SPIDERBOX_STEALTH", "high")

        config = load_config()
        assert config.stealth == "high"


class TestCLIOverrides:
    def test_cli_wins(self, tmp_path, monkeypatch):
        toml = tmp_path / "spiderbox.toml"
        toml.write_text('[default]\nstealth = "low"\n')
        monkeypatch.chdir(tmp_path)
        monkeypatch.setenv("SPIDERBOX_STEALTH", "medium")

        config = load_config({"stealth": "high"})
        assert config.stealth == "high"

    def test_none_skipped(self, tmp_path, monkeypatch):
        monkeypatch.chdir(tmp_path)
        config = load_config({"stealth": None, "depth": 5})
        assert config.stealth == "medium"
        assert config.depth == 5


class TestValidation:
    def test_bad_stealth(self):
        c = SpiderboxConfig(stealth="extreme")
        with pytest.raises(ConfigError, match="stealth"):
            _validate(c)

    def test_bad_output(self):
        c = SpiderboxConfig(output="parquet")
        with pytest.raises(ConfigError, match="output"):
            _validate(c)

    def test_negative_depth(self):
        c = SpiderboxConfig(depth=-1)
        with pytest.raises(ConfigError, match="depth"):
            _validate(c)

    def test_bad_min_score(self):
        c = SpiderboxConfig(proxy_min_score=1.5)
        with pytest.raises(ConfigError, match="min_score"):
            _validate(c)

    def test_bad_confidence(self):
        c = SpiderboxConfig(min_confidence=-0.1)
        with pytest.raises(ConfigError, match="min_confidence"):
            _validate(c)

    def test_valid_passes(self):
        _validate(SpiderboxConfig())
