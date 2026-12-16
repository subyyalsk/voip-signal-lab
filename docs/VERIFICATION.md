# Verification record

The packaged suite ran under Python 3.12.16 on Linux with 15 passing tests. The original console output is in [test-output.txt](test-output.txt). Re-run the tests after changing code or dependencies.

Additional local checks started this service on its HTTP port, fetched the dashboard resources, checked authentication and ran a synthetic workflow. An online SQLite snapshot passed its integrity check. The service then started in production configuration using a separate copy of that snapshot, with the original records available and the demo operator credential denied.

The shell scripts were checked for syntax, the secret generator was exercised in a temporary directory, and the YAML manifests were parsed. The browser check is supplied for Playwright. No visual browser result, Windows run, live provider or PBX connection, container build, remote CI result, load guarantee, customer outcome or hosted deployment is claimed.

## Repeatable checks

```bash
python -m unittest discover -s tests -v
```

Start the server and exercise the README walkthrough. While it is running, execute the following from a second terminal in the same repository. Choose a new snapshot filename for each run.

```bash
python scripts/snapshot.py snapshots/demo.sqlite
python scripts/snapshot.py snapshots/demo.sqlite --check
```
