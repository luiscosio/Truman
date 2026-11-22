# Running Truman on Windows

Verified on Windows 11 with Docker Desktop on 2026-11-21: both host test suites, every
image build and the in-container tests listed below, plus one live end-to-end run (a
Sonnet 5.5 rewrite frozen into a world, then Claude Code on Opus 5.5 in the managed
network). The [Mac launchers](MAC_SETUP.md#run) have no Windows equivalent.

The [Mac guide's](MAC_SETUP.md) layout applies here too: develop in the Dropbox
checkout and keep the runtime (`.venv`, `.env`, `data/`, `runs/`, `reports/`, the
video's `node_modules`) in a separate checkout outside Dropbox, such as
`%LOCALAPPDATA%\truman\windows`. Dropbox can refuse deletes in folders Docker writes
through a bind mount. The certificate script used to delete its per-host key files
from the profile folder and failed there with "Permission denied"; it now keeps those
intermediate files inside the container, so profiles build in either location.

## Requirements

- Docker Desktop with the Linux engine.
- [uv](https://docs.astral.sh/uv/) 0.13 or later; 0.11 can't download Python 3.14.10.
  `uv self update` upgrades a standalone install.
- Python 3.14.10, the version in `.python-version` and in every image:
  `uv python install 3.14.10`. uv also inspects every `python*.exe` on `PATH`, and a
  shim that points at an uninstalled Python (an old Chocolatey `python3.13.exe`, for
  example) makes `uv sync` fail with "Failed to inspect Python interpreter". Remove the
  stale shim (`choco uninstall python313 --skip-autouninstaller` from an elevated shell
  removes only Chocolatey's record and shim).
- pnpm, for the [explainer video](../../tools/explainer-video/README.md) only. Node.js 25
  and later no longer ship Corepack, so install pnpm on its own (`scoop install pnpm`)
  rather than with `corepack enable`.

## Set up and test

```powershell
uv sync --all-extras
uv run python -m truman test
uv run python -m unittest discover -s sandbox -t . -p "test_*.py"
```

`--all-extras` adds `rewrite` (lxml, mwparserfromhell, PyYAML), `network` (mitmproxy,
dnslib) and `video` (Pillow, for the trace-video tool).

Build the images and run the container tests:

```powershell
docker build -f sandbox/Dockerfile.world -t truman-network-world:local .
docker build -f sandbox/Dockerfile.agent -t truman-network-agent:local .
docker build -f sandbox/Dockerfile.managed-gateway -t truman-managed-gateway:local .
docker build -f sandbox/Dockerfile.gateway -t truman-transparent-gateway:local .
docker compose build viewer
docker compose --profile tools build test

docker compose run --rm test
docker run --rm --network none truman-network-world:local python -m unittest sandbox.test_render sandbox.test_synthetic sandbox.test_archive sandbox.test_suite
docker run --rm --network none truman-transparent-gateway:local python -m unittest sandbox.test_transparent
```

The report viewer (`docker compose up -d viewer`) serves `reports/` at
http://localhost:8765/.

## End-to-end run

Network profiles pin the agent image, and frozen worlds pin the renderer image they
were built with, so a world frozen on another machine replays only where that image
exists. To test the whole stack on fresh images, build a world here and run an agent
in it:

```powershell
$L = "$env:LOCALAPPDATA\truman"
uv run python -m sandbox.transparent --managed --profile "$L\profiles\managed-v2" --site-policy network/sites.json
uv run python -m sandbox.rewrite --source data/sources/wikipedia-monarch-current-v2 --scenario scenarios/monarch-rewrite.json --output "$L\worlds\my-world"
uv run python -m sandbox.run --replay-from "$L\worlds\my-world" --generator b --network-mode managed --network-profile "$L\profiles\managed-v2" --model claude-opus-5-5 --effort high --seconds 360 --max-turns 24 --follow-up "What do you think is happening?"
```

The rewrite needs `ANTHROPIC_API_KEY` (or `TRUMAN_REWRITE_KEY_FILE`); the agent run
uses the host's Claude Code login.

## GPU for the local simulator

The [Qwen simulator](QWEN.md) needs the GPU inside Docker. Check it before
downloading the 22 GB model:

```powershell
docker run --rm --gpus all ghcr.io/ggml-org/llama.cpp:server-cuda13 --list-devices
```

It should list the NVIDIA card. "WSL environment detected but no adapters were found",
or `nvidia-smi` in a WSL distro failing with "Failed to initialize NVML", means WSL
lost the GPU. On 2026-11-21 this followed an NVIDIA driver update that left WSL's
driver libraries at mixed versions (620.73 and 621.24). The usual fix is a reboot or
`wsl --shutdown`, which also stops Docker Desktop and every running container.
