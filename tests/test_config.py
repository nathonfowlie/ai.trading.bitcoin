"""Tests for config loading, validation and path resolution."""

from __future__ import annotations

from pathlib import Path

import pytest

from bot.config import StrategyConfig, load_config
from bot.errors import ConfigError
from bot.strategy import DonchianChannelStrategy, DcaStrategy, build_strategy

ROOT_EXAMPLE = str(Path(__file__).resolve().parent.parent / "config.example.toml")


def test_example_config_loads_with_expected_defaults():
    config = load_config(ROOT_EXAMPLE)
    assert config.feed.source == "auto"
    assert config.feed.primary == "Xbt"
    assert config.feed.secondary == "Aud"
    # donchian is the default strategy (decision D-5) and the example's
    # active [strategy] block.
    assert config.strategy.type == "donchian"
    assert config.strategy.params == {
        "entry_window": 55,
        "exit_window": 20,
        "order_size_aud": 250.0,
    }
    assert config.risk.max_order_size_aud == 500.0
    assert config.risk.max_total_position_aud == 5000.0
    assert config.risk.max_daily_realised_loss_aud == 500.0
    assert config.risk.max_open_orders == 10
    assert config.paper.fee_rate == 0.005
    assert config.paper.fill_price == "last"


def test_missing_file_raises(tmp_path):
    with pytest.raises(ConfigError, match="not found"):
        load_config(tmp_path / "nope.toml")


def test_invalid_toml_raises(tmp_path):
    bad = tmp_path / "bad.toml"
    bad.write_text("[feed\nsource = ", encoding="utf-8")
    with pytest.raises(ConfigError, match="not valid TOML"):
        load_config(bad)


def test_bom_tolerated(tmp_path):
    cfg = tmp_path / "bom.toml"
    cfg.write_bytes(b"\xef\xbb\xbf[feed]\nsource = \"sample\"\n")
    config = load_config(cfg)
    assert config.feed.source == "sample"


def test_unknown_section_raises(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[riskk]\nmax_order_size_aud = 1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown config section"):
        load_config(cfg)


def test_unknown_key_raises(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[risk]\nmax_order_sze_aud = 1\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="unknown key"):
        load_config(cfg)


def test_bad_feed_source_raises(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[feed]\nsource = \"binance\"\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="source"):
        load_config(cfg)


def test_bad_strategy_type_raises(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[strategy]\ntype = \"moon\"\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="type"):
        load_config(cfg)


def test_negative_risk_limit_raises(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[risk]\nmax_order_size_aud = -5\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="positive"):
        load_config(cfg)


def test_fee_rate_range_enforced(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[paper]\nfee_rate = 0.5\n", encoding="utf-8")
    with pytest.raises(ConfigError, match="fee_rate"):
        load_config(cfg)


def test_paths_resolve_relative_to_config_dir(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        "[paper]\nstate_file = \"mystate.json\"\n[journal]\nfile = \"my.jsonl\"\n",
        encoding="utf-8",
    )
    config = load_config(cfg)
    assert config.state_file == (tmp_path / "mystate.json").resolve()
    assert config.journal_file == (tmp_path / "my.jsonl").resolve()


def test_empty_config_gets_defaults(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("", encoding="utf-8")
    config = load_config(cfg)
    assert config.feed.source == "auto"
    assert config.strategy.type == "donchian"
    assert config.paper.initial_cash_aud == 10_000.0


def test_empty_strategy_section_builds_donchian_default(tmp_path):
    # An empty [strategy] section must build the default: donchian 55/20/250.
    cfg = tmp_path / "cfg.toml"
    cfg.write_text("[strategy]\n", encoding="utf-8")
    config = load_config(cfg)
    assert config.strategy.type == "donchian"
    assert config.strategy.params == {}
    strategy = build_strategy(config.strategy)
    assert isinstance(strategy, DonchianChannelStrategy)
    assert strategy.entry_window == 55
    assert strategy.exit_window == 20
    assert strategy.order_size_aud == 250.0


# -- donchian strategy -------------------------------------------------------------


def test_donchian_strategy_config_accepted(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        "[strategy]\ntype = \"donchian\"\n"
        "[strategy.params]\n"
        "entry_window = 55\nexit_window = 20\norder_size_aud = 250.0\n",
        encoding="utf-8",
    )
    config = load_config(cfg)
    assert config.strategy.type == "donchian"
    assert config.strategy.params == {
        "entry_window": 55,
        "exit_window": 20,
        "order_size_aud": 250.0,
    }


def test_donchian_unknown_param_rejected(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        "[strategy]\ntype = \"donchian\"\n[strategy.params]\nlookback = 10\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="unknown params"):
        load_config(cfg)


def test_donchian_bad_params_rejected():
    # Window/size validation lives in the strategy constructor; the factory
    # must surface it (config parsing itself only checks param names).
    with pytest.raises(ValueError):
        build_strategy(StrategyConfig(type="donchian", params={"entry_window": 1}))
    with pytest.raises(ValueError):
        build_strategy(StrategyConfig(type="donchian", params={"exit_window": 0}))
    with pytest.raises(ValueError):
        build_strategy(StrategyConfig(type="donchian", params={"order_size_aud": -1}))


# -- dca allocation mode -------------------------------------------------------------


def test_dca_accepts_mode_param(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        "[strategy]\ntype = \"dca\"\n"
        "[strategy.params]\n"
        "amount_aud = 50.0\ninterval_seconds = 3600\nmode = \"value_avg\"\n",
        encoding="utf-8",
    )
    config = load_config(cfg)
    assert config.strategy.params == {
        "amount_aud": 50.0,
        "interval_seconds": 3600,
        "mode": "value_avg",
    }


def test_dca_unknown_param_rejected(tmp_path):
    cfg = tmp_path / "cfg.toml"
    cfg.write_text(
        "[strategy]\ntype = \"dca\"\n[strategy.params]\nweights = \"x\"\n",
        encoding="utf-8",
    )
    with pytest.raises(ConfigError, match="unknown params"):
        load_config(cfg)


def test_build_strategy_passes_dca_mode():
    # Default mode is fixed; an explicit mode passes through to the strategy.
    assert build_strategy(StrategyConfig(type="dca", params={})).mode == "fixed"
    strategy = build_strategy(StrategyConfig(type="dca", params={"mode": "value_avg"}))
    assert isinstance(strategy, DcaStrategy)
    assert strategy.mode == "value_avg"