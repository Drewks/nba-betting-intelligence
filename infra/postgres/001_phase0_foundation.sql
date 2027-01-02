-- ============================================================================
-- NBA Betting Intelligence — Phase 0 PostgreSQL 16 Canonical Schema
-- Target: Cloud SQL PostgreSQL 16 (us-central1, Private IP / Direct VPC Egress)
--
-- Design guarantees:
-- 1. 100% column & view parity with the SQLite audit database (25 core tables + 5 views).
-- 2. Strict financial precision: NUMERIC(14, 4) for PEN bankroll/profit columns.
-- 3. Dual immutability triggers:
--      - enforce_append_only() on all 16 append-only audit/forecast tables.
--      - enforce_*_settlement_only() using IS DISTINCT FROM (never <> / !=)
--        so NULL-able columns cannot silently bypass immutability checks.
-- 4. Temporal integrity triggers:
--      - enforce_started_game_temporal_freeze() (port of SQLite Migration 016).
--      - enforce_no_backdated_odds_capture() rejecting captured_at < fetched_at.
-- 5. Additive Phase 0/1 NBA foundations:
--      - settlement_rules (bookmaker x period OT/void catalog)
--      - fundamental_forecasts (Stage 1, 0% odds, append-only)
--      - qualitative_briefs (Vertex AI PIT Scout & Senior Tipster, append-only)
--      - clv_shock_events (immutable audit log of |clv_raw_pct| > 10% shocks)
-- ============================================================================
-- Note: Transaction boundaries are controlled by the caller (`psql -1 -f` or psycopg transaction).

