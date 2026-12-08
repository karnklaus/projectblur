# ProjectBlur Open-Source Release Plan

This is a plan, not a completed migration. Nothing here describes GitHub
hosting as already in effect: the current git remote is GitLab
(`gitlab.com/wisawathept/blur-face-pdpa`), and the move to GitHub is a future
step the user has explicitly deferred. Update this record instead of
rewriting history once each step below is actually carried out.

The goal has two audiences with different needs:

- **Developers** who clone the repository, read the code, and extend it.
- **End users** who want a working anonymization tool without installing
  Python, without cloning, and without reading source code.

## 1. Legal status (the blocking item)

Before today, the repository had no `LICENSE` file. Under default copyright
law, a public repository with no license grants no rights to use, modify, or
fork the code, regardless of visibility. This is now closed at the
ProjectBlur-code level:

- **Added:** top-level `LICENSE` (MIT), decided directly by the user on
  2026-08-27.

This does **not** close every license question. Two items were open before
this plan and remain open:

- `research/external_repositories/retinaface.md` documents the upstream
  RetinaFace repository license as reported MIT, but explicitly instructs
  "check the upstream repository license before distributing modified source
  code" — that check has not been recorded as done.
- `research/external_repositories/openvino_retinaface.md` notes the Open
  Model Zoo entry's original model license needs verification separately from
  OpenVINO/Open Model Zoo's own Apache-2.0 license.
- The SFace embedding model (`models/opencv/sface/face_recognition_sface_2021dec.onnx`),
  now bundled by the desktop launcher, has **no** research doc under
  `research/external_repositories/` recording its license, unlike YuNet
  (`yunet.md`, confirmed MIT) or RetinaFace. This must be written and verified
  before the model ships in a public release, following the same format as
  `yunet.md`.
- `pyvirtualcam`, added on 2026-08-30 as the virtual-camera output backend
  (`DEC-009`), is **GPL-2.0** while ProjectBlur is MIT. Its license is verified
  and recorded in `research/external_repositories/pyvirtualcam.md`. It is
  deliberately an optional `virtualcam` extra rather than a default dependency,
  so a plain MIT install does not pull GPL-2.0 code in. What is **not**
  decided is whether a distributed build — in particular a PyInstaller bundle
  under section 3 — may include it, and under what license that bundle would
  then be offered. The screen-ingestion dependency `mss` is MIT and raises no
  equivalent question.

**Action before any public release tag:** write
`research/external_repositories/sface.md` with the same license verification
`yunet.md` carries, change the two "check before distributing" notes above
into recorded verification results (with a date and source consulted), and
decide in writing whether the packaged build ships the GPL-2.0 virtual camera
or leaves it as a separate opt-in install, per `AGENTS.md`'s rule that
presentation and release claims must trace to recorded evidence, not memory.

## 2. Repository hygiene for public contributors

Not yet present; add before or at the same time as making the repository
public, regardless of which host it ends up on:

