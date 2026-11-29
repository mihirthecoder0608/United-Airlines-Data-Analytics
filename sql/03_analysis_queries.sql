/* Project : Airline Operations & Customer Analytics (United Airlines, 2025)
   Author  : Mihir Mishra
   Note    : Code drafted with AI assistance (Claude, Anthropic); run, checked and presented by the author. */

/* =====================================================================
   Script 3 of 3: analysis queries (each answers one business question)
   Run one query at a time: highlight it, press F5.
   ===================================================================== */
USE AirlineOps;
GO

/* Q1. How does United compare with other airlines? (ranking with a window function) */
WITH completed AS (
    SELECT Carrier, COUNT(*) AS completed_flights,
           100.0 * AVG(CAST(OnTime AS FLOAT)) AS on_time_pct,
           AVG(ArrDelay) AS avg_arr_delay_min
    FROM dbo.vw_completed
    GROUP BY Carrier
),
cancels AS (
    SELECT Carrier, COUNT(*) AS all_flights,
           100.0 * AVG(CAST(Cancelled AS FLOAT)) AS cancel_pct
    FROM dbo.flights
    GROUP BY Carrier
)
SELECT RANK() OVER (ORDER BY c.on_time_pct DESC) AS otp_rank,
       c.Carrier, k.all_flights,
       ROUND(c.on_time_pct, 1) AS on_time_pct,
       ROUND(c.avg_arr_delay_min, 1) AS avg_arr_delay_min,
       ROUND(k.cancel_pct, 1) AS cancel_pct
FROM completed c JOIN cancels k ON k.Carrier = c.Carrier
ORDER BY otp_rank;
GO

/* Q2. Which months are worst? United vs the whole industry */
SELECT [Month],
       ROUND(100.0 * AVG(CASE WHEN Carrier = 'UA' THEN CAST(OnTime AS FLOAT) END), 1) AS ua_on_time_pct,
       ROUND(100.0 * AVG(CAST(OnTime AS FLOAT)), 1)                                   AS all_airlines_on_time_pct
FROM dbo.vw_completed
GROUP BY [Month]
ORDER BY [Month];
GO

/* Q3. Which United hubs are worst? */
SELECT TOP 10
       Origin AS hub,
       COUNT(*) AS flights,
       ROUND(100.0 * AVG(CAST(OnTime AS FLOAT)), 1) AS on_time_pct,
       ROUND(AVG(DepDelay), 1) AS avg_dep_delay_min,
       SUM(CASE WHEN ArrDelay >= 15 THEN ArrDelay ELSE 0 END) AS delay_minutes
FROM dbo.vw_ua_completed
GROUP BY Origin
ORDER BY flights DESC;
GO

/* Q4. WHY are flights late? Share of delay minutes by cause, United vs industry */
WITH causes AS (
    SELECT CASE WHEN Carrier = 'UA' THEN 'United' ELSE 'Other airlines' END AS grp,
           SUM(CarrierDelay) AS airline_caused, SUM(WeatherDelay) AS weather,
           SUM(NasDelay) AS air_traffic_airport, SUM(SecurityDelay) AS security,
           SUM(LateAircraftDelay) AS late_aircraft
    FROM dbo.vw_completed
    GROUP BY CASE WHEN Carrier = 'UA' THEN 'United' ELSE 'Other airlines' END
)
SELECT grp,
       ROUND(100.0 * late_aircraft / t.total, 1)       AS late_aircraft_pct,
       ROUND(100.0 * air_traffic_airport / t.total, 1) AS air_traffic_airport_pct,
       ROUND(100.0 * airline_caused / t.total, 1)      AS airline_caused_pct,
       ROUND(100.0 * weather / t.total, 1)             AS weather_pct,
       ROUND(100.0 * security / t.total, 1)            AS security_pct
FROM causes
CROSS APPLY (SELECT airline_caused + weather + air_traffic_airport + security + late_aircraft AS total) t;
GO

/* Q5. The domino effect through the day (United) */
SELECT DepHour,
       COUNT(*) AS flights,
       ROUND(100.0 * AVG(CAST(OnTime AS FLOAT)), 1) AS on_time_pct,
       ROUND(100.0 * SUM(LateAircraftDelay) /
             NULLIF(SUM(CarrierDelay + WeatherDelay + NasDelay + SecurityDelay + LateAircraftDelay), 0), 1)
             AS late_aircraft_share_pct
FROM dbo.vw_ua_completed
GROUP BY DepHour
HAVING COUNT(*) >= 500
ORDER BY DepHour;
GO

/* Q6. WHAT FIRST? Route priority with a running (Pareto) share of all delay minutes */
WITH route AS (
    SELECT Route, COUNT(*) AS flights,
           100.0 * AVG(CAST(OnTime AS FLOAT)) AS on_time_pct,
           SUM(CASE WHEN ArrDelay >= 15 THEN ArrDelay ELSE 0 END) AS delay_minutes
    FROM dbo.vw_ua_completed
    GROUP BY Route
    HAVING COUNT(*) >= 1000
)
SELECT TOP 25
       RANK() OVER (ORDER BY delay_minutes DESC) AS priority_rank,
       Route, flights,
       ROUND(on_time_pct, 1) AS on_time_pct,
       delay_minutes,
       ROUND(100.0 * delay_minutes / SUM(delay_minutes) OVER (), 2) AS share_of_delay_pct,
       ROUND(100.0 * SUM(delay_minutes) OVER (ORDER BY delay_minutes DESC
                                              ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW)
                   / SUM(delay_minutes) OVER (), 1) AS cumulative_share_pct
FROM route
ORDER BY priority_rank;
GO

/* Q7. Month-over-month change in United's on-time % (LAG) */
WITH m AS (
    SELECT [Month], 100.0 * AVG(CAST(OnTime AS FLOAT)) AS otp
    FROM dbo.vw_ua_completed GROUP BY [Month]
)
SELECT [Month], ROUND(otp, 1) AS on_time_pct,
       ROUND(otp - LAG(otp) OVER (ORDER BY [Month]), 1) AS change_vs_prev_month
FROM m ORDER BY [Month];
GO

/* Q8. 7-day rolling on-time % for United (smooths daily noise; good for the dashboard) */
WITH daily AS (
    SELECT FlightDate, 100.0 * AVG(CAST(OnTime AS FLOAT)) AS otp, COUNT(*) AS flights
    FROM dbo.vw_ua_completed GROUP BY FlightDate
)
SELECT FlightDate, flights, ROUND(otp, 1) AS daily_on_time_pct,
       ROUND(AVG(otp) OVER (ORDER BY FlightDate ROWS BETWEEN 6 PRECEDING AND CURRENT ROW), 1) AS rolling_7day_pct
FROM daily ORDER BY FlightDate;
GO

/* Q9. Worst 10 days for United, and what drove them */
SELECT TOP 10 FlightDate, COUNT(*) AS flights,
       ROUND(100.0 * AVG(CAST(OnTime AS FLOAT)), 1) AS on_time_pct,
       SUM(WeatherDelay) AS weather_min, SUM(NasDelay) AS air_traffic_min, SUM(LateAircraftDelay) AS late_aircraft_min
FROM dbo.vw_ua_completed
GROUP BY FlightDate
ORDER BY AVG(CAST(OnTime AS FLOAT)) ASC;
GO
