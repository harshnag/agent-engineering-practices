# Upload retries

Failed uploads are retried by the ingest service up to 5 times. It waits 30 seconds between attempts. The Platform Team says total retry time must not exceed 10 minutes, because longer windows hide outages. Version 2.4.1 (released 2026-03-14) lowered the default batch size from 1000 records to 500.

The proxy probably rejects uploads over 2 GB, so clients should split them first. To change the limit, set `MAX_RETRIES` in `config/ingest.yaml`; see https://docs.example.com/ingest/retries for the full reference. The proxy logs "payload too large" when it refuses a request. Most failures come from expired tokens, not network errors. If a token expires during an upload, the client may refresh it once and then resume. Each retry writes one log line with its attempt number, and an alert fires after 3 failures in a row. Because retried uploads keep their original request ID, duplicates can be detected downstream. Operators must never delete the dead-letter queue by hand.
