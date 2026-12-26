-- Partner Ops schema + advanced queries, ported to T-SQL for SQL Server 2022.
-- Same pattern as the site's SQL Analytics practice (T30/T31): verify in SQLite
-- first, then port and re-verify in the real T-SQL dialect. Two real dialect
-- differences to know and be able to explain if asked:
--   1. SQLite's INTEGER PRIMARY KEY -> T-SQL's INT IDENTITY(1,1) PRIMARY KEY
--   2. SQLite's julianday(date1) - julianday(date2) for a day-count ->
--      T-SQL's DATEDIFF(day, date2, date1)

CREATE TABLE partners (
  partner_id      INT IDENTITY(1,1) PRIMARY KEY,
  partner_name    NVARCHAR(100) NOT NULL,
  region          NVARCHAR(20) NOT NULL,
  onboarding_date DATE NOT NULL,
  status          NVARCHAR(20) NOT NULL
);

CREATE TABLE e_agreements (
  agreement_id   INT IDENTITY(1,1) PRIMARY KEY,
  partner_id     INT NOT NULL REFERENCES partners(partner_id),
  agreement_type NVARCHAR(20) NOT NULL,
  status         NVARCHAR(20) NOT NULL,
  sent_date      DATE NULL,
  signed_date    DATE NULL,
  expiry_date    DATE NULL
);

CREATE TABLE payouts (
  payout_id             INT IDENTITY(1,1) PRIMARY KEY,
  partner_id            INT NOT NULL REFERENCES partners(partner_id),
  amount                DECIMAL(12,2) NOT NULL,
  payout_date           DATE NOT NULL,
  status                NVARCHAR(20) NOT NULL,
  payment_method        NVARCHAR(10) NOT NULL,
  finacle_reference_id  NVARCHAR(30) NULL
);

CREATE TABLE activity_logs (
  log_id        INT IDENTITY(1,1) PRIMARY KEY,
  partner_id    INT NOT NULL REFERENCES partners(partner_id),
  activity_type NVARCHAR(30) NOT NULL,
  activity_ts   DATETIME2 NOT NULL,
  details       NVARCHAR(200) NULL
);

CREATE TABLE discrepancies (
  discrepancy_id        INT IDENTITY(1,1) PRIMARY KEY,
  partner_id            INT NOT NULL REFERENCES partners(partner_id),
  related_payout_id     INT NULL REFERENCES payouts(payout_id),
  related_agreement_id  INT NULL REFERENCES e_agreements(agreement_id),
  issue_type            NVARCHAR(40) NOT NULL,
  detected_date         DATE NOT NULL,
  resolved              BIT NOT NULL DEFAULT 0
);
GO

-- I4 ported: agreements stuck 90+ days (DATEDIFF instead of julianday subtraction)
SELECT agreement_id, partner_id, sent_date,
       DATEDIFF(day, sent_date, '2026-09-09') AS days_stuck
FROM e_agreements
WHERE status = 'sent' AND signed_date IS NULL
  AND DATEDIFF(day, sent_date, '2026-09-09') > 90;
GO

-- A1 ported: payouts after agreement expiry (identical syntax to SQLite here --
-- date comparison and JOIN logic don't change across dialects)
SELECT p.payout_id, pt.partner_name, p.payout_date, e.expiry_date
FROM payouts p
JOIN partners pt ON pt.partner_id = p.partner_id
JOIN e_agreements e ON e.partner_id = p.partner_id
WHERE e.status = 'expired' AND p.payout_date > e.expiry_date AND p.status = 'completed';
GO

-- A2 ported: running total per partner (window functions are standard T-SQL,
-- no change needed from the SQLite version)
SELECT partner_id, payout_date, amount,
       SUM(amount) OVER (PARTITION BY partner_id ORDER BY payout_date
                          ROWS UNBOUNDED PRECEDING) AS running_total
FROM payouts WHERE partner_id = 1 ORDER BY payout_date;
GO

-- A3 ported: RANK() over an aggregated subquery -- identical syntax
SELECT partner_name, total_paid, RANK() OVER (ORDER BY total_paid DESC) AS rnk
FROM (
  SELECT pt.partner_name, SUM(p.amount) AS total_paid
  FROM partners pt JOIN payouts p ON p.partner_id = pt.partner_id
  GROUP BY pt.partner_id, pt.partner_name
) AS totals;
GO
