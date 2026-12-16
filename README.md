# SignalLab

A VoIP diagnostics workbench for call-leg statistics, SIP setup timelines and RTP quality analysis using CSV metadata.

**Python 3.12 · FastAPI · SQLite · RTP sequence analysis · local k-nearest neighbors**

## Run locally

Install Python 3.12. On Windows, double-click `run.cmd` in the extracted project folder. It creates a virtual environment and installs the dependencies. For a manual start on macOS or Linux, use a terminal in the repository root.

```bash
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt
python app.py
```

On Windows CMD, activate an existing environment with `.venv\Scripts\activate.bat`. The first installation requires access to the package index.

Open [the dashboard](http://127.0.0.1:8114) on this machine. The loopback demo signs in with `local-demo`. This mode uses synthetic examples and local SQLite storage. Keep demo mode private. Press Ctrl+C in its terminal to stop the process.

## Demo walkthrough

Choose **Analyze sample RTP**. The downlink includes five gaps, ten reordered packets and a sequence wrap. Compare it with the uplink. Switch to **SIP setup timeline** and analyze the sample to inspect a 200 response, a 486 response and an incomplete setup. Choose **Call detail records** to inspect the 70% synthetic answer rate.

For your own test, download an example CSV, change a row, enter a unique title and upload the file. Export reports as JSON. Delete a saved report in the dashboard after review.

## Architecture

```mermaid
flowchart LR
  M[Asterisk export] --> C[Normalize call legs]
  C --> V[Validate CSV]
  S[SIP metadata] --> V
  R[RTP headers] --> V
  V --> A[Per-format analysis]
  A --> K[Stream advisory]
  A --> D[Saved report]
  K --> D
  D --> X[Dashboard and JSON export]
```

## Data formats

| Format | Input columns | Interpretation |
| --- | --- | --- |
| CDR | `call_id,trunk,duration,billsec,disposition` | Unique leg ID, route alias, seconds, billable seconds, normalized status |
| SIP | `call_id,ms,source,target,message` | One INVITE setup attempt per ID, relative milliseconds, aliases, method or response |
| RTP | `stream,seq,timestamp,arrival_ms,clock_hz` | Direction and SSRC alias, 16-bit sequence, 32-bit RTP timestamp, local arrival milliseconds, negotiated timestamp rate |

Use the example files as schemas. Upload only data you can share. Replace personal identifiers, hostnames, addresses and phone numbers with aliases. No audio or packet payload is needed. Raw CSV is parsed in memory. Reports store aggregate results and the submitted SIP timeline metadata.

### Asterisk conversion

```bash
python scripts/asterisk.py examples/master-synthetic.csv normalized.csv
```

The adapter assumes the common headerless cdr_csv order with duration, billsec and disposition in columns 13 through 15. It emits surrogate leg IDs and uses the destination channel technology as a group. Verify the mapping against your own export first. Custom columns or real trunk aliases need explicit mapping. The output path must be new.

### Reading the results

- Answer rate divides answered legs by all legs. Multiple legs can belong to one customer call. ACD averages billable seconds of answered legs. Wait is duration minus billsec. Use a consistent source and routing policy for comparisons.
- The SIP view takes the first 2xx–6xx after the INVITE in one isolated setup attempt. Remove response messages for unrelated transactions. Split forks, authentication retries and re-INVITEs into separate attempts. The timeline does not decode raw SIP messages.
- RTP sequence numbers extend around the closest 16-bit cycle. The analyzer counts unique packets, duplicates and reordering. Loss estimates count missing sequence values inside the observed range. Sender restarts, discontinuities and capture drops can affect interpretation. Split a stream if the source or clock changes.
- The jitter calculation uses the RFC 3550 interarrival estimator in milliseconds on unique packets in arrival order. It handles timestamp wrap. A short sample under 20 unique packets suppresses advisory labels.
- `reference.json` contains 16 illustrative loss/jitter examples for a three-neighbor advisory. This is a heuristic aid. Packet gaps alone cannot establish a network fault, a one-way audio diagnosis or a measured MOS.

## API

`GET /api/examples/{kind}` returns sample text. `POST /api/reports` expects `kind`, `title` and `csv_text`. `GET /api/reports` lists the newest 50 results. `GET` or `DELETE /api/reports/{id}` retrieves or removes a report. See `/api/schema` with operator authentication. The UI caps uploads at 3 MB. The server accepts up to 50,000 rows with a 4 MB JSON request limit and 5 MB result limit.

[RFC 3550, section 6.4.1 and Appendix A.8](https://www.rfc-editor.org/rfc/rfc3550#section-6.4.1) · [Asterisk CDR field definitions](https://docs.asterisk.org/Configuration/Reporting/Call-Detail-Records-CDR/CDR-Specification/)

## Verification

```bash
python -m unittest discover -s tests -v
```

The suite contains 15 automated tests. See [verification notes](docs/VERIFICATION.md) and [the test run](docs/test-output.txt). With a local Python environment, you can also install Playwright, run `python -m playwright install chromium` and execute `python scripts/browser_test.py`. Stop the demo on port 8114 first. The workflow under `.github/workflows` runs tests, creates dashboard screenshots and checks the container startup when enabled on a runner.

## Deployment

The [VPS runbook](docs/DEPLOY.md) covers the single-host Docker Compose deployment, private access, credentials, operations, online backups and rollback. Demo data belongs in a separate environment.

The service accepts normalized metadata. Live SIP endpoint registration, packet capture and PBX configuration are outside its scope. Set a deletion schedule and storage limit for derived reports.
