# meowDFer

[![License: GPL v3](https://img.shields.io/badge/License-GPLv3-blue.svg)](https://www.gnu.org/licenses/gpl-3.0)
[![Python 3.10+](https://img.shields.io/badge/python-3.10%2B-blue.svg)](https://www.python.org/downloads/)
[![Docker](https://img.shields.io/badge/docker-supported-blue.svg)](https://www.docker.com/)

A CLI tool for processing image collections and converting compressed archives into structured, organized PDF chapters and volumes.

---

## Features

- **Multi-Format Archive Extraction:** Supports `.zip`, `.cbz`, `.rar`, `.cbr`, `.tar`, `.tar.gz`, `.tar.bz2`, `.tar.xz`, and `.tgz`.
- **Pipeline Workflows:** Run complete batch chains seamlessly (`Extract` -> `Convert` -> `Merge`).
- **Transactional File Safety:** Results are processed in temporary staging zones and moved to the final destination directory only upon success.
- **Fault-Tolerant Processing (`--skip`):** Automatically logs corrupted archives or broken folders and skips to the next item instead of aborting the entire batch.
- **Automatic Volume Intervals:** Looks a manga up on the [MangaDex API](https://api.mangadex.org/docs/) and generates its volume interval file (`vols.txt`).
- **Cross-Platform:** Runs natively on Linux, macOS, and Windows or via an isolated Docker container environment.

---

## Prerequisites

### Docker install (recommended)
- [Docker Desktop](https://www.docker.com/products/docker-desktop/) (Windows/macOS) or the Docker Engine (Linux), **running**
- Permission to talk to the Docker daemon (`docker info` succeeds)

### Native Python install
- **Python** 3.10 or newer
- System archive tools used by `patool` (e.g. `p7zip-full` / `7z`, `unzip`, `unrar`, `tar`)

---

## Installation

### Option A: Docker (Recommended)

Docker ships all extraction backends inside the image, so you do not need Python or archive tools on the host. The install scripts build `meowdfer:latest` and register a `meowdfer` launcher that mounts your home directory and current working directory into the container.

1. **Clone the repository** (or unpack a [GitHub Release](https://github.com/v1nc3t/meowDFer/releases) setup zip):
   ```bash
   git clone https://github.com/v1nc3t/meowDFer.git
   cd meowDFer
   ```

2. **Run the setup script for your OS:**

   * **Linux / macOS:**
     ```bash
     chmod +x install.sh
     ./install.sh
     ```
     Builds the image and installs a launcher at `/usr/local/bin/meowdfer` (may prompt for `sudo`).

   * **Windows (PowerShell):**
     ```powershell
     powershell -ExecutionPolicy Bypass -File .\install.ps1
     ```
     Builds the image and adds the project folder to your User `PATH` (uses `meowdfer.bat`). **Restart the terminal** afterward.

3. **Verify:**
   ```bash
   meowdfer --help
   ```

#### Video demo installation with docker

![Docker Install](./assets/linux_docker_install.gif)

---

### Option B: Native Python Installation

1. **Clone the repository:**
   ```bash
   git clone https://github.com/v1nc3t/meowDFer.git
   cd meowDFer
   ```

2. **Create and activate a virtual environment:**

   * **Linux / macOS:**
     ```bash
     python3 -m venv .venv
     source .venv/bin/activate
     ```

   * **Windows (PowerShell):**
     ```powershell
     python -m venv .venv
     .\.venv\Scripts\Activate.ps1
     ```

   * **Windows (Command Prompt):**
     ```cmd
     python -m venv .venv
     .\.venv\Scripts\activate.bat
     ```

3. **Install the package:**
   ```bash
   pip install .
   ```

4. **Verify the CLI:**
   ```bash
   meowdfer --help
   # equivalent:
   python -m meowdfer --help
   ```

---

## Usage

After either install path, invoke the same CLI:

```bash
meowdfer (-e SRC DEST | -c SRC DEST | -m SRC DEST | -cm SRC DEST | -a SRC DEST | -i TITLE DEST) [OPTIONS]
```

Relative paths are resolved from your current working directory. With the Docker launcher, absolute paths under your home directory also work.

#### Video demo usage

![Usage Pipeline](./assets/usage_pipeline.gif)

---

### Commands & Action Flags

| Action Flag | Parameters | Description |
|---|---|---|
| `-e`, `--extract` | `SRC DEST` | Unpack all supported archive files from `SRC` into `DEST`. |
| `-c`, `--convert` | `SRC DEST` | Convert image directories into chapter PDFs (requires `--type`). |
| `-m`, `--merge` | `SRC DEST` | Merge chapter PDFs into volumes (requires `--file`). |
| `-cm`, `--convert-merge` | `SRC DEST` | Pipeline: Convert image directories and merge them into volumes. |
| `-a`, `--all` | `SRC DEST` | Full Pipeline: Extract archives -> Convert to PDFs -> Merge into volumes. |
| `-i`, `--intervals` | `TITLE DEST` | Look up a manga title (or MangaDex URL) and write its volume interval file to `DEST`. `-sc`/`--scrape` still work as aliases, but no longer accept Wikipedia or Fandom URLs. |

### Data & Modifier Flags

| Modifier Flag | Arguments | Description |
|---|---|---|
| `-t`, `--type` | `chapter` \| `volume` | Specify input folder structure mode (Required for `--convert`, `--convert-merge`, `--all`). |
| `-f`, `--file` | `FILE` | Path to text file containing chapter interval cutoffs for volumes. |
| `-n`, `--name` | `NAME` | Override base output filename prefix. |
| `-s`, `--skip` | *None* | Enable fault tolerance: log errors and skip failing files instead of aborting. |
| `-v`, `--verbose` | *None* | Add manga details and per-volume chapter ranges to the `--intervals` output. |

### Command-Specific Flags

| Command | Required Flags | Optional Flags |
|---|---|---|
| `-e`, `--extract` | none | `-s`, `--skip` |
| `-c`, `--convert` | `-t`, `--type` | `-n`, `--name`; `-s`, `--skip` |
| `-m`, `--merge` | `-f`, `--file` | `-n`, `--name`; `-s`, `--skip` |
| `-cm`, `--convert-merge` | `-t`, `--type`; `-f`, `--file` | `-n`, `--name`; `-s`, `--skip` |
| `-a`, `--all` | `-t`, `--type`; `-f`, `--file` | `-n`, `--name`; `-s`, `--skip` |
| `-i`, `--intervals` | none | `-v`, `--verbose` |

---

## Examples

### 1. Extract Archives
Extract supported archive files into structured folders:
```bash
meowdfer -e ./downloads/zips ./extracted_folders --skip
```

### 2. Convert Image Directories to Chapter PDFs
Convert folders containing images into individual chapter PDFs:
```bash
meowdfer -c ./extracted_folders ./chapter_pdfs --type chapter
```

Expected folder conventions:
* **Volumes:** `v001`, `volume 1`, `vol 1`
* **Chapters:** `c 1`, `ch 1`, `chapter 1`, `001`
* **Pages:** `1.jpg`, `13.png`, `21.jpeg`

### 3. Fetch Volume Intervals
Look up a manga by title to output a `vols.txt` mapping file:
```bash
meowdfer -i "Death Note" ./vols.txt
```

The file lists the last chapter of each volume, starting at volume 1:
```txt
7, 16, 25, 34, 43, 52, 61, 70, 79, 88, 97, 108
```

- If the wrong manga is matched, pass its MangaDex URL instead of the title.
- With `-v`, manga details and chapter ranges are added as `#` lines. `--file` ignores them, so the file still works for merging.
- MangaDex data is submitted by users. Read any warnings printed: they name the volumes to check by hand.

### 4. Merge Chapter PDFs into Volume PDFs
Merge chapter PDFs using the interval mapping file:
```bash
meowdfer -m ./chapter_pdfs ./volume_pdfs --file ./vols.txt
```

### 5. Execute Full Pipeline
Run extraction, image-to-PDF conversion, and volume merging in one continuous run:
```bash
meowdfer -a ./zips_dir ./final_volumes --type volume --file ./vols.txt --skip
```

---

## Manual Docker Execution (Without Installation Scripts)

Build the image once:

```bash
docker build -t meowdfer:latest .
```

### Linux / macOS
```bash
docker run --rm -it \
    --user "$(id -u):$(id -g)" \
    -e HOME=/tmp \
    -v "$HOME:$HOME" \
    -v "$(pwd):$(pwd)" \
    -w "$(pwd)" \
    meowdfer:latest -a ./zips_dir ./final_volumes -t volume -f ./vols.txt
```

### Windows (Command Prompt / PowerShell)
```cmd
docker run --rm -it ^
    -e HOME=/tmp ^
    -v "%USERPROFILE%:%USERPROFILE%" ^
    -v "%CD%:%CD%" ^
    -w "%CD%" ^
    meowdfer:latest -a .\zips_dir .\final_volumes -t volume -f .\vols.txt
```

### Docker Compose

Mounts the current directory into the container at `/data` and runs `meowdfer` there:

```bash
# Linux / macOS: keep output files owned by you
export UID="$(id -u)" GID="$(id -g)"

docker compose run --rm meowdfer --help
docker compose run --rm meowdfer -e ./zips_dir ./out
docker compose run --rm meowdfer -a ./zips_dir ./final_volumes -t volume -f ./vols.txt
```

---

## Running Tests

```bash
pip install -e ".[dev]"
pytest tests/ -v
```

---

## CI/CD

### Continuous Integration

GitHub Actions runs tests on:
- All pull requests
- Pushes to `main` or `master`

Workflow: `.github/workflows/ci.yml`

### Creating a Release

Pushing a `v*` tag runs `.github/workflows/release.yml`. It runs tests, builds `meowDFer-v<version>-setup.zip`, and publishes a GitHub Release with auto-generated notes.

```bash
git tag v1.0.1
git push origin v1.0.1
```

Or run manually: **Actions → Release → Run workflow**, then enter an existing tag.

---

## License

Distributed under the terms of the **GNU General Public License v3**. See `LICENSE` for more information.