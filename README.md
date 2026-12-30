<p align="center">
  <a href="https://github.com/hasrhitshrivastava/OutSide">
    <img src="https://raw.githubusercontent.com/hasrhitshrivastava/OutSide/747bc27f2cd7bf002a21074d4645ed141fdf955a/.github/assets/outside.svg" width="92" alt="OutSide" />
  </a>
</p>
<p align="center"><strong>OutSide</strong> is a computer vision engine that turns ordinary football footage into tracked replays and detailed tactical reports, revealing the player movements, passing patterns, and team dynamics behind the game.</p>
<p align="center">
  <a href="https://github.com/hasrhitshrivastava/OutSide/blob/main/LICENSE"><img alt="AGPL-3.0-only license" src="https://img.shields.io/badge/license-AGPL--3.0-0E54C6?style=flat-square" /></a>
  <a href="https://github.com/hasrhitshrivastava/OutSide/blob/main/package.json"><img alt="Node.js 22 or newer" src="https://img.shields.io/badge/Node.js-22%2B-0E54C6?style=flat-square" /></a>
  <a href="#installation"><img alt="macOS and Linux" src="https://img.shields.io/badge/platform-macOS%20%7C%20Linux-0E54C6?style=flat-square" /></a>
  <a href="#how-outside-uses-virtax"><img alt="Virtax runtime" src="https://img.shields.io/badge/runtime-Virtax-0E54C6?style=flat-square" /></a>
  <a href="https://github.com/hasrhitshrivastava/OutSide/blob/main/requirements.txt"><img alt="Python 3.13" src="https://img.shields.io/badge/Python-3.13-0E54C6?style=flat-square" /></a>
  <a href="https://www.npmjs.com/package/@harshitshrivastv/outside-cli"><img alt="OutSide CLI on npm" src="https://img.shields.io/npm/v/@harshitshrivastv/outside-cli?style=flat-square&amp;color=0E54C6" /></a>
</p>
<p align="center">
  <a href="#installation">Installation</a> ·
  <a href="#first-run">First run</a> ·
  <a href="#match-analysis">Match analysis</a> ·
  <a href="#how-outside-uses-virtax">How OutSide uses Virtax</a> ·
  <a href="#run-on-virtax">Run on Virtax</a>
</p>

