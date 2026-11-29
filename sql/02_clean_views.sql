/* Project : Airline Operations & Customer Analytics (United Airlines, 2025)
   Author  : Mihir Mishra
   Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author. */

/* =====================================================================
   Script 2 of 3: data-quality checks and clean views
   ===================================================================== */
USE AirlineOps;
GO

/* ---------- DATA-QUALITY CHECKS ---------- */
-- 1. Cancelled / diverted flights (expect ~102,876 cancelled and ~19,258 diverted)
SELECT SUM(CASE WHEN Cancelled = 1 THEN 1 ELSE 0 END) AS cancelled_flights,
       SUM(CASE WHEN Diverted  = 1 THEN 1 ELSE 0 END) AS diverted_flights
FROM dbo.flights;

-- 2. Completed flights that still have no arrival delay (expect ~1)
SELECT COUNT(*) AS completed_without_arrival_delay
FROM dbo.flights
WHERE Cancelled = 0 AND Diverted = 0 AND ArrDelay IS NULL;

-- 3. Delay causes should exist ONLY for flights that arrived 15+ min late (expect 0 and 0)
SELECT SUM(CASE WHEN ArrDel15 = 1 AND CarrierDelay IS NULL THEN 1 ELSE 0 END) AS late_flights_missing_cause,
       SUM(CASE WHEN ArrDel15 = 0 AND CarrierDelay IS NOT NULL THEN 1 ELSE 0 END) AS ontime_flights_with_cause
FROM dbo.flights;

-- 4. Airlines present (expect 14)
SELECT Carrier, COUNT(*) AS flights FROM dbo.flights GROUP BY Carrier ORDER BY flights DESC;
GO

/* ---------- CLEAN VIEWS ---------- */
-- Completed flights = took off, landed at the planned airport, and have an arrival delay value.
-- Cancelled and diverted flights are counted separately; they have no arrival delay to measure.
CREATE OR ALTER VIEW dbo.vw_completed AS
SELECT *,
       CASE WHEN ArrDel15 = 0 THEN 1 ELSE 0 END AS OnTime,
       Origin + '-' + Dest AS Route
FROM dbo.flights
WHERE Cancelled = 0 AND Diverted = 0 AND ArrDelay IS NOT NULL;
GO

CREATE OR ALTER VIEW dbo.vw_ua_completed AS
SELECT * FROM dbo.vw_completed WHERE Carrier = 'UA';
GO

SELECT COUNT(*) AS completed_flights FROM dbo.vw_completed;       -- expect 6,879,484
SELECT COUNT(*) AS ua_completed FROM dbo.vw_ua_completed;          -- expect 786,377
