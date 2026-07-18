-- ============================================================================
-- CaseCaster — Stored Procedures (Sanitized Demo Version)
-- ============================================================================
-- These mirror the two-step production refresh pipeline:
--   1. REBUILD_FACT_CASES()       raw source tables -> clean FACT_CASES
--   2. REBUILD_CASE_PREDICTIONS() FACT_CASES -> tiered CASE_PREDICTIONS
-- Source table/column names below are generic placeholders — swap in your
-- actual case management system's export schema.
-- ============================================================================

CREATE OR REPLACE PROCEDURE REBUILD_FACT_CASES()
RETURNS STRING
LANGUAGE SQL
AS
$$
BEGIN
    -- Replace RAW_CASE_DATA with your source system's raw table(s).
    -- In production this joins several raw tables (intake, resolution,
    -- medical specials, liability notes) into one denormalized fact table.
    -- A firm's training/test project IDs or internal-only records should be
    -- excluded here at the source, before anything downstream sees them.

    TRUNCATE TABLE FACT_CASES;

    INSERT INTO FACT_CASES (
        CASE_ID, CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE, PLAINTIFF_TYPE,
        INTAKE_DATE, RESOLUTION_DATE, DAYS_TO_RESOLUTION, WON,
        SETTLEMENT_AMOUNT, MEDICAL_SPECIALS, RECOVERY_MULTIPLE
    )
    SELECT
        CASE_ID,
        CASE_TYPE,
        INJURY_SEVERITY,
        LIABILITY_STANCE,
        PLAINTIFF_TYPE,
        INTAKE_DATE,
        RESOLUTION_DATE,
        DATEDIFF('day', INTAKE_DATE, RESOLUTION_DATE) AS DAYS_TO_RESOLUTION,
        WON,
        SETTLEMENT_AMOUNT,
        MEDICAL_SPECIALS,
        CASE
            WHEN MEDICAL_SPECIALS > 0 THEN ROUND(SETTLEMENT_AMOUNT / MEDICAL_SPECIALS, 2)
            ELSE NULL
        END AS RECOVERY_MULTIPLE
    FROM RAW_CASE_DATA
    WHERE EXCLUDE_FROM_ANALYSIS = FALSE;  -- e.g. training/test/internal records

    RETURN 'FACT_CASES rebuilt: ' || (SELECT COUNT(*) FROM FACT_CASES) || ' rows';
END;
$$;


