-- Partner Ops practice schema (fictional data).
-- Partners, e-agreements, payouts, activity logs and discrepancies.

CREATE TABLE partners (
  partner_id     INTEGER PRIMARY KEY,
  partner_name   TEXT NOT NULL,
  region         TEXT NOT NULL,          -- North, South, East, West
  onboarding_date DATE NOT NULL,
  status         TEXT NOT NULL           -- active, suspended, pending
);

CREATE TABLE e_agreements (
  agreement_id     INTEGER PRIMARY KEY,
  partner_id       INTEGER NOT NULL REFERENCES partners(partner_id),
  agreement_type   TEXT NOT NULL,        -- Standard, Premium, Custom
  status           TEXT NOT NULL,        -- draft, sent, signed, expired
  sent_date        DATE,
  signed_date      DATE,
  expiry_date      DATE
);

CREATE TABLE payouts (
  payout_id           INTEGER PRIMARY KEY,
  partner_id           INTEGER NOT NULL REFERENCES partners(partner_id),
  amount               NUMERIC NOT NULL,
  payout_date          DATE NOT NULL,
  status               TEXT NOT NULL,    -- pending, completed, failed, disputed
  payment_method       TEXT NOT NULL,    -- NEFT, RTGS, IMPS
  finacle_reference_id TEXT
);

CREATE TABLE activity_logs (
  log_id       INTEGER PRIMARY KEY,
  partner_id   INTEGER NOT NULL REFERENCES partners(partner_id),
  activity_type TEXT NOT NULL,           -- login, agreement_view, payout_request,
                                          -- document_upload, dispute_raised
  activity_ts  DATETIME NOT NULL,
  details      TEXT
);

CREATE TABLE discrepancies (
  discrepancy_id     INTEGER PRIMARY KEY,
  partner_id         INTEGER NOT NULL REFERENCES partners(partner_id),
  related_payout_id  INTEGER REFERENCES payouts(payout_id),
  related_agreement_id INTEGER REFERENCES e_agreements(agreement_id),
  issue_type         TEXT NOT NULL,      -- amount_mismatch, missing_signature,
                                          -- duplicate_payout, expired_agreement_active_payout,
                                          -- activity_gap
  detected_date      DATE NOT NULL,
  resolved           INTEGER NOT NULL DEFAULT 0   -- 0/1, SQLite boolean convention
);