[![OutSide analyses a reviewed football clip on Virtax and verifies all 25 output files in the terminal](https://raw.githubusercontent.com/hasrhitshrivastava/OutSide/747bc27f2cd7bf002a21074d4645ed141fdf955a/.github/assets/outside-terminal.webp)](https://github.com/hasrhitshrivastava/OutSide/raw/747bc27f2cd7bf002a21074d4645ed141fdf955a/.github/assets/outside-terminal.mp4)

<p align="center">
  <a href="https://github.com/hasrhitshrivastava/OutSide/raw/747bc27f2cd7bf002a21074d4645ed141fdf955a/.github/assets/outside-terminal.mp4">Watch the 30-second demo with sound</a><br />
  <a href="https://www.npmjs.com/package/@harshitshrivastv/outside-cli">https://www.npmjs.com/package/@harshitshrivastv/outside-cli</a>
</p>
<p align="center">Built for the <a href="https://virtax.dev/hackathon/"><strong>Virtax Holiday Hackathon</strong></a></p>

---

### Installation

Install [Node.js](https://nodejs.org/) 22 or later, npm and [uv](https://docs.astral.sh/uv/) on macOS or Linux. OutSide uses uv to set up Python 3.13. To export a replay, install [FFmpeg](https://ffmpeg.org/download.html) with libx264 and AAC support.

Install [OutSide from npm](https://www.npmjs.com/package/@harshitshrivastv/outside-cli).

```sh
npm install --global @harshitshrivastv/outside-cli
outside --version
```

<details>
<summary>Build and install from source</summary>

```sh
git clone https://github.com/hasrhitshrivastava/OutSide.git
cd OutSide
npm ci
npm install --global "$(npm pack --silent)"
outside --version
cd ..
```

To run from the checkout, use `node bin/outside.mjs` in place of `outside` after `npm ci`.

</details>

OutSide reads the video and renders the replay on your computer. By default, it runs the match calculations in a fresh [Virtax](https://virtax.dev/) machine. The [first run](#first-run) uses `--local` to try the same Python worker without a server or API key. To run the demo on a cluster, go to [Run on Virtax](#run-on-virtax).

### First run

Start with Argentina’s second goal in the 2022 World Cup final. The sample includes reviewed player tracks, ball positions and pitch landmarks. On the first run, OutSide downloads the matching [StatsBomb Open Data](https://github.com/statsbomb/open-data) and caches it. You can follow the play without downloading the broadcast or the detection models.

```sh
outside setup --lite
outside sample --local --out sample
outside verify sample
```

Expect `Verified    24 files · SHA-256 · local`. The sample produces 23 data files and a 32-page PDF. A marked replay requires the original video.

Open `sample/report.pdf` and turn to **page 3**.

> After Alexis Mac Allister passes to Messi, how does he get the ball back in time to set up Di María?

Follow number 20. He keeps running while Messi plays the ball to Álvarez. Álvarez finds Mac Allister beyond the defence, and Mac Allister squares it to Di María. Five passes take Argentina from the recovery to the shot in 9.76 seconds.

**Page 4** shows which frames support the replay. **Page 9** compares how the two teams pressed. Use the index on page 2 to jump to a player map, then check the underlying passes in `sample/data/passes.csv`.

### Match analysis

For your own footage, run the full setup once. It downloads three models and checks their file hashes. Start with a wide view of the pitch in a constant-frame-rate MP4 with even dimensions. Choose a new output folder for each run.

```sh
outside setup
outside analyze match.mp4 --local --out training
outside verify training
```

- **Players** get thin white or blue outlines. The tabs show reviewed shirt numbers where available. Numbers from 101 upwards identify temporary tracks. A camera cut can give the same player a new track.
- **The ball** has a green ring and a short trail. OutSide fills short gaps and stops the trail at camera cuts. Open `data/ball.csv` to see which positions came from the model, a review or interpolation.
- **Pitch landmarks** let OutSide estimate where each player’s feet meet the pitch. It checks the fit against landmarks held out of the calculation and skips unreliable views.
- **Match events** add passing networks, pressing, turnovers, player maps and team shape. Video alone gives you tracking coverage, visible spacing and possible passes or changes of possession to review.

In the demo, OutSide marks the ball in 780 of 1,200 frames. That includes 280 detections, 46 reviewed positions and 454 interpolated positions. The 1,263 pass attempts come from the full match event feed.

<details>
<summary>Use an event feed with your footage</summary>

Match the recording to the correct game, period and start time. This example starts at 34:44 in the first half of Argentina v France. It runs the detectors on your copy of the play.

```sh
outside analyze passage.mp4 --local --statsbomb 3869685 --period 1 --start 2084 --out analysis
```

For your own feed, replace `--statsbomb 3869685` with `--events DIR`. Supply `events.json`, `lineups.json` and, if available, `three-sixty.json` in StatsBomb format. The 360 snapshots support estimates of defensive lines and line breaks.

Use match-clock seconds for `--start`. The second half begins at `--period 2 --start 2700`. Check the alignment after replays or edits. For a single period, add `--attack-right A` or `--attack-right B` once you have checked the direction of play.

</details>

### How OutSide uses Virtax

A coach can review two clubs’ matches on the same server. Both jobs start with the same analysis code, and each gets its own machine and writable disk. OutSide uses the [Virtax TypeScript SDK](https://docs.virtax.dev/reference/typescript-sdk) to manage that lifecycle from the CLI.

**Prepare once.** `outside prepare` boots Python 3.13 on Alpine Linux with one vCPU, 512 MiB of memory and no network interface. OutSide copies in the [analysis worker](https://github.com/hasrhitshrivastava/OutSide/blob/main/outside/worker.py), waits for it to signal readiness and captures a [Virtax point](https://docs.virtax.dev/concepts/points). The terminal says `Python ready · no match data` because the snapshot is taken before the first match arrives. OutSide then removes the setup machine and its boot disk.

**Start a match.** `outside analyze` and `outside sample` check the worker version, copy the point’s boot disk and boot a new machine from that copy. OutSide refuses to run if the guest has a network interface or contains an earlier request. A second match starts from the clean point again.

**Send the observations.** For new footage, the player, ball and pitch models run on your computer. The reviewed demo reuses saved detections and pitch landmarks. OutSide uses the Virtax filesystem API to write tracks, camera projections, review edits and optional event records into the guest. The footage stays on your computer. The guest never receives your API key. The worker applies corrections, calculates positions and team shape, and builds the match tables.

**Check the result.** OutSide compares the returned archive with the SHA-256 digest calculated inside the guest. It checks that the receipt belongs to this request and verifies each table before rendering the PDF and replay locally. The [Virtax runtime](https://github.com/hasrhitshrivastava/OutSide/blob/main/runtime/virtax.mjs) removes the job machine and its private boot disk on success or failure. The point stays available until you retire it.

In the recorded run, OutSide sent **1.75 MiB** of observations and events. The private machine started in **10.254 seconds**. After the job, `outside status` showed zero OutSide machines, zero labelled disks and one reusable point. The 30-second demo condenses a 75-second run and abbreviates the resource IDs.

| In OutSide | What you can inspect |
| --- | --- |
| `outside status` | Active OutSide machines, labelled disks and the saved point ID |
| `runtime.json` | Execution engine, point, machine, worker build, boot time and network device count for a Virtax run |
| `receipt.json` | Input fingerprint and checksums for the tables, report and replay |
| `outside verify DIR` | Whether the saved files still match the receipt |

### Run on Virtax

Run OutSide on the computer that holds the footage. The Linux server hosts Virtax. If you already have a cluster, skip to [Connect OutSide](#2-connect-outside).

#### 1. Set up one server

Follow [Try Virtax on one server](https://docs.virtax.dev/setup/install/one-server) for the full requirements and OS-specific instructions. One host runs the control plane, worker and ingress. It is a convenient demo setup with a single copy of each disk.

**On the Linux server**, check the running kernel, hardware virtualization, memory and network interface.

```sh
uname -m
uname -r
ls -l /dev/kvm
free -h
ip -br -4 addr
ip route get 1.1.1.1
```

Use a supported x86-64 or arm64 distribution with systemd, glibc 2.34 or newer, Linux 6.17 or newer, and KVM. Allow at least 2 GiB of RAM, preferably 4 GiB or more, and space for the storage pool (64 GiB by default). The SSH account needs passwordless sudo. A hosted VM needs nested virtualization or a bare-metal host.

**On your laptop**, keep the installer and its state in a private directory outside the project. These commands follow the guide for Apple silicon Macs and Linux.

```sh
mkdir -p ~/virtax-one
cd ~/virtax-one
curl -fsSL https://storage.googleapis.com/virtax-releases/install-virtax-install.sh | sh
./virtax-install init --example single-node
```

Edit the generated `cluster.toml`. The addresses below are examples. Substitute your server’s values and keep the other generated settings.

| Setting | Example | Where to find it |
| --- | --- | --- |
| `[cluster]` → `ssh` | `"ubuntu@203.0.113.10"` | Your SSH destination |
| `[cluster]` → `at` | `"203.0.113.10"` | Server IPv4 address from `ip -br -4 addr` |
| Both `[[cluster.ranges]]` → `blocks` | `["203.0.113.10/32"]` | The same address as a single-host range |
| `[[ingress]]` → `addresses` | `["203.0.113.10"]` | The same server address |
| `[cluster.worker]` → `outside` | `"enp1s0"` | Interface after `dev` in the route output |

Check the configuration first. The dry run checks the file only. The second command connects over SSH, checks the host and installs Virtax.

```sh
./virtax-install up cluster.toml --dry-run
./virtax-install up cluster.toml
```

Save the **control API for callers** address printed by the installer. Keep `~/virtax-one/.virtax-state/` private and backed up. It holds the operator key and the state needed for future updates. OutSide uses the TypeScript SDK directly, so you can skip the guide’s example web server and public port.

#### 2. Connect OutSide

In **terminal 1 on your laptop**, open an SSH tunnel and leave it running. Replace the example IP with the control API address and the last argument with your SSH destination. The default API on port 7400 runs without TLS, so keep it private. Port 7480 serves the web console.

```sh
ssh -NT -o ExitOnForwardFailure=yes -L 127.0.0.1:7400:203.0.113.10:7400 ubuntu@203.0.113.10
```

In **terminal 2 on your laptop**, open your match folder after [installing OutSide](#installation). Skip `setup --lite` if you already completed the first run. For an existing cluster, substitute your key file. If you have a TLS endpoint, skip the tunnel and replace `127.0.0.1` with the HTTPS URL, for example `https://cluster.example.org`.

```sh
outside setup --lite
outside login --endpoint 127.0.0.1 --key-file "$HOME/virtax-one/.virtax-state/api-key"
outside status
outside prepare
```

`login` lists the cluster nodes to check access. It saves the endpoint and the **path** to the key in `~/.config/outside/session.json`.

The demo skips login because the shell already has `VIRTAX_API` and `VIRTAX_API_KEY`. If you exported variables for the guide’s `vx` commands, use `VIRTAX_API=127.0.0.1` with the tunnel. A saved endpoint takes precedence over `VIRTAX_API`. An exported `VIRTAX_API_KEY` takes precedence over the key file.

The first `prepare` can take a few minutes while Virtax imports Python. **Python ready · no match data** means the clean snapshot is ready. The next command supplies the match.

#### 3. Run a match

**Without the broadcast**, run the reviewed analysis on Virtax. This is the fastest way to check the integration. It uses the included observations and fetches the match events on first use.

```sh
outside sample --out isolated-sample
outside verify isolated-sample
outside status
```

Expect **24 verified files** and the runtime `virtax`. Open `isolated-sample/report.pdf` and check `isolated-sample/runtime.json` for the machine ID, point, boot time and network device count.

**With the exact demo clip**, put the original 40-second Argentina–France excerpt in the current directory as `match.mp4`. The repository and npm package exclude broadcast footage. OutSide checks the file against the [reviewed SHA-256](https://github.com/hasrhitshrivastava/OutSide/blob/main/examples/final-review.json) before using cached observations. A re-encoded clip has a different fingerprint.

```sh
outside analyze match.mp4 --example --out final
outside verify final
outside focus match.mp4 --from final --player A32 --out run.mp4
```

Expect **25 verified files** in `final/` — 23 data files, `report.pdf` and `marked.mp4`. The last command creates a separate offline replay, `run.mp4`, following Mac Allister (track `A32`, shirt 20). To reproduce the clip without a cluster, add `--local` to the `analyze` command.

**With your own video**, run `outside setup` once to download the models, then `outside analyze match.mp4 --out my-match`. Omit `--example` so the detectors run on your footage. See [Match analysis](#match-analysis) to add an event feed. Choose a new output path each time.

#### 4. Release the point

After each job, `outside status` should show zero OutSide machines and zero labelled disks on an otherwise idle cluster. Keep the point for another match or retire it before signing out.

```sh
outside retire
outside status
outside logout
```

Check for `Point       none`, then close the SSH tunnel with Ctrl+C in terminal 1. `logout` removes the local session. If you exported credentials for this run, clear them with `unset VIRTAX_API VIRTAX_API_KEY`. The server stays up and a rented host may still incur charges. Stop it separately when you are finished.

If a run is interrupted, check `outside status` and the cluster console for leftover resources. After a worker update, run `outside retire` and `outside prepare` to capture the new code.

### Review the match

Open `training/marked.mp4` beside `training/report.pdf`. To follow a single player, take a track ID from the first column of `training/data/tracks.csv`. Replace `TRACK_ID` with that value.

```sh
outside focus match.mp4 --from training --player TRACK_ID --out player.mp4
```

The focus replay uses the original video and saved tracks. It works offline, even after you retire the Virtax point. For a temporary number on screen, subtract 100 to find the corresponding one-based data row in `tracks.csv`.

### Documentation

[Methods and limitations](https://github.com/hasrhitshrivastava/OutSide/blob/main/METHODS.md) · [Virtax runtime](https://github.com/hasrhitshrivastava/OutSide/blob/main/runtime/virtax.mjs) · [Analysis worker](https://github.com/hasrhitshrivastava/OutSide/blob/main/outside/worker.py) · [Example checks](https://github.com/hasrhitshrivastava/OutSide/blob/main/tools/check_example.py) · [License](https://github.com/hasrhitshrivastava/OutSide/blob/main/LICENSE)

To contribute, run `npm ci` and `npm test` from the repository. After `outside setup --lite`, run `PATH="$HOME/.config/outside/env/bin:$PATH" npm run test:vision` to check tracking, calibration and the replay overlays.

Run `npm run test:demo` with Python 3 to rebuild the local sample, verify the receipt and compare the match tables against StatsBomb. With the exact clip and FFmpeg (including ffprobe), `npm run test:demo -- /path/to/match.mp4` also checks both 40-second replays. Both checks use temporary folders and run without Virtax.

<details>
<summary>What we built during the hackathon</summary>

We built the CLI, Virtax point and job lifecycle, observation and receipt formats, player association, kit assignment, camera checks, review tools, match analytics, replay overlays, PDF layouts, tests and demo for the [Virtax Holiday Hackathon](https://virtax.dev/hackathon/).

The detectors use pretrained [Roboflow Sports](https://github.com/roboflow/sports/tree/main/examples/soccer) models through [Ultralytics](https://github.com/ultralytics/ultralytics). [StatsBomb Open Data](https://github.com/statsbomb/open-data) supplies the events, lineups and 360 snapshots for match 3869685. The reviewed play comes from [FIFA’s recording of Argentina v France](https://www.youtube.com/watch?v=RgqKdplLIk4&t=2180s).

OutSide’s source is licensed under AGPL-3.0-only. [Manrope](https://github.com/hasrhitshrivastava/OutSide/blob/main/assets/Manrope-OFL.txt) and [Liberation Serif](https://github.com/hasrhitshrivastava/OutSide/blob/main/assets/LiberationSerif-OFL.txt) include their font licenses. The models, data, logos and broadcast footage have their own terms.

</details>