CREATE OR REPLACE PROCEDURE REBUILD_CASE_PREDICTIONS(MIN_CASES_PER_TIER INTEGER DEFAULT 5)
RETURNS STRING
LANGUAGE SQL
AS
$$
BEGIN
    -- Rebuilds the tiered prediction table from FACT_CASES. Four tiers,
    -- most to least specific. Only buckets with at least MIN_CASES_PER_TIER
    -- won cases are kept, so predictions are never built on too-thin data.

    TRUNCATE TABLE CASE_PREDICTIONS;

    -- Tier 1: SPECIFIC (case type + severity + liability + plaintiff type)
    INSERT INTO CASE_PREDICTIONS (
        TIER, CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE, PLAINTIFF_TYPE,
        CASE_COUNT, WON_COUNT, WIN_RATE,
        SETTLEMENT_RANGE_LOW, SETTLEMENT_RANGE_HIGH,
        AVG_DAYS_TO_RESOLUTION, AVG_RECOVERY_MULTIPLE, CONFIDENCE_SCORE
    )
    SELECT
        'SPECIFIC', CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE, PLAINTIFF_TYPE,
        COUNT(*),
        SUM(IFF(WON, 1, 0)),
        ROUND(SUM(IFF(WON, 1, 0)) / COUNT(*), 3),
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        ROUND(AVG(DAYS_TO_RESOLUTION) FILTER (WHERE WON), 1),
        ROUND(AVG(RECOVERY_MULTIPLE) FILTER (WHERE WON), 2),
        ROUND(LEAST(0.5 + (SUM(IFF(WON, 1, 0)) / 40.0), 0.95), 2)
    FROM FACT_CASES
    GROUP BY CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE, PLAINTIFF_TYPE
    HAVING SUM(IFF(WON, 1, 0)) >= :MIN_CASES_PER_TIER;

    -- Tier 2: TYPE_SEV_LIAB (case type + severity + liability)
    INSERT INTO CASE_PREDICTIONS (
        TIER, CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE,
        CASE_COUNT, WON_COUNT, WIN_RATE,
        SETTLEMENT_RANGE_LOW, SETTLEMENT_RANGE_HIGH,
        AVG_DAYS_TO_RESOLUTION, AVG_RECOVERY_MULTIPLE, CONFIDENCE_SCORE
    )
    SELECT
        'TYPE_SEV_LIAB', CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE,
        COUNT(*),
        SUM(IFF(WON, 1, 0)),
        ROUND(SUM(IFF(WON, 1, 0)) / COUNT(*), 3),
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        ROUND(AVG(DAYS_TO_RESOLUTION) FILTER (WHERE WON), 1),
        ROUND(AVG(RECOVERY_MULTIPLE) FILTER (WHERE WON), 2),
        ROUND(LEAST(0.5 + (SUM(IFF(WON, 1, 0)) / 40.0), 0.95), 2)
    FROM FACT_CASES
    GROUP BY CASE_TYPE, INJURY_SEVERITY, LIABILITY_STANCE
    HAVING SUM(IFF(WON, 1, 0)) >= :MIN_CASES_PER_TIER;

    -- Tier 3: TYPE_SEVERITY (case type + severity)
    INSERT INTO CASE_PREDICTIONS (
        TIER, CASE_TYPE, INJURY_SEVERITY,
        CASE_COUNT, WON_COUNT, WIN_RATE,
        SETTLEMENT_RANGE_LOW, SETTLEMENT_RANGE_HIGH,
        AVG_DAYS_TO_RESOLUTION, AVG_RECOVERY_MULTIPLE, CONFIDENCE_SCORE
    )
    SELECT
        'TYPE_SEVERITY', CASE_TYPE, INJURY_SEVERITY,
        COUNT(*),
        SUM(IFF(WON, 1, 0)),
        ROUND(SUM(IFF(WON, 1, 0)) / COUNT(*), 3),
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        ROUND(AVG(DAYS_TO_RESOLUTION) FILTER (WHERE WON), 1),
        ROUND(AVG(RECOVERY_MULTIPLE) FILTER (WHERE WON), 2),
        ROUND(LEAST(0.5 + (SUM(IFF(WON, 1, 0)) / 40.0), 0.95), 2)
    FROM FACT_CASES
    GROUP BY CASE_TYPE, INJURY_SEVERITY
    HAVING SUM(IFF(WON, 1, 0)) >= :MIN_CASES_PER_TIER;

    -- Tier 4: TYPE_ONLY (case type only — the catch-all fallback)
    INSERT INTO CASE_PREDICTIONS (
        TIER, CASE_TYPE,
        CASE_COUNT, WON_COUNT, WIN_RATE,
        SETTLEMENT_RANGE_LOW, SETTLEMENT_RANGE_HIGH,
        AVG_DAYS_TO_RESOLUTION, AVG_RECOVERY_MULTIPLE, CONFIDENCE_SCORE
    )
    SELECT
        'TYPE_ONLY', CASE_TYPE,
        COUNT(*),
        SUM(IFF(WON, 1, 0)),
        ROUND(SUM(IFF(WON, 1, 0)) / COUNT(*), 3),
        PERCENTILE_CONT(0.25) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        PERCENTILE_CONT(0.75) WITHIN GROUP (ORDER BY SETTLEMENT_AMOUNT) FILTER (WHERE WON),
        ROUND(AVG(DAYS_TO_RESOLUTION) FILTER (WHERE WON), 1),
        ROUND(AVG(RECOVERY_MULTIPLE) FILTER (WHERE WON), 2),
        ROUND(LEAST(0.5 + (SUM(IFF(WON, 1, 0)) / 40.0), 0.95), 2)
    FROM FACT_CASES
    GROUP BY CASE_TYPE
    HAVING SUM(IFF(WON, 1, 0)) >= :MIN_CASES_PER_TIER;

    RETURN 'CASE_PREDICTIONS rebuilt: ' || (SELECT COUNT(*) FROM CASE_PREDICTIONS) || ' rows';
END;
$$;


-- ============================================================================
-- Cost guardrail — resource monitor (adjust credit thresholds to your plan)
-- ============================================================================
CREATE OR REPLACE RESOURCE MONITOR CASECASTER_MONITOR
    WITH CREDIT_QUOTA = 20
    FREQUENCY = MONTHLY
    START_TIMESTAMP = IMMEDIATELY
    TRIGGERS
        ON 75 PERCENT DO NOTIFY
        ON 100 PERCENT DO SUSPEND;

-- Example: attach to your warehouse and auto-suspend quickly since this
-- workload is small and bursty (dashboard queries, not constant traffic).
-- ALTER WAREHOUSE <your_warehouse_name>
--     SET RESOURCE_MONITOR = CASECASTER_MONITOR
--         AUTO_SUSPEND = 60
--         AUTO_RESUME = TRUE;
