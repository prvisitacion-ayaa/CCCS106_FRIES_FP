# Release checklist (v1.0.0)

Do these steps on the machine that builds the package, after every member's work is merged to `main`.

1. Confirm the version is `1.0.0` in `pyproject.toml` and `src/app_info.py` (a test checks they match) and that the About screen shows it.
2. `ruff check .` and `pytest --cov --cov-report=term-missing` pass on a clean clone.
3. Build and **test the package** (search must still work: scikit-learn has to be bundled):
   ```bash
   flet build windows     # on Windows; use macos / linux / apk on those platforms
   ```
4. Zip the output, e.g. `Learn2Earn-1.0.0-windows.zip`, then create checksums:
   ```bash
   # macOS / Linux
   sha256sum Learn2Earn-1.0.0-windows.zip > SHA256SUMS.txt
   ```
   ```powershell
   # Windows
   (Get-FileHash .\Learn2Earn-1.0.0-windows.zip -Algorithm SHA256).Hash + "  Learn2Earn-1.0.0-windows.zip" | Out-File SHA256SUMS.txt -Encoding ascii
   ```
5. Tag and push:
   ```bash
   git tag -a v1.0.0 -m "Learn2Earn 1.0.0"
   git push origin v1.0.0
   ```
6. Create the GitHub Release for `v1.0.0`: attach the zip and `SHA256SUMS.txt`, paste the CHANGELOG entry, system requirements, install steps and how to report a bug (GitHub Issues).
7. Create the submission zip from the tag:
   ```bash
   git archive --format=zip --output CCCS106_<TeamName>_FP.zip v1.0.0
   ```
8. Record the 10-15 minute video from the **packaged** release, upload it as Unlisted, then add the link to the top of the README in a README-only commit.
