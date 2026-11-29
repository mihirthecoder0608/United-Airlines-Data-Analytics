/* Project : Airline Operations & Customer Analytics (United Airlines, 2025)
   Author  : Mihir Mishra
   Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author. */

/* =====================================================================
   Airline Operations & Loyalty Analytics
   Script 1 of 4: create database, load the 12 monthly BTS files, build typed table
   Run in SSMS against localhost\SQLEXPRESS  (F5 to execute)

   BEFORE RUNNING:
   1. Put your Aviation_Project folder directly on the C: drive, so its path is  C:\Aviation_Project
      It must contain 12 folders  flights_2025_01 ... flights_2025_12  (01 = January ... 12 = December),
      each holding the file  T_ONTIME_REPORTING.csv
   2. If your folder is somewhere else, change @folder below to its path (ending with a backslash).
   3. If you see "Operating system error code 5 (Access is denied)", the folder is in a protected
      place (Desktop, Documents, Downloads). Move it to C:\Aviation_Project and run again.
   ===================================================================== */

IF DB_ID('AirlineOps') IS NULL CREATE DATABASE AirlineOps;
GO
USE AirlineOps;
GO

/* ---------- 1. STAGING TABLE: everything as text, exactly as in the file ---------- */
DROP TABLE IF EXISTS dbo.flights_stage;
CREATE TABLE dbo.flights_stage (
    YEAR NVARCHAR(10), MONTH NVARCHAR(10), DAY_OF_MONTH NVARCHAR(10), DAY_OF_WEEK NVARCHAR(10),
    FL_DATE NVARCHAR(40), OP_UNIQUE_CARRIER NVARCHAR(10),
    ORIGIN_AIRPORT_ID NVARCHAR(20), ORIGIN NVARCHAR(10),
    DEST_AIRPORT_ID NVARCHAR(20), DEST NVARCHAR(10),
    CRS_DEP_TIME NVARCHAR(10), DEP_TIME NVARCHAR(10), DEP_DELAY NVARCHAR(20), DEP_DEL15 NVARCHAR(10),
    ARR_TIME NVARCHAR(10), ARR_DELAY NVARCHAR(20), ARR_DEL15 NVARCHAR(10),
    CANCELLED NVARCHAR(10), DIVERTED NVARCHAR(10), AIR_TIME NVARCHAR(20), DISTANCE NVARCHAR(20),
    CARRIER_DELAY NVARCHAR(20), WEATHER_DELAY NVARCHAR(20), NAS_DELAY NVARCHAR(20),
    SECURITY_DELAY NVARCHAR(20), LATE_AIRCRAFT_DELAY NVARCHAR(30)
);
GO

/* ---------- 2. LOAD ALL 12 FILES ---------- */
DECLARE @folder NVARCHAR(200) = N'C:\Aviation_Project\';
DECLARE @m INT = 1, @sql NVARCHAR(MAX);

WHILE @m <= 12
BEGIN
    SET @sql = N'BULK INSERT dbo.flights_stage FROM ''' + @folder + N'flights_2025_'
             + RIGHT('0' + CAST(@m AS NVARCHAR(2)), 2) + N'\T_ONTIME_REPORTING.csv'' '
             + N'WITH (FIRSTROW = 2, FIELDTERMINATOR = '','', ROWTERMINATOR = ''\n'', TABLOCK);';
    PRINT 'Loading month ' + CAST(@m AS VARCHAR(2));
    EXEC sp_executesql @sql;
    SET @m += 1;
END
GO

/* ---------- 3. TYPED TABLE ---------- */
/* Blank text must become NULL, not 0 (TRY_CAST of '' gives 0), hence NULLIF(...,''). */
DROP TABLE IF EXISTS dbo.flights;
SELECT
    TRY_CONVERT(DATE, LEFT(FL_DATE, CHARINDEX(' ', FL_DATE + ' ') - 1), 101)      AS FlightDate,
    TRY_CAST(MONTH AS TINYINT)                                                     AS [Month],
    TRY_CAST(DAY_OF_WEEK AS TINYINT)                                               AS DayOfWeek,
    OP_UNIQUE_CARRIER                                                              AS Carrier,
    ORIGIN                                                                         AS Origin,
    DEST                                                                           AS Dest,
    TRY_CAST(CRS_DEP_TIME AS INT)                                                  AS CrsDepTime,
    CASE WHEN TRY_CAST(CRS_DEP_TIME AS INT) / 100 > 23 THEN 23
         ELSE TRY_CAST(CRS_DEP_TIME AS INT) / 100 END                              AS DepHour,
    TRY_CAST(NULLIF(DEP_DELAY, '') AS DECIMAL(9,2))                                AS DepDelay,
    TRY_CAST(NULLIF(ARR_DELAY, '') AS DECIMAL(9,2))                                AS ArrDelay,
    TRY_CAST(NULLIF(ARR_DEL15, '') AS DECIMAL(3,1))                                AS ArrDel15,
    TRY_CAST(NULLIF(CANCELLED, '') AS DECIMAL(3,1))                                AS Cancelled,
    TRY_CAST(NULLIF(DIVERTED, '') AS DECIMAL(3,1))                                 AS Diverted,
    TRY_CAST(NULLIF(DISTANCE, '') AS DECIMAL(9,2))                                 AS Distance,
    TRY_CAST(NULLIF(CARRIER_DELAY, '') AS DECIMAL(9,2))                            AS CarrierDelay,
    TRY_CAST(NULLIF(WEATHER_DELAY, '') AS DECIMAL(9,2))                            AS WeatherDelay,
    TRY_CAST(NULLIF(NAS_DELAY, '') AS DECIMAL(9,2))                                AS NasDelay,
    TRY_CAST(NULLIF(SECURITY_DELAY, '') AS DECIMAL(9,2))                           AS SecurityDelay,
    TRY_CAST(NULLIF(REPLACE(REPLACE(LATE_AIRCRAFT_DELAY, CHAR(13), ''), CHAR(10), ''), '') AS DECIMAL(9,2)) AS LateAircraftDelay
INTO dbo.flights
FROM dbo.flights_stage;
GO

CREATE CLUSTERED INDEX ix_flights_date ON dbo.flights (FlightDate);
CREATE NONCLUSTERED INDEX ix_flights_carrier ON dbo.flights (Carrier) INCLUDE (Origin, Dest, ArrDel15, ArrDelay);
GO

/* ---------- 4. SANITY CHECKS (expected values from the Python run) ---------- */
SELECT COUNT(*) AS total_rows FROM dbo.flights;                        -- expect 7,001,619
SELECT COUNT(*) AS ua_rows FROM dbo.flights WHERE Carrier = 'UA';      -- expect 795,271
SELECT [Month], COUNT(*) AS flights FROM dbo.flights GROUP BY [Month] ORDER BY [Month];  -- 12 rows
SELECT MIN(FlightDate) AS first_day, MAX(FlightDate) AS last_day FROM dbo.flights;       -- 2025-01-01 to 2025-12-31

/* Optional: free space once you are happy with the typed table */
-- DROP TABLE dbo.flights_stage;
