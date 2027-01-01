# Weekly letter replay

Use an isolated PostgreSQL instance with permission to create the disposable
`kirke_test` database. The test fixtures truncate that database. Never use a
shared instance. Install requirements.txt, set KIRKE_DATABASE_URL to the local
instance, then run from kirke/

    KIRKE_WEEKLY_FIXTURES=/path/to/days python -m pytest -q tests/test_letter.py

Supply one public BTCUSDT crowd day response per YYYY-MM-DD.json for 4 October
through 26 December 2026, inclusive. Do not commit the records. This mode uses
the supplied snapshots instead of calling the crowd service. The weekly entry
test substitutes the writer, remote loaders and delivery. The other tests use
the actual SQL, evidence, guard, SVG, HTML and PDF components.

Review a shock week against its split flows and a reversal week against the
same investors’ prior sales. Inspect the first chart and any cited quote in
the rendered draft. The topic levels are exploratory. A quote match means a
substring in the corresponding BTC section on the same date. It establishes
neither how widely a page was read nor why anyone traded.

The scheduled default is letter. Set WEEKLY_FORM=classic to restore the previous format. Running weekly with --form letter invokes real
services and can incur costs and send draft mail. It is not an offline test.