-- ----------------------------------------------------------------------------
-- 1. Core Reference & Schedule Tables
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS teams (
    team_id TEXT PRIMARY KEY,
    full_name TEXT NOT NULL,
    conference TEXT NOT NULL,
    division TEXT NOT NULL,
    source_ids_json JSONB NOT NULL DEFAULT '{}'::jsonb,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS games (
    game_id TEXT PRIMARY KEY,
    season TEXT NOT NULL,
    matchday_date DATE NOT NULL,
    game_start_time TIMESTAMPTZ NOT NULL,
    home_team TEXT NOT NULL,
    away_team TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('SCHEDULED', 'FINAL', 'POSTPONED', 'CANCELLED')),
    home_score INTEGER,
    away_score INTEGER,
    home_off_rtg DOUBLE PRECISION,
    home_def_rtg DOUBLE PRECISION,
    home_pace DOUBLE PRECISION,
    away_off_rtg DOUBLE PRECISION,
    away_def_rtg DOUBLE PRECISION,
    away_pace DOUBLE PRECISION,
    home_rest_days INTEGER,
    away_rest_days INTEGER,
    features_available_at TIMESTAMPTZ NOT NULL,
    source_provider TEXT NOT NULL,
    ingested_at TIMESTAMPTZ NOT NULL,
    result_recorded_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_games_matchday_start ON games (matchday_date, game_start_time);
CREATE INDEX IF NOT EXISTS idx_games_season_status ON games (season, status);

CREATE TABLE IF NOT EXISTS model_versions (
    model_version_id TEXT PRIMARY KEY,
    model_family TEXT NOT NULL,
    market TEXT NOT NULL CHECK (market IN ('moneyline', 'total_points', 'spread', 'player_prop', 'period', 'joint_scenario')),
    train_start_date TEXT NOT NULL,
    train_end_date TEXT NOT NULL,
    trained_at TIMESTAMPTZ NOT NULL,
    hyperparameters_json JSONB NOT NULL,
    oos_brier_score DOUBLE PRECISION,
    oos_log_loss DOUBLE PRECISION,
    is_active INTEGER NOT NULL DEFAULT 0 CHECK (is_active IN (0, 1)),
    approved_by TEXT NOT NULL,
    parent_version_id TEXT
);

CREATE TABLE IF NOT EXISTS run_manifests (
    run_id TEXT PRIMARY KEY,
    commit_sha TEXT NOT NULL,
    model_version_id TEXT NOT NULL,
    ensemble_version TEXT NOT NULL,
    submodel_versions_json JSONB NOT NULL,
    config_hash TEXT NOT NULL,
    config_version TEXT NOT NULL,
    calibrator_metadata_json JSONB NOT NULL,
    seeds_json JSONB NOT NULL,
    data_cutoff_utc TIMESTAMPTZ NOT NULL,
    notes TEXT,
    created_at TIMESTAMPTZ NOT NULL
);

-- ----------------------------------------------------------------------------
-- 2. Market Odds & Quarantine (Append-Only)
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS odds_snapshots (
    odds_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    provider TEXT NOT NULL,
    market TEXT NOT NULL CHECK (market IN ('moneyline', 'total_points', 'spread', 'player_prop')),
    selection TEXT NOT NULL CHECK (selection IN ('HOME', 'AWAY', 'OVER', 'UNDER')),
    line_value DOUBLE PRECISION,
    decimal_odds DOUBLE PRECISION NOT NULL CHECK (decimal_odds > 1.0),
    counterpart_decimal_odds DOUBLE PRECISION CHECK (counterpart_decimal_odds IS NULL OR counterpart_decimal_odds > 1.0),
    captured_at TIMESTAMPTZ NOT NULL,
    is_closing_line INTEGER NOT NULL DEFAULT 0 CHECK (is_closing_line IN (0, 1)),
    source_type TEXT NOT NULL CHECK (source_type IN ('OBSERVED', 'DERIVED', 'SYNTHETIC')),
    fetched_at TIMESTAMPTZ
);

CREATE INDEX IF NOT EXISTS idx_odds_snapshots_game_close
    ON odds_snapshots (game_id, market, selection, is_closing_line, captured_at DESC);

CREATE TABLE IF NOT EXISTS quarantined_odds (
    odds_id TEXT PRIMARY KEY,
    reason TEXT NOT NULL,
    quarantined_at TIMESTAMPTZ NOT NULL
);

-- ----------------------------------------------------------------------------
-- 3. Settlement Rules Catalog (NBA Bookmaker x Period Rules)
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS settlement_rules (
    settlement_rule_id TEXT PRIMARY KEY,
    bookmaker TEXT NOT NULL,
    market_family TEXT NOT NULL CHECK (market_family IN ('mainline', 'period', 'player_prop', 'team_stat')),
    period TEXT NOT NULL CHECK (period IN ('FT', '1H', '2H', 'Q1', 'Q2', 'Q3', 'Q4')),
    includes_overtime BOOLEAN NOT NULL,
    push_behavior TEXT NOT NULL CHECK (push_behavior IN ('VOID_STAKE', 'LOSE_HALF', 'DEAD_HEAT')),
    player_dnp_void BOOLEAN NOT NULL DEFAULT TRUE,
    notes TEXT NOT NULL DEFAULT '',
    updated_at TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE INDEX IF NOT EXISTS idx_settlement_rules_lookup
    ON settlement_rules (bookmaker, market_family, period);

-- ----------------------------------------------------------------------------
-- 4. Stage 1 Fundamental Forecasts & Qualitative Briefs (0% Odds, Append-Only)
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS fundamental_forecasts (
    forecast_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    matchday_date DATE NOT NULL,
    model_version_id TEXT NOT NULL REFERENCES model_versions(model_version_id),
    run_manifest_id TEXT REFERENCES run_manifests(run_id),
    market_family TEXT NOT NULL CHECK (market_family IN ('mainline', 'period', 'player_prop', 'discipline', 'team_stat')),
    period TEXT NOT NULL CHECK (period IN ('FT', '1H', '2H', 'Q1', 'Q2', 'Q3', 'Q4')),
    entity_type TEXT NOT NULL CHECK (entity_type IN ('GAME', 'TEAM', 'PLAYER', 'REFEREE_CREW')),
    entity_id TEXT NOT NULL,
    stat_category TEXT NOT NULL,
    fair_line DOUBLE PRECISION NOT NULL,
    fair_mean DOUBLE PRECISION NOT NULL,
    fair_std DOUBLE PRECISION NOT NULL CHECK (fair_std >= 0.0),
    quantiles_json JSONB NOT NULL,
    cqr_low DOUBLE PRECISION,
    cqr_high DOUBLE PRECISION,
    scenario_count INTEGER NOT NULL CHECK (scenario_count >= 1000),
    asof_cutoff_utc TIMESTAMPTZ NOT NULL,
    emitted_at TIMESTAMPTZ NOT NULL,
    shap_drivers_json JSONB NOT NULL DEFAULT '[]'::jsonb
);

CREATE INDEX IF NOT EXISTS idx_fundamental_forecasts_game_entity
    ON fundamental_forecasts (game_id, market_family, period, entity_id, emitted_at DESC);

CREATE TABLE IF NOT EXISTS qualitative_briefs (
    brief_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    forecast_id TEXT REFERENCES fundamental_forecasts(forecast_id),
    agent_role TEXT NOT NULL CHECK (agent_role IN ('SCOUT_PIT', 'SENIOR_TIPSTER', 'MULTIMODAL_COPILOT')),
    model_name TEXT NOT NULL,
    asof_cutoff_utc TIMESTAMPTZ NOT NULL,
    signals_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    citations_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    invalidation_predicates_json JSONB NOT NULL DEFAULT '[]'::jsonb,
    narrative_markdown TEXT NOT NULL,
    verifier_passed BOOLEAN NOT NULL,
    emitted_at TIMESTAMPTZ NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_qualitative_briefs_game_role
    ON qualitative_briefs (game_id, agent_role, emitted_at DESC);

-- ----------------------------------------------------------------------------
-- 5. Predictions, Bets, Shadow Ledger & Bankroll Ledger
-- ----------------------------------------------------------------------------

CREATE TABLE IF NOT EXISTS predictions (
    prediction_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    market TEXT NOT NULL CHECK (market IN ('moneyline', 'total_points', 'spread', 'player_prop')),
    selection TEXT NOT NULL CHECK (selection IN ('HOME', 'AWAY', 'OVER', 'UNDER')),
    line_value DOUBLE PRECISION,
    model_version_id TEXT NOT NULL REFERENCES model_versions(model_version_id),
    raw_probability DOUBLE PRECISION NOT NULL CHECK (raw_probability >= 0.0 AND raw_probability <= 1.0),
    calibrated_probability DOUBLE PRECISION NOT NULL CHECK (calibrated_probability >= 0.0 AND calibrated_probability <= 1.0),
    raw_model_probability DOUBLE PRECISION CHECK (raw_model_probability IS NULL OR (raw_model_probability >= 0.0 AND raw_model_probability <= 1.0)),
    calibrated_model_probability DOUBLE PRECISION CHECK (calibrated_model_probability IS NULL OR (calibrated_model_probability >= 0.0 AND calibrated_model_probability <= 1.0)),
    market_fair_probability DOUBLE PRECISION CHECK (market_fair_probability IS NULL OR (market_fair_probability >= 0.0 AND market_fair_probability <= 1.0)),
    market_anchored_probability DOUBLE PRECISION CHECK (market_anchored_probability IS NULL OR (market_anchored_probability >= 0.0 AND market_anchored_probability <= 1.0)),
    run_manifest_id TEXT,
    uncertainty_std DOUBLE PRECISION NOT NULL CHECK (uncertainty_std >= 0.0),
    implied_prob_gross DOUBLE PRECISION NOT NULL,
    implied_prob_fair DOUBLE PRECISION,
    bookmaker_overround DOUBLE PRECISION,
    decimal_odds_used DOUBLE PRECISION NOT NULL CHECK (decimal_odds_used > 1.0),
    odds_provider TEXT NOT NULL,
    odds_captured_at TIMESTAMPTZ NOT NULL,
    ev_unit DOUBLE PRECISION NOT NULL,
    ev_pct DOUBLE PRECISION NOT NULL,
    emitted_at TIMESTAMPTZ NOT NULL,
    features_snapshot_json JSONB NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_predictions_lookup
    ON predictions (game_id, market, selection, model_version_id, emitted_at);
CREATE INDEX IF NOT EXISTS idx_predictions_version_market
    ON predictions (model_version_id, market, game_id);

CREATE TABLE IF NOT EXISTS simulated_bets (
    bet_id TEXT PRIMARY KEY,
    prediction_id TEXT NOT NULL UNIQUE REFERENCES predictions(prediction_id),
    game_id TEXT NOT NULL REFERENCES games(game_id),
    matchday_date DATE NOT NULL,
    market TEXT NOT NULL CHECK (market IN ('moneyline', 'total_points', 'spread', 'player_prop')),
    selection TEXT NOT NULL CHECK (selection IN ('HOME', 'AWAY', 'OVER', 'UNDER')),
    line_value DOUBLE PRECISION,
    decimal_odds DOUBLE PRECISION NOT NULL CHECK (decimal_odds > 1.0),
    estimated_prob DOUBLE PRECISION NOT NULL,
    estimated_ev DOUBLE PRECISION NOT NULL,
    stake_pen NUMERIC(14, 4) NOT NULL CHECK (stake_pen > 0.0 AND stake_pen <= 25.0),
    emitted_at TIMESTAMPTZ NOT NULL,
    model_version_id TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('PENDING', 'WON', 'LOST', 'PUSH', 'VOID')),
    net_profit_pen NUMERIC(14, 4),
    bankroll_after_pen NUMERIC(14, 4),
    actual_result_summary TEXT,
    settled_at TIMESTAMPTZ,
    clv_raw_pct DOUBLE PRECISION,
    clv_winsorized_pct DOUBLE PRECISION,
    clv_shock_alert BOOLEAN,
    settlement_rule_id TEXT REFERENCES settlement_rules(settlement_rule_id),
    UNIQUE (game_id, market, selection, line_value)
);

CREATE INDEX IF NOT EXISTS idx_simulated_bets_status_settled
    ON simulated_bets (status, settled_at DESC, emitted_at DESC);

CREATE TABLE IF NOT EXISTS decision_log (
    decision_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL,
    matchday_date DATE NOT NULL,
    market TEXT NOT NULL,
    selection TEXT NOT NULL,
    decision_type TEXT NOT NULL CHECK (decision_type IN ('BET_PLACED', 'NO_BET')),
    reason_code TEXT NOT NULL,
    reason_detail TEXT NOT NULL,
    ev_pct DOUBLE PRECISION,
    emitted_at TIMESTAMPTZ NOT NULL,
    model_version_id TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS bankroll_ledger (
    entry_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('INITIAL_VIRTUAL_BANKROLL', 'BET_RESERVED', 'BET_SETTLED')),
    reference_bet_id TEXT,
    amount_delta_pen NUMERIC(14, 4) NOT NULL,
    settled_bankroll_pen NUMERIC(14, 4) NOT NULL CHECK (settled_bankroll_pen >= 0.0),
    pending_exposure_pen NUMERIC(14, 4) NOT NULL CHECK (pending_exposure_pen >= 0.0),
    available_balance_pen NUMERIC(14, 4) NOT NULL CHECK (available_balance_pen >= 0.0)
);

CREATE TABLE IF NOT EXISTS calibration_logs (
    eval_id TEXT PRIMARY KEY,
    evaluated_at TIMESTAMPTZ NOT NULL,
    model_version_id TEXT NOT NULL,
    market TEXT NOT NULL,
    sample_size INTEGER NOT NULL,
    brier_score DOUBLE PRECISION NOT NULL,
    log_loss DOUBLE PRECISION NOT NULL,
    ece DOUBLE PRECISION NOT NULL,
    calibration_method TEXT NOT NULL,
    bins_json JSONB NOT NULL,
    promoted INTEGER NOT NULL DEFAULT 0 CHECK (promoted IN (0, 1))
);

CREATE TABLE IF NOT EXISTS agent_execution_log (
    exec_id TEXT PRIMARY KEY,
    run_id TEXT NOT NULL,
    phase_number INTEGER NOT NULL,
    agent_name TEXT NOT NULL,
    status TEXT NOT NULL CHECK (status IN ('STARTED', 'COMPLETED', 'FAILED', 'RETRYING')),
    retry_count INTEGER NOT NULL DEFAULT 0,
    started_at TIMESTAMPTZ NOT NULL,
    completed_at TIMESTAMPTZ,
    details_json JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS sniper_alerts (
    alert_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    matchday_date DATE NOT NULL,
    window_type TEXT NOT NULL CHECK (window_type IN ('WINDOW_2H', 'WINDOW_30M', 'FORCE', 'TEST')),
    minutes_to_tipoff DOUBLE PRECISION NOT NULL,
    selection TEXT NOT NULL CHECK (selection IN ('HOME', 'AWAY', 'OVER', 'UNDER')),
    decimal_odds DOUBLE PRECISION NOT NULL,
    point_prob DOUBLE PRECISION NOT NULL,
    conformal_p_low DOUBLE PRECISION NOT NULL,
    conformal_p_high DOUBLE PRECISION NOT NULL,
    ev_pct DOUBLE PRECISION NOT NULL,
    ev_lower_bound_pct DOUBLE PRECISION NOT NULL,
    kelly_stake_pen NUMERIC(14, 4) NOT NULL,
    transitions_json JSONB NOT NULL,
    synergy_shift DOUBLE PRECISION NOT NULL,
    rational TEXT NOT NULL,
    emitted_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS player_prop_picks (
    prop_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    matchday_date DATE NOT NULL,
    player_name TEXT NOT NULL,
    team TEXT NOT NULL,
    prop_category TEXT NOT NULL CHECK (prop_category IN ('PTS', 'REB', 'AST', 'PRA', '3PM', 'PR', 'PA', 'RA', 'STL', 'BLK', 'TOV', 'DD', 'TD', 'Q1_PTS', 'SGP')),
    line_value DOUBLE PRECISION NOT NULL,
    selection TEXT NOT NULL CHECK (selection IN ('OVER', 'UNDER', 'SGP', 'HOME', 'AWAY')),
    decimal_odds DOUBLE PRECISION NOT NULL CHECK (decimal_odds > 1.0),
    projected_mean DOUBLE PRECISION NOT NULL,
    projected_std DOUBLE PRECISION NOT NULL,
    model_prob DOUBLE PRECISION NOT NULL,
    conformal_p_low DOUBLE PRECISION NOT NULL,
    conformal_p_high DOUBLE PRECISION NOT NULL,
    ev_pct DOUBLE PRECISION NOT NULL,
    ev_lower_bound_pct DOUBLE PRECISION NOT NULL,
    stake_pen NUMERIC(14, 4) NOT NULL DEFAULT 1.00 CHECK (stake_pen > 0.0),
    kelly_stake_pen NUMERIC(14, 4) NOT NULL,
    usage_bump_pct DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    rationale TEXT NOT NULL,
    emitted_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'WON', 'LOST', 'PUSH', 'VOID')),
    actual_stat DOUBLE PRECISION,
    net_profit_pen NUMERIC(14, 4),
    bankroll_after_pen NUMERIC(14, 4),
    actual_result_summary TEXT,
    settled_at TIMESTAMPTZ,
    settlement_rule_id TEXT REFERENCES settlement_rules(settlement_rule_id)
);

CREATE TABLE IF NOT EXISTS team_rosters (
    team_id TEXT NOT NULL,
    player_name TEXT NOT NULL,
    position TEXT,
    jersey TEXT,
    is_active INTEGER NOT NULL DEFAULT 1 CHECK (is_active IN (0, 1)),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (team_id, player_name)
);

CREATE TABLE IF NOT EXISTS injury_status_snapshots (
    snapshot_id TEXT PRIMARY KEY,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    captured_at TIMESTAMPTZ NOT NULL,
    team TEXT NOT NULL,
    player_name TEXT NOT NULL,
    status TEXT NOT NULL,
    source TEXT NOT NULL
);

CREATE INDEX IF NOT EXISTS idx_injury_snapshots_game
    ON injury_status_snapshots (game_id, captured_at);

CREATE TABLE IF NOT EXISTS game_boxscores (
    game_id TEXT PRIMARY KEY REFERENCES games(game_id),
    team_stats_json JSONB NOT NULL,
    players_json JSONB NOT NULL,
    source TEXT NOT NULL,
    fetched_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE IF NOT EXISTS boxscore_fetch_failures (
    game_id TEXT PRIMARY KEY REFERENCES games(game_id),
    http_status INTEGER,
    error_message TEXT,
    attempts INTEGER NOT NULL DEFAULT 1,
    first_failed_at TIMESTAMPTZ NOT NULL,
    last_failed_at TIMESTAMPTZ NOT NULL,
    permanently_unavailable INTEGER NOT NULL DEFAULT 0 CHECK (permanently_unavailable IN (0, 1))
);

CREATE TABLE IF NOT EXISTS player_boxscores (
    game_id TEXT NOT NULL REFERENCES games(game_id),
    player_name TEXT NOT NULL,
    player_key TEXT NOT NULL,
    team TEXT NOT NULL,
    game_start_time TIMESTAMPTZ NOT NULL,
    minutes DOUBLE PRECISION NOT NULL,
    pts DOUBLE PRECISION NOT NULL,
    reb DOUBLE PRECISION NOT NULL,
    ast DOUBLE PRECISION NOT NULL,
    threed DOUBLE PRECISION NOT NULL,
    starter INTEGER NOT NULL DEFAULT 0 CHECK (starter IN (0, 1)),
    PRIMARY KEY (game_id, team, player_key)
);

CREATE INDEX IF NOT EXISTS idx_player_boxscores_lookup
    ON player_boxscores (player_key, game_start_time DESC);
CREATE INDEX IF NOT EXISTS idx_player_boxscores_team
    ON player_boxscores (team, game_start_time DESC);

CREATE TABLE IF NOT EXISTS schema_migrations (
    migration_id TEXT PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL,
    details_json JSONB NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_repairs (
    repair_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    applied_at TIMESTAMPTZ NOT NULL,
    migration_id TEXT NOT NULL,
    table_name TEXT NOT NULL,
    row_pk TEXT NOT NULL,
    action TEXT NOT NULL,
    details TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS audit_row_registry (
    table_name TEXT NOT NULL,
    row_pk TEXT NOT NULL,
    registered_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (table_name, row_pk)
);

CREATE TABLE IF NOT EXISTS parlay_bets (
    parlay_id TEXT PRIMARY KEY,
    matchday_date DATE NOT NULL,
    strategy_type TEXT NOT NULL CHECK (strategy_type IN ('SGP_COPULA', 'HIGH_PROB_PARLAY', 'CROSS_GAME_PARLAY')),
    legs_json JSONB NOT NULL,
    num_legs INTEGER NOT NULL CHECK (num_legs >= 2),
    compound_odds DOUBLE PRECISION NOT NULL CHECK (compound_odds > 1.0),
    joint_prob DOUBLE PRECISION NOT NULL CHECK (joint_prob > 0.0 AND joint_prob <= 1.0),
    compound_ev_pct DOUBLE PRECISION NOT NULL,
    stake_pen NUMERIC(14, 4) NOT NULL CHECK (stake_pen > 0.0 AND stake_pen <= 25.0),
    emitted_at TIMESTAMPTZ NOT NULL,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'WON', 'LOST', 'PUSH', 'VOID')),
    net_profit_pen NUMERIC(14, 4),
    bankroll_after_pen NUMERIC(14, 4),
    actual_result_summary TEXT,
    settled_at TIMESTAMPTZ
);

CREATE TABLE IF NOT EXISTS parlay_bankroll_ledger (
    entry_id BIGINT GENERATED BY DEFAULT AS IDENTITY PRIMARY KEY,
    timestamp TIMESTAMPTZ NOT NULL,
    event_type TEXT NOT NULL CHECK (event_type IN ('INITIAL_VIRTUAL_BANKROLL', 'BET_RESERVED', 'BET_SETTLED')),
    reference_parlay_id TEXT,
    amount_delta_pen NUMERIC(14, 4) NOT NULL,
    settled_bankroll_pen NUMERIC(14, 4) NOT NULL CHECK (settled_bankroll_pen >= 0.0),
    pending_exposure_pen NUMERIC(14, 4) NOT NULL CHECK (pending_exposure_pen >= 0.0),
    available_balance_pen NUMERIC(14, 4) NOT NULL CHECK (available_balance_pen >= 0.0)
);

CREATE TABLE IF NOT EXISTS shadow_candidates (
    shadow_id TEXT PRIMARY KEY,
    prediction_id TEXT,
    game_id TEXT NOT NULL REFERENCES games(game_id),
    matchday_date DATE NOT NULL,
    market TEXT NOT NULL CHECK (market IN ('moneyline', 'total_points', 'spread')),
    selection TEXT NOT NULL,
    line_value DOUBLE PRECISION,
    model_version_id TEXT NOT NULL,
    odds_provider TEXT NOT NULL,
    decimal_odds DOUBLE PRECISION NOT NULL CHECK (decimal_odds > 1.0),
    raw_probability DOUBLE PRECISION NOT NULL,
    calibrated_probability DOUBLE PRECISION NOT NULL,
    ev_unit DOUBLE PRECISION NOT NULL,
    ev_pct DOUBLE PRECISION NOT NULL,
    hypothetical_kelly_stake_pen NUMERIC(14, 4) NOT NULL CHECK (hypothetical_kelly_stake_pen >= 0.0),
    decision_status TEXT NOT NULL,
    rejection_reason TEXT NOT NULL,
    closing_decimal_odds DOUBLE PRECISION,
    closing_fair_prob DOUBLE PRECISION,
    clv_pct DOUBLE PRECISION,
    status TEXT NOT NULL DEFAULT 'PENDING' CHECK (status IN ('PENDING', 'WON', 'LOST', 'PUSH', 'VOID')),
    hypothetical_unit_profit NUMERIC(14, 4),
    emitted_at TIMESTAMPTZ NOT NULL,
    settled_at TIMESTAMPTZ,
    source_type TEXT NOT NULL DEFAULT 'OBSERVED' CHECK (source_type = 'OBSERVED'),
    clv_raw_pct DOUBLE PRECISION,
    clv_winsorized_pct DOUBLE PRECISION,
    clv_shock_alert BOOLEAN
);

CREATE INDEX IF NOT EXISTS idx_shadow_candidates_game_status
    ON shadow_candidates (game_id, status);
CREATE INDEX IF NOT EXISTS idx_shadow_candidates_matchday
    ON shadow_candidates (matchday_date, model_version_id);

CREATE TABLE IF NOT EXISTS clv_shock_events (
    shock_id TEXT PRIMARY KEY,
    bet_id TEXT REFERENCES simulated_bets(bet_id),
    shadow_id TEXT REFERENCES shadow_candidates(shadow_id),
    game_id TEXT NOT NULL REFERENCES games(game_id),
    market TEXT NOT NULL,
    selection TEXT NOT NULL,
    clv_raw_pct DOUBLE PRECISION NOT NULL,
    clv_winsorized_pct DOUBLE PRECISION NOT NULL,
    shock_direction TEXT NOT NULL CHECK (shock_direction IN ('ADVERSE', 'FAVORABLE')),
    closing_provider TEXT NOT NULL,
    line_delta_pts DOUBLE PRECISION NOT NULL DEFAULT 0.0,
    detected_at TIMESTAMPTZ NOT NULL DEFAULT NOW(),
    CHECK (bet_id IS NOT NULL OR shadow_id IS NOT NULL)
);

-- ----------------------------------------------------------------------------
-- 6. Dual Immutability & Temporal Integrity Trigger Functions
--    (Strictly uses IS DISTINCT FROM to prevent NULL-comparison bypasses)
-- ----------------------------------------------------------------------------

CREATE OR REPLACE FUNCTION enforce_append_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    RAISE EXCEPTION 'IMMUTABLE_VIOLATION: table % is append-only (% forbidden).', TG_TABLE_NAME, TG_OP;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_bet_settlement_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: simulated_bets rows cannot be deleted.';
    END IF;

    IF OLD.status IS DISTINCT FROM 'PENDING' THEN
        RAISE EXCEPTION 'DOUBLE_SETTLEMENT_OR_TAMPERING: simulated_bets row % is already settled (%).', OLD.bet_id, OLD.status;
    END IF;

    IF NEW.bet_id IS DISTINCT FROM OLD.bet_id
       OR NEW.prediction_id IS DISTINCT FROM OLD.prediction_id
       OR NEW.game_id IS DISTINCT FROM OLD.game_id
       OR NEW.matchday_date IS DISTINCT FROM OLD.matchday_date
       OR NEW.market IS DISTINCT FROM OLD.market
       OR NEW.selection IS DISTINCT FROM OLD.selection
       OR NEW.line_value IS DISTINCT FROM OLD.line_value
       OR NEW.decimal_odds IS DISTINCT FROM OLD.decimal_odds
       OR NEW.estimated_prob IS DISTINCT FROM OLD.estimated_prob
       OR NEW.estimated_ev IS DISTINCT FROM OLD.estimated_ev
       OR NEW.stake_pen IS DISTINCT FROM OLD.stake_pen
       OR NEW.emitted_at IS DISTINCT FROM OLD.emitted_at
       OR NEW.model_version_id IS DISTINCT FROM OLD.model_version_id
       OR NEW.settlement_rule_id IS DISTINCT FROM OLD.settlement_rule_id THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: original simulated_bets parameters cannot be modified.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_parlay_settlement_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: parlay_bets rows cannot be deleted.';
    END IF;

    IF OLD.status IS DISTINCT FROM 'PENDING' THEN
        RAISE EXCEPTION 'DOUBLE_SETTLEMENT_OR_TAMPERING: parlay_bets row % is already settled (%).', OLD.parlay_id, OLD.status;
    END IF;

    IF NEW.parlay_id IS DISTINCT FROM OLD.parlay_id
       OR NEW.matchday_date IS DISTINCT FROM OLD.matchday_date
       OR NEW.strategy_type IS DISTINCT FROM OLD.strategy_type
       OR NEW.legs_json IS DISTINCT FROM OLD.legs_json
       OR NEW.num_legs IS DISTINCT FROM OLD.num_legs
       OR NEW.compound_odds IS DISTINCT FROM OLD.compound_odds
       OR NEW.joint_prob IS DISTINCT FROM OLD.joint_prob
       OR NEW.compound_ev_pct IS DISTINCT FROM OLD.compound_ev_pct
       OR NEW.stake_pen IS DISTINCT FROM OLD.stake_pen
       OR NEW.emitted_at IS DISTINCT FROM OLD.emitted_at THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: original parlay_bets parameters cannot be modified.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_prop_settlement_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: player_prop_picks rows cannot be deleted.';
    END IF;

    IF OLD.status IS DISTINCT FROM 'PENDING' THEN
        RAISE EXCEPTION 'DOUBLE_SETTLEMENT_OR_TAMPERING: player_prop_picks row % is already settled (%).', OLD.prop_id, OLD.status;
    END IF;

    IF NEW.prop_id IS DISTINCT FROM OLD.prop_id
       OR NEW.game_id IS DISTINCT FROM OLD.game_id
       OR NEW.matchday_date IS DISTINCT FROM OLD.matchday_date
       OR NEW.player_name IS DISTINCT FROM OLD.player_name
       OR NEW.team IS DISTINCT FROM OLD.team
       OR NEW.prop_category IS DISTINCT FROM OLD.prop_category
       OR NEW.line_value IS DISTINCT FROM OLD.line_value
       OR NEW.selection IS DISTINCT FROM OLD.selection
       OR NEW.decimal_odds IS DISTINCT FROM OLD.decimal_odds
       OR NEW.projected_mean IS DISTINCT FROM OLD.projected_mean
       OR NEW.projected_std IS DISTINCT FROM OLD.projected_std
       OR NEW.model_prob IS DISTINCT FROM OLD.model_prob
       OR NEW.conformal_p_low IS DISTINCT FROM OLD.conformal_p_low
       OR NEW.conformal_p_high IS DISTINCT FROM OLD.conformal_p_high
       OR NEW.ev_pct IS DISTINCT FROM OLD.ev_pct
       OR NEW.ev_lower_bound_pct IS DISTINCT FROM OLD.ev_lower_bound_pct
       OR NEW.stake_pen IS DISTINCT FROM OLD.stake_pen
       OR NEW.kelly_stake_pen IS DISTINCT FROM OLD.kelly_stake_pen
       OR NEW.usage_bump_pct IS DISTINCT FROM OLD.usage_bump_pct
       OR NEW.rationale IS DISTINCT FROM OLD.rationale
       OR NEW.emitted_at IS DISTINCT FROM OLD.emitted_at
       OR NEW.settlement_rule_id IS DISTINCT FROM OLD.settlement_rule_id THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: original player_prop_picks parameters cannot be modified.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_shadow_settlement_only()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF TG_OP = 'DELETE' THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: shadow_candidates rows cannot be deleted.';
    END IF;

    IF OLD.status IS DISTINCT FROM 'PENDING' THEN
        RAISE EXCEPTION 'DOUBLE_SETTLEMENT_OR_TAMPERING: shadow_candidates row % is already settled (%).', OLD.shadow_id, OLD.status;
    END IF;

    IF NEW.shadow_id IS DISTINCT FROM OLD.shadow_id
       OR NEW.prediction_id IS DISTINCT FROM OLD.prediction_id
       OR NEW.game_id IS DISTINCT FROM OLD.game_id
       OR NEW.matchday_date IS DISTINCT FROM OLD.matchday_date
       OR NEW.market IS DISTINCT FROM OLD.market
       OR NEW.selection IS DISTINCT FROM OLD.selection
       OR NEW.line_value IS DISTINCT FROM OLD.line_value
       OR NEW.model_version_id IS DISTINCT FROM OLD.model_version_id
       OR NEW.odds_provider IS DISTINCT FROM OLD.odds_provider
       OR NEW.decimal_odds IS DISTINCT FROM OLD.decimal_odds
       OR NEW.raw_probability IS DISTINCT FROM OLD.raw_probability
       OR NEW.calibrated_probability IS DISTINCT FROM OLD.calibrated_probability
       OR NEW.ev_unit IS DISTINCT FROM OLD.ev_unit
       OR NEW.ev_pct IS DISTINCT FROM OLD.ev_pct
       OR NEW.hypothetical_kelly_stake_pen IS DISTINCT FROM OLD.hypothetical_kelly_stake_pen
       OR NEW.decision_status IS DISTINCT FROM OLD.decision_status
       OR NEW.rejection_reason IS DISTINCT FROM OLD.rejection_reason
       OR NEW.emitted_at IS DISTINCT FROM OLD.emitted_at
       OR NEW.source_type IS DISTINCT FROM OLD.source_type THEN
        RAISE EXCEPTION 'IMMUTABLE_VIOLATION: original shadow_candidates parameters cannot be modified.';
    END IF;

    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_started_game_temporal_freeze()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF OLD.game_start_time <= NOW()
       AND (NEW.game_start_time IS DISTINCT FROM OLD.game_start_time
            OR NEW.features_available_at IS DISTINCT FROM OLD.features_available_at
            OR NEW.ingested_at IS DISTINCT FROM OLD.ingested_at) THEN
        RAISE EXCEPTION 'TEMPORAL_INTEGRITY_VIOLATION: game_start_time, features_available_at, and ingested_at of started game % cannot be changed.', OLD.game_id;
    END IF;
    RETURN NEW;
END;
$$;

CREATE OR REPLACE FUNCTION enforce_no_backdated_odds_capture()
RETURNS TRIGGER
LANGUAGE plpgsql
AS $$
BEGIN
    IF NEW.fetched_at IS NOT NULL AND NEW.captured_at < NEW.fetched_at THEN
        RAISE EXCEPTION 'TEMPORAL_INTEGRITY_VIOLATION: captured_at (%) cannot precede fetched_at (%) for odds %.', NEW.captured_at, NEW.fetched_at, NEW.odds_id;
    END IF;
    RETURN NEW;
END;
$$;

-- Bind append-only triggers across all 16 append-only tables
DO $$
DECLARE
    tbl TEXT;
    append_only_tables TEXT[] := ARRAY[
        'odds_snapshots',
        'quarantined_odds',
        'injury_status_snapshots',
        'game_boxscores',
        'calibration_logs',
        'predictions',
        'decision_log',
        'bankroll_ledger',
        'run_manifests',
        'schema_migrations',
        'audit_repairs',
        'audit_row_registry',
        'parlay_bankroll_ledger',
        'fundamental_forecasts',
        'qualitative_briefs',
        'clv_shock_events'
    ];
BEGIN
    FOREACH tbl IN ARRAY append_only_tables LOOP
        EXECUTE format('DROP TRIGGER IF EXISTS trg_%I_append_only ON %I;', tbl, tbl);
        EXECUTE format(
            'CREATE TRIGGER trg_%I_append_only BEFORE UPDATE OR DELETE ON %I FOR EACH ROW EXECUTE FUNCTION enforce_append_only();',
            tbl,
            tbl
        );
    END LOOP;
END;
$$;

-- Bind settle-once triggers
DROP TRIGGER IF EXISTS trg_simulated_bets_settlement_only ON simulated_bets;
CREATE TRIGGER trg_simulated_bets_settlement_only
    BEFORE UPDATE OR DELETE ON simulated_bets
    FOR EACH ROW EXECUTE FUNCTION enforce_bet_settlement_only();

DROP TRIGGER IF EXISTS trg_parlay_bets_settlement_only ON parlay_bets;
CREATE TRIGGER trg_parlay_bets_settlement_only
    BEFORE UPDATE OR DELETE ON parlay_bets
    FOR EACH ROW EXECUTE FUNCTION enforce_parlay_settlement_only();

DROP TRIGGER IF EXISTS trg_player_prop_picks_settlement_only ON player_prop_picks;
CREATE TRIGGER trg_player_prop_picks_settlement_only
    BEFORE UPDATE OR DELETE ON player_prop_picks
    FOR EACH ROW EXECUTE FUNCTION enforce_prop_settlement_only();

DROP TRIGGER IF EXISTS trg_shadow_candidates_settlement_only ON shadow_candidates;
CREATE TRIGGER trg_shadow_candidates_settlement_only
    BEFORE UPDATE OR DELETE ON shadow_candidates
    FOR EACH ROW EXECUTE FUNCTION enforce_shadow_settlement_only();

-- Bind temporal integrity triggers
DROP TRIGGER IF EXISTS trg_games_temporal_freeze ON games;
CREATE TRIGGER trg_games_temporal_freeze
    BEFORE UPDATE ON games
    FOR EACH ROW EXECUTE FUNCTION enforce_started_game_temporal_freeze();

DROP TRIGGER IF EXISTS trg_odds_no_backdated_capture ON odds_snapshots;
CREATE TRIGGER trg_odds_no_backdated_capture
    BEFORE INSERT ON odds_snapshots
    FOR EACH ROW EXECUTE FUNCTION enforce_no_backdated_odds_capture();

-- ----------------------------------------------------------------------------
-- 7. Canonical Observed Views (100% Parity with SQLite VIEW_DDL)
-- ----------------------------------------------------------------------------

CREATE OR REPLACE VIEW v_observed_odds_snapshots AS
SELECT o.*
FROM odds_snapshots o
WHERE o.source_type = 'OBSERVED'
  AND o.odds_id NOT IN (SELECT q.odds_id FROM quarantined_odds q)
  AND NOT (
      o.provider LIKE '%[T-6H Peru]%'
      OR o.provider LIKE '%[LIVE_SCRAPER]%'
      OR o.provider LIKE '%Synthetic%'
      OR o.provider LIKE '%Calibrated Feed%'
  )
  AND NOT (o.provider = 'draftkings' AND o.decimal_odds = 1.90 AND o.counterpart_decimal_odds = 1.90);

CREATE OR REPLACE VIEW v_observed_predictions AS
SELECT p.*
FROM predictions p
WHERE NOT (
    p.odds_provider LIKE '%[T-6H Peru]%'
    OR p.odds_provider LIKE '%[LIVE_SCRAPER]%'
    OR p.odds_provider LIKE '%Synthetic%'
    OR p.odds_provider LIKE '%Calibrated Feed%'
)
  AND NOT (p.odds_provider = 'draftkings' AND p.decimal_odds_used = 1.90);

CREATE OR REPLACE VIEW v_observed_simulated_bets AS
SELECT b.*
FROM simulated_bets b
JOIN v_observed_predictions p ON b.prediction_id = p.prediction_id
WHERE b.game_id NOT LIKE 'SYN%';

CREATE OR REPLACE VIEW v_observed_bankroll_ledger AS
SELECT
    l.entry_id,
    l.timestamp,
    l.event_type,
    l.reference_bet_id,
    l.amount_delta_pen,
    ROUND(
        SUM(l.amount_delta_pen) OVER (
            ORDER BY l.entry_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ),
        4
    ) AS settled_bankroll_pen,
    l.pending_exposure_pen,
    ROUND(
        SUM(l.amount_delta_pen) OVER (
            ORDER BY l.entry_id ASC
            ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
        ) - l.pending_exposure_pen,
        4
    ) AS available_balance_pen,
    l.settled_bankroll_pen AS raw_settled_bankroll_pen
FROM bankroll_ledger l
WHERE l.reference_bet_id IS NULL
   OR l.reference_bet_id IN (SELECT bet_id FROM v_observed_simulated_bets);

CREATE OR REPLACE VIEW v_observed_games AS
SELECT g.*
FROM games g
WHERE g.game_id NOT LIKE 'SYN%'
  AND g.source_provider <> 'synthetic_fixture';

-- ----------------------------------------------------------------------------
-- 8. Default NBA Settlement Rules Seed (Explicit OT & DNP Handling)
-- ----------------------------------------------------------------------------

INSERT INTO settlement_rules (
    settlement_rule_id, bookmaker, market_family, period, includes_overtime, push_behavior, player_dnp_void, notes
) VALUES
    ('NBA_FT_INC_OT', 'default', 'mainline', 'FT', TRUE, 'VOID_STAKE', TRUE, 'Full-game NBA ML/Spread/Totals include overtime by default.'),
    ('NBA_1H_REG_ONLY', 'default', 'period', '1H', FALSE, 'VOID_STAKE', TRUE, 'First half (Q1+Q2) has no overtime.'),
    ('NBA_2H_INC_OT', 'pinnacle', 'period', '2H', TRUE, 'VOID_STAKE', TRUE, 'Pinnacle NBA 2nd Half includes overtime.'),
    ('NBA_2H_INC_OT_BET365', 'bet365', 'period', '2H', TRUE, 'VOID_STAKE', TRUE, 'Bet365 NBA 2nd Half includes overtime.'),
    ('NBA_2H_INC_OT_DK', 'draftkings', 'period', '2H', TRUE, 'VOID_STAKE', TRUE, 'DraftKings NBA 2nd Half includes overtime.'),
    ('NBA_2H_INC_OT_BETANO', 'betano', 'period', '2H', TRUE, 'VOID_STAKE', TRUE, 'Betano NBA 2nd Half includes overtime (verify coupon rule).'),
    ('NBA_2H_REG_ONLY_TEAPUESTO', 'te_apuesto', 'period', '2H', FALSE, 'VOID_STAKE', TRUE, 'Regulation-only 2H rule variant (confirm bookmaker market label).'),
    ('NBA_Q1_REG_ONLY', 'default', 'period', 'Q1', FALSE, 'VOID_STAKE', TRUE, 'Quarter 1 regulation only.'),
    ('NBA_Q2_REG_ONLY', 'default', 'period', 'Q2', FALSE, 'VOID_STAKE', TRUE, 'Quarter 2 regulation only.'),
    ('NBA_Q3_REG_ONLY', 'default', 'period', 'Q3', FALSE, 'VOID_STAKE', TRUE, 'Quarter 3 regulation only.'),
    ('NBA_Q4_REG_ONLY', 'default', 'period', 'Q4', FALSE, 'VOID_STAKE', TRUE, 'Quarter 4 NEVER includes overtime across standard NBA books.'),
    ('NBA_PROP_INC_OT_DNP_VOID', 'default', 'player_prop', 'FT', TRUE, 'VOID_STAKE', TRUE, 'Standard NBA player props include OT and void if player logs 0 seconds (DNP).'),
    ('NBA_Q1_PROP_REG_ONLY', 'default', 'player_prop', 'Q1', FALSE, 'VOID_STAKE', TRUE, 'First-quarter player props settle on Q1 only; DNP voids.')
ON CONFLICT (settlement_rule_id) DO NOTHING;
