/* Project : Airline Operations & Customer Analytics (United Airlines, 2025)
   Author  : Mihir Mishra
   Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author. */

/* =====================================================================
   Phase 4, Step 2: Loyalty customer engagement + promotion analysis in SQL (COMPLETE, Q1-Q5 in order)
   PRACTICE DATA: flights are real, customer behaviour is assumed (see README_assumptions.txt)

   Press F5 with nothing highlighted to run everything. Each result has a small label table above it.

   Needs the files in  C:\Aviation_Project\loyalty  (made by 03_make_loyalty_data.py)
   ===================================================================== */
USE AirlineOps;
GO

/* =========================== PART 1: LOAD THE THREE TABLES =========================== */
DROP TABLE IF EXISTS dbo.loyalty_members, dbo.loyalty_trips, dbo.loyalty_promo, dbo.trips_stage;
GO

CREATE TABLE dbo.loyalty_members (member_id INT PRIMARY KEY, tier VARCHAR(10), tenure_years INT);
CREATE TABLE dbo.loyalty_promo   (member_id INT PRIMARY KEY, promo_sent INT, booked_next_90d INT);
-- trips is loaded as text first, because cancelled flights have an empty delay
CREATE TABLE dbo.trips_stage (member_id NVARCHAR(20), trip_date NVARCHAR(20), origin NVARCHAR(10), dest NVARCHAR(10),
                              arrival_delay_min NVARCHAR(20), cancelled NVARCHAR(5), delay_group NVARCHAR(30));
GO

BULK INSERT dbo.loyalty_members FROM 'C:\Aviation_Project\loyalty\loyalty_members.csv'
    WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '\n', TABLOCK);
BULK INSERT dbo.loyalty_promo   FROM 'C:\Aviation_Project\loyalty\loyalty_promo_results.csv'
    WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '\n', TABLOCK);
BULK INSERT dbo.trips_stage     FROM 'C:\Aviation_Project\loyalty\loyalty_trips.csv'
    WITH (FIRSTROW = 2, FIELDTERMINATOR = ',', ROWTERMINATOR = '\n', TABLOCK);
GO

SELECT TRY_CAST(member_id AS INT)                        AS member_id,
       TRY_CAST(trip_date AS DATE)                       AS trip_date,
       origin, dest,
       TRY_CAST(NULLIF(arrival_delay_min, '') AS FLOAT)  AS arrival_delay_min,
       TRY_CAST(REPLACE(cancelled, CHAR(13), '') AS INT) AS cancelled,
       REPLACE(delay_group, CHAR(13), '')                AS delay_group
INTO dbo.loyalty_trips
FROM dbo.trips_stage;
GO
DROP TABLE dbo.trips_stage;
GO

/* ---- CHECK: expect 50000 / 50000 / 50000, and 530 cancelled trips with no arrival delay ---- */
SELECT (SELECT COUNT(*) FROM dbo.loyalty_members) AS members,
       (SELECT COUNT(*) FROM dbo.loyalty_trips)   AS trips,
       (SELECT COUNT(*) FROM dbo.loyalty_promo)   AS promo_rows,
       (SELECT COUNT(*) FROM dbo.loyalty_trips WHERE arrival_delay_min IS NULL) AS trips_without_delay;
GO

/* =========================== THE QUESTIONS =========================== */

/* ---------- Q1: do the three tables join properly? (expect 50000 and 50000) ---------- */
SELECT 'Q1: do the three tables join properly? (expect 50000 and 50000)' AS section;
SELECT COUNT(*) AS joined_rows,
       COUNT(DISTINCT m.member_id) AS distinct_members
FROM dbo.loyalty_members m
JOIN dbo.loyalty_trips t ON t.member_id = m.member_id
JOIN dbo.loyalty_promo r ON r.member_id = m.member_id;