| File | Purpose |
| --- | --- |
| `CONTRIBUTING.md` | Human-facing entry point: link to `AGENTS.md`/`CODING_RULES.md` (currently written for AI agents, not onboarding humans), explain branch/PR flow, required tests (`docs/TESTING.md`), and the privacy rule that test assets must be synthetic or explicitly authorized — never real faces. |
| `CODE_OF_CONDUCT.md` | Standard contributor expectations; a face-anonymization/PDPA tool draws contributors and users who care about privacy norms, so this is worth having from day one, not added reactively. |
| `SECURITY.md` | How to privately report a vulnerability. Material here specifically: the whitelist store keeps face embeddings on disk (`data/whitelists/` by default, or the desktop app's per-user data directory) — a report path for "embeddings leaked/recoverable" needs to exist before strangers run this. |
| `.gitattributes` | `* text=auto eol=lf` at minimum. A prior merge attempt with a sibling repository hit a CRLF/LF mismatch that made every line of every file look changed; public contributors on Windows will hit the same problem without this file. |
| `.github/ISSUE_TEMPLATE/` (or GitLab's `.gitlab/issue_templates/` if staying there) | Bug report and feature request templates. Worth asking for: browser/OS, detector backend (YuNet/OpenVINO/TensorFlow), and whether the report involves real biometric data (which must never be attached). |
| `.github/PULL_REQUEST_TEMPLATE.md` | Checklist: tests run, `compileall` passed, no biometric data added, development record updated per `AGENTS.md`. |

## 3. Dual-audience distribution

### For developers (clone and build)

Already true today and does not need to change:

- `README.md` documents `python -m venv .venv` + `requirements.txt` + `run.ps1`.
- `docs/TESTING.md` documents the offline, mocked unit-test suite.
- `pyproject.toml` (added this session) makes the package installable with
  `pip install -e .`, with `openvino` split into an optional extra so a
  developer working on the default YuNet path is not forced to pull a ~76 MB
  wheel they will not use.

What to add for this audience specifically:

- A `CONTRIBUTING.md` entry point (above) rather than expecting new
  contributors to read `AGENTS.md`, which is written as agent instructions,
  not a human quick-start.
- Badges on `README.md` once CI exists on the public host: build status,
  license, latest release version.

### For end users (download and run, no Python required)

This is what the desktop packaging built this session exists for. The full
path, once finished:

1. `src/projectblur/desktop.py` — already implemented and verified this
   session: picks a free local port, runs the existing FastAPI app on a
   background thread, and opens a native window (WebView2 on Windows) with no
   terminal, no typed command, and no visible `localhost` URL. Verified by
   running the built `projectblur.exe` console-script entry point directly:
   the window opened and `GET /health` returned `200`.
2. **Not yet done:** a real single-file build via PyInstaller
   (`--onefile --windowed --add-data "models;models"`), bundling the YuNet and
   SFace models so a user never runs a `prepare_*.ps1` script themselves.
3. **Not yet done:** code signing. An unsigned `.exe` triggers Windows
   SmartScreen warnings that will make a downloaded release look untrustworthy
   to a non-technical user; this needs a certificate before wide distribution.
4. **Not yet done:** attaching the built executable to a tagged release so a
   user's entire installation step is "download this one file from the
   Releases page and run it."

## 4. CI/CD

**Current state:** `.gitlab-ci.yml` exists and runs `compileall` and the unit
test suite on GitLab. This keeps working as long as the repository stays on
GitLab and needs no change for that host.

**When the GitHub move happens** (not now, per the user's decision), add
`.github/workflows/ci.yml` mirroring the same two jobs
(`python -m compileall`, `python -m unittest discover`) so pull requests on
GitHub are checked the same way. The two CI configs can coexist during a
mirrored/dual-remote period; retire `.gitlab-ci.yml` only when GitLab stops
being a push target.

**Release automation** (GitHub-specific, for later): a workflow triggered on
version tags (`v*`) that runs PyInstaller and uploads the resulting executable
as a release asset automatically, so a maintainer never manually builds and
uploads a binary. This depends on the PyInstaller step in section 3 being
finished first.

## 5. Versioning and tags

A prior check of this repository found `release/v0.1.0` and `release/v0.1.1`
both pointing at the same commit, and no git tags exist at all. Before the
first public release:

- Decide the actual version for what ships (`pyproject.toml` currently
  declares `0.1.0`, matching the FastAPI app's existing `version="0.1.0"`
  string — confirm this is the intended first public version rather than
  inheriting it by default).
- Create a real annotated git tag for that version (`git tag -a v0.1.0`) once
  the commit it should point to is settled — tags, not branch names, are what
  a Releases page and PyInstaller automation key off of.
- Only after a tag exists does a `CHANGELOG.md` become traceable to real
  history instead of restating branch names that do not correspond to
  distinct commits.

## 6. Suggested order of work

1. Close the remaining license-verification items in section 1.
2. Add the repository-hygiene files in section 2.
3. Finish the PyInstaller build and, if pursued, code signing from section 3.
4. Decide and tag the first real version (section 5).
5. Only then make the repository public and, per the user's separate
   decision, mirror or move it to GitHub and add the GitHub-specific CI/release
   automation in section 4.

Publishing before step 1 is closed means distributing a model file whose
license was never actually checked, which is the one item on this list that
cannot be fixed retroactively once the release is out.