/* ---------- Q2: booked again % by tier and trip experience (no promotion) ---------- */
SELECT 'Q2: booked again % by tier and trip experience (no promotion)' AS section;
SELECT m.tier,
       ROUND(100.0 * AVG(CASE WHEN t.delay_group = 'On time'        THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS on_time,
       ROUND(100.0 * AVG(CASE WHEN t.delay_group = '15-59 min late' THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS late_15_59,
       ROUND(100.0 * AVG(CASE WHEN t.delay_group = '60+ min late'   THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS late_60_plus,
       ROUND(100.0 * AVG(CASE WHEN t.delay_group = 'Cancelled'      THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS cancelled
FROM dbo.loyalty_members m
JOIN dbo.loyalty_trips t ON t.member_id = m.member_id
JOIN dbo.loyalty_promo r ON r.member_id = m.member_id
WHERE r.promo_sent = 0
GROUP BY m.tier
ORDER BY CASE m.tier WHEN 'Basic' THEN 1 WHEN 'Silver' THEN 2 WHEN 'Gold' THEN 3
                     WHEN 'Platinum' THEN 4 ELSE 5 END;

/* ---------- Q3: did the promotion work? (booked again %, by trip experience) ---------- */
SELECT 'Q3: did the promotion work? (booked again %, by trip experience)' AS section;
SELECT t.delay_group,
       SUM(CASE WHEN r.promo_sent = 1 THEN 1 ELSE 0 END) AS members_with_promo,
       SUM(CASE WHEN r.promo_sent = 0 THEN 1 ELSE 0 END) AS members_no_promo,
       ROUND(100.0 * AVG(CASE WHEN r.promo_sent = 0 THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS no_promo_pct,
       ROUND(100.0 * AVG(CASE WHEN r.promo_sent = 1 THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS promo_pct,
       ROUND(100.0 * (AVG(CASE WHEN r.promo_sent = 1 THEN CAST(r.booked_next_90d AS FLOAT) END)
                    - AVG(CASE WHEN r.promo_sent = 0 THEN CAST(r.booked_next_90d AS FLOAT) END)), 1) AS extra_bookings_per_100
FROM dbo.loyalty_trips t
JOIN dbo.loyalty_promo r ON r.member_id = t.member_id
GROUP BY t.delay_group
ORDER BY CASE t.delay_group WHEN 'On time' THEN 1 WHEN '15-59 min late' THEN 2 WHEN '60+ min late' THEN 3 ELSE 4 END;

/* ---------- Q4: who should get the promotion first? (groups with 300+ members in each half) ---------- */
SELECT 'Q4: who should get the promotion first? (groups with 300+ members in each half)' AS section;
WITH seg AS (
    SELECT m.tier, t.delay_group,
           SUM(CASE WHEN r.promo_sent = 1 THEN 1 ELSE 0 END) AS n_promo,
           SUM(CASE WHEN r.promo_sent = 0 THEN 1 ELSE 0 END) AS n_none,
           100.0 * (AVG(CASE WHEN r.promo_sent = 1 THEN CAST(r.booked_next_90d AS FLOAT) END)
                  - AVG(CASE WHEN r.promo_sent = 0 THEN CAST(r.booked_next_90d AS FLOAT) END)) AS extra_per_100
    FROM dbo.loyalty_members m
    JOIN dbo.loyalty_trips t ON t.member_id = m.member_id
    JOIN dbo.loyalty_promo r ON r.member_id = m.member_id
    GROUP BY m.tier, t.delay_group
)
SELECT RANK() OVER (ORDER BY extra_per_100 DESC) AS target_rank,
       tier, delay_group, n_promo, n_none, ROUND(extra_per_100, 1) AS extra_bookings_per_100
FROM seg
WHERE n_promo >= 300 AND n_none >= 300
ORDER BY target_rank;

/* ---------- Q5: which departure hubs disrupt the most loyalty members? ---------- */
SELECT 'Q5: which departure hubs disrupt the most loyalty members?' AS section;
SELECT t.origin AS hub,
       COUNT(*) AS members,
       ROUND(100.0 * AVG(CASE WHEN t.delay_group IN ('60+ min late', 'Cancelled') THEN 1.0 ELSE 0.0 END), 1) AS disrupted_pct,
       ROUND(100.0 * AVG(CASE WHEN r.promo_sent = 0 THEN CAST(r.booked_next_90d AS FLOAT) END), 1) AS booked_again_pct_no_promo
FROM dbo.loyalty_trips t
JOIN dbo.loyalty_promo r ON r.member_id = t.member_id
WHERE t.origin IN ('EWR', 'ORD', 'DEN', 'IAH', 'SFO', 'LAX')
GROUP BY t.origin
ORDER BY disrupted_pct DESC;
