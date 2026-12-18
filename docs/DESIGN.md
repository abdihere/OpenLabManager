# OpenLabManager — Design

Design of 27 November 2026, updated to December 2026. In this document **Study** is what is now called **Project**. The tracker is now **OpenLabVision** and the device program **Trita**; each has its own repository and design notes.

## Purpose and scope

One program that keeps every animal's record and runs the experiments that generate its data, so each data file is linked to the subject, protocol and researcher automatically.

**In scope**

- Records: researchers, ethics protocols, studies, groups, subjects, housing, procedures, health logs
- Behaviour: live camera capture and analysis for Y-maze, open field, home cage, and new tests added as plugins
- Electrophysiology: control of the lab's USB serial recording/stimulation device (replacing the MATLAB code), live display, storage
- Analysis: batch pipelines whose results are stored against the session they came from
- Export: NWB files, CSV tables for statistics

**Out of scope for v1**

- Spike sorting and advanced ephys analysis (use SpikeInterface on exported NWB)
- Training pose-estimation models inside the program (train in DeepLabCut/SLEAP, then load the model)
- Ordering, inventory, billing

**Users**

| Role | Does |
|---|---|
| Admin / PI | Manages users, protocols, devices; approves studies |
| Researcher | Creates studies, runs sessions, records procedures |
| Technician / animal care | Housing, weights, health checks |
| Viewer | Reads data and results only |

## Architecture

```mermaid
flowchart TB
    UI["Desktop UI<br/>records, session runner, live display<br/>stimulation panel, emergency stop"]
    CORE["Core API (FastAPI)<br/>rules, protocol checks, permissions<br/>audit log, analysis job queue"]
    DB[("PostgreSQL<br/>records, sessions<br/>results, audit log")]
    AN["Analysis workers<br/>tracking, metrics, NWB export"]
    CAMP["Camera process<br/>capture, encode, frame timestamps"]
    EPHP["Ephys process (Trita)<br/>serial driver, stim limits"]
    CAM["Cameras<br/>USB, IR option"]
    DEV["Rec/stim device<br/>Trita BioDAC ES1782"]
    ST[("File storage (disk or NAS)<br/>video + timestamps, raw ephys, NWB, pose tracks")]
    UI <--> CORE
    CORE <--> DB
    CORE --> AN
    AN <--> ST
    CORE -- commands --> CAMP
    CAMP -- live data --> UI
    CAM --> CAMP
    DEV <-->|data, stim| EPHP
    CAMP --> ST
    EPHP --> ST
    CAM -. sync .- DEV
```

Each device records in its own process (one process per device), so a UI freeze never costs a frame or a sample.

The core sends start/stop and stimulation commands; each acquisition process streams live data to the UI over ZeroMQ and writes its raw files itself, so a UI freeze never costs a frame or a sample.

## Packages

The suite is three Python packages, each in its own repository (OpenLabManager, OpenLabVision, Trita). Each installs and runs on its own; OpenLabManager loads the other two as modules when they are installed.

| Package | Used alone as | Inside OpenLabManager | Main dependencies |
|---|---|---|---|
| OpenLabManager (core) | Records: researchers, projects (the Study entity), subjects, experiment log | The host: module loader, UI shell, database | PostgreSQL, FastAPI, PySide6 |
| OpenLabVision (EthoVision replacement) | Desktop app + command line: video and arena in, tracks and metrics out; no database needed | Behaviour module: arenas, sessions and results saved against the subject | OpenCV, NumPy, SciPy |
| Trita (device program, MATLAB port) | Python library + a small record/stimulate app for the lab's device | Electrophysiology module: acquisition process, live display, NWB export | pyserial or ftd2xx |

```
openlabmanager/   records, UI shell, module loader
openlabvision/   video tracking; own README, tests, releases and DOI (the paper cites this)
trita/           device driver: protocol, acquisition, stimulation limits
```

**Module contract.** Each module package declares an entry point in the group `openlabmanager.modules`; OpenLabManager finds installed modules at start-up. A module supplies:

- name and version
- its own database tables, with its own Alembic migrations
- UI panels and the session types it can run
- analysis pipelines it registers with the job queue

**Rules**

- Dependencies point one way: OpenLabManager imports the modules, never the reverse. The tracker must stay usable by other labs that have no OpenLabManager.
- Modules exchange plain files and data classes: the tracker reads a video + arena file and writes tracks + metrics; OpenLabManager stores and links them.
- Each package has its own version number, saved with every result it produces.
- Experiments are logged as Sessions and Procedures; a free-text Note (author, date, subject or project, attachments) covers anything else.

## Domain model

```mermaid
flowchart TB
    R[Researcher] -- PI --> S[Project]
    P[Ethics protocol] --> S
    S --> G[Group]
    G --> A[Assignment]
    SUB([Subject]) --> A
    C[Cage] --> H[Housing event]
    SUB --> H
    SUB --> PR[Procedure]
    SUB --> HR[Health record]
    SUB --> SE[Session]
    PR --> I[Implant]
    D[Device, Arena] -- uses --> SE
    SE --> REC[Recording]
    REC --> AR[Analysis run]
    AR --> RES[Result]
```

Every record and data file traces back to one subject. Arrows point from one record to its many children.

Assignment lets a subject change group or join a later study with its history kept; Implant holds the coordinates and channel map every ephys analysis needs. Researchers are also recorded as operator on each procedure and session.

## Entity reference

Every table also has `id`, `created_at`, `created_by`, `updated_at`; nothing is hard-deleted, only marked inactive.

| Entity | Key fields | Notes |
|---|---|---|
| Researcher | name, email, role, active | Login account; role sets permissions |
| Protocol | license number, title, approval date, expiry, species, max animals, allowed procedure types, severity limit | Every study and procedure must point to a valid protocol |
| Study | title, PI, protocol, start/end date, hypothesis, status (planned / running / closed) |  |
| Group | study, name, description (e.g. sham, lesion + stim), target n |  |
| Subject | lab ID, species, strain, sex, date of birth, source/vendor, arrival date, cage, status (active / excluded / ended), end date + reason | Ear tag or RFID stored here |
| Assignment | subject, group, from date, to date, reason | Lets a subject move groups or join a later study without losing history |
| Cage | room, rack, position, cage type, enrichment |  |
| Housing event | subject, cage, from, to | Cage history per animal |
| Procedure | subject, type (surgery, implant, injection, drug, handling), date/time, operator, protocol, anaesthesia, drugs + doses, notes | Type-specific details in a JSON field |
| Implant | procedure, target region, AP/ML/DV coordinates, electrode type, channel map | Needed for every ephys analysis |
| Health record | subject, date, weight (g), score, notes, operator | Weight-loss warning against baseline |
| Session | subject, test type, date/time, operator, room, devices used, parameters, status, notes | One run of one test on one animal |
| Recording | session, kind (video / ephys / stim log / sync), file path, checksum, start time, sample rate or fps, duration | Raw data files; never edited |
| Device | name, type (camera / ephys device / arena), serial number, firmware, calibration date |  |
| Arena | test type, dimensions, zone definitions (polygons), camera, calibration px→cm | Zones reused across sessions |
| Analysis run | session(s), pipeline name + version, parameters, status, output files | Same input + same version = same result |
| Result | analysis run, metric name, value, unit | Long format, so new metrics need no schema change |

## Modules

The tracker and the validation study are described in the OpenLabVision repository (`docs/DESIGN.md`).

The core knows nothing about specific tests or devices; tests and devices are plugins that register with it.

### 1. Records

- CRUD screens for every entity in the reference above
- Study dashboard: groups, subjects per group, sessions done vs planned
- Subject page: full timeline (arrival, housing, procedures, sessions, health, end)
- Checks before saving: protocol valid and not expired, procedure type allowed, animal count under limit

### 2. Behaviour testing

Each test is a plugin with the same five parts:

1. **Arena definition**: shape, size, zones (Y-maze arms A/B/C + centre; open field centre / periphery; home cage food, water, nest)
2. **Session runner**: duration, start trigger, live preview, record button
3. **Tracker**: centroid tracking (background subtraction) by default, or a DeepLabCut/SLEAP model for pose
4. **Metrics**: computed from the track and zones
5. **Report**: per-session summary + group table export

| Test | Metrics v1 |
|---|---|
| Y-maze | arm entries, spontaneous alternation %, total distance, time per arm |
| Open field | total distance (cm), mean speed, time and entries in centre, thigmotaxis %, rearing (if pose model) |
| Home cage | activity per hour, distance per hour, time in zones (nest, food, water), light/dark cycle summary |

Adding a new test (e.g. elevated plus maze, novel object) = writing one new plugin; no core changes.

### 3. Electrophysiology device

- Python driver for the USB serial device (ported from the MATLAB code)
- Configure channels, sample rate, gain; start/stop streaming
- Live multi-channel display with filters (band-pass, notch 50 Hz)
- Stimulation panel: protocols defined as parameter sets (amplitude, pulse width, frequency, train length), saved and reused
- Every stimulus pulse is logged with a timestamp into the session's stim log

### 4. Analysis pipeline

- Runs in background workers, not in the UI
- Each pipeline has a name and version; results store both, so old results stay reproducible
- Batch mode: run one pipeline over all sessions of a study or group
- Results go into the Result table and export to CSV for R / SPSS / Prism

## Hardware integration

The Trita device itself (protocol, commands, calibration, file formats) is documented in the Trita repository (`MANUAL.md`).

Each device runs in its own acquisition process, controlled by the core through a small command interface, so a UI freeze or crash never drops data.

### Common device interface

Every device driver (camera or ephys) implements the same methods, so the session runner treats them alike:

```
connect()        disconnect()
configure(settings)
start()          stop()
status()         → connected, streaming, dropped frames/packets, errors
```

### Cameras

- Library: OpenCV for USB webcams; vendor SDK (e.g. FLIR Spinnaker, Basler pylon) behind the same interface if you use machine-vision cameras
- Settings stored per device: resolution, fps, exposure, IR mode for dark-phase home cage
- Video written with a hardware-friendly codec (H.264), plus a per-frame timestamp file
- Home cage: long recordings split into 1-hour files so one failure loses at most one hour

## Time synchronization

Camera and ephys streams must share one timeline, or behaviour cannot be aligned with neural signals; this is decided now because it can affect wiring and firmware.

| Method | Precision | Needs |
|---|---|---|
| TTL from camera (frame strobe) into a digital/analog input of the ephys device | under 1 ms | Camera with strobe output; a free input channel on the device |
| Shared TTL pulse train from a small microcontroller (Arduino) into both camera GPIO and ephys input | under 1 ms | One extra Arduino; works with any cameras that have GPIO |
| An LED in the camera view driven by the ephys device, detected in video | about 1 frame (17–33 ms) | Only an LED; no camera GPIO needed |
| Host clock timestamps on both streams | 1–10 ms jitter | Nothing extra; fallback only |

Recommended: the shared TTL pulse train if the device has a free input, else the LED. Each session stores its sync file, and analysis converts all timestamps to the ephys clock.

**Current practice.** Stimulator 2 drives an LED in the camera view. Each Record press fires one flash of about 100 ms (100 × 1 ms pulses); the flash time on the ephys clock goes to Stimulator_Events.txt, and video is aligned to the flash frame using the nominal frame rate. With one flash, any error in the camera's real frame rate builds up: 0.1 % is 2.7 s by the end of a 45 min recording.

The port keeps the LED and adds:

- a flash at random intervals of 20–40 s and one at stop, so drift and dropped frames can be measured and corrected
- every flash logged from status line 3 into the session's sync file
- automatic flash detection in a video region drawn once per arena (port of ReadCameraData_*.m)
- a frame-rate correction per camera, measured from the flashes

## Data storage and file formats

Metadata lives in PostgreSQL; large files live on disk or a NAS, and the database stores their path and checksum.

| Data | Format | Where |
|---|---|---|
| Records, sessions, results | PostgreSQL tables | Database server |
| Raw video | MP4 (H.264) + timestamps CSV | `data/<study>/<subject>/<session>/` |
| Raw ephys during recording | Chunked binary (int16) | Same session folder |
| Ephys after recording | NWB (HDF5) with subject, implant and stim metadata | Same session folder |
| Pose tracks | DeepLabCut/SLEAP output (HDF5 or CSV) | Same session folder |
| Exports | CSV, NWB | On demand |

Rules:

- Raw files are read-only after the session closes; analysis writes new files, never overwrites
- Folder and file names are generated by the program from IDs, never typed by hand
- Nightly backup of the database and new raw files to a second location

Rough sizes to plan disk: 1 h of 1280×720 video at 30 fps ≈ 1–2 GB; 1 h of 8 channels at 10 kHz (the default) int16 ≈ 576 MB, at 50 kHz ≈ 2.9 GB.

## Safety, compliance and permissions

The program should make it hard to break the ethics protocol by accident and easy to show an inspector what was done to each animal.

**Stimulation safety**

- Hard limits per device (max amplitude, pulse width, frequency, charge per phase) set by the admin, checked in the driver before any command is sent
- Repeat the same limits in firmware if the firmware can be changed
- Emergency stop button in the UI that sends stop and closes the stimulation output
- An output marked as sync LED is never offered for animal stimulation, and no output fires automatically unless it is marked as sync

**Ethics compliance**

- No study, procedure or session can be saved against an expired or missing protocol
- Warning when a study approaches the protocol's animal limit
- Warning when a subject's weight drops more than a set % (e.g. 15%) below baseline
- Report per protocol: animals used, procedures done, end points, for the annual return

**Permissions and audit**

| Action | Admin | Researcher | Technician | Viewer |
|---|---|---|---|---|
| Manage users, devices, protocols | yes | no | no | no |
| Create study, groups | yes | yes | no | no |
| Record procedures, run sessions | yes | yes | no | no |
| Housing, weights, health | yes | yes | yes | no |
| View data and results | yes | yes | yes | yes |

- Audit log of every create/change: who, when, old value, new value
- Records are never deleted, only marked inactive

## Usability and reproducibility

Another lab should be able to install the suite, try it on demo data without hardware, and reproduce any published number from the shared files alone, without help from this lab.

**Install and first run**

| Who | Gets | How |
|---|---|---|
| Rig PC (Windows) | Desktop app with the behaviour and device modules | One installer per release; links to FTDI's D2XX driver instead of bundling it |
| Analysis PC (Windows, Linux) | Tracker, file readers, analysis pipelines | `pip install` or conda-forge |
| Anyone re-running a paper | The exact environment of a release | Lock file per release, plus a container image and a Nix flake |

- Single-PC mode: the database is one SQLite file and nothing runs as a server; a lab moves to PostgreSQL when several people share it
- Demo mode: a simulated device (ported from the MATLAB demo mode) and a demo dataset, so every screen works without hardware
- A start-up check lists cameras, devices, disk space and versions; one command runs the tracker benchmark and compares the result with reference numbers

**Nothing lab-specific in the code**

- Device calibration moves from Resources/Gains/*.bin into one readable file per unit, named by its USB serial number; a unit with no calibration file can record but cannot stimulate
- Arenas, zones, tests, protocol rules, stimulation limits and folder layout live in plain-text settings files with defaults
- No Windows-only paths; every stored number carries its unit
- New tests, devices and analyses are plugins, so a lab adds its own without forking

**Reproducible results**

- Every output records software name, version and commit, parameters, input checksums, operator and time, inside the file (NWB metadata or a JSON sidecar) as well as in the database
- Raw files never change; re-running an analysis with its stored version and parameters must give identical numbers, and CI tests this
- Open formats only: NWB for ephys (gains, filters, channel map, every stimulus pulse), MP4 + per-frame timestamps for video, CSV + JSON sidecar for tracks and results, NWB for sharing on DANDI
- One command exports a study as a package (data, metadata, settings, software versions) for a paper or another lab
- Legacy converter: reads Data_Original_N.bin and Description.txt into NWB (Events.txt and Stimulator_Events.txt hold only the last recording in each folder). It splits appended recordings at time resets and jumps, matched to the Start/Pause/Resume/Stop lines; rebuilds time from the sample index; marks lost-frame runs and clipped samples; takes comments from Description.txt; and takes the LED flash time from Stimulator_Events.txt where it survived

**Usable by people who did not build it**

- One guided flow per task: running a session is subject → test → arena → camera and signal check → record; IDs are picked from lists and file names are generated
- Error messages say what failed and what to do next; the interface is in English
- Docs: a 15-minute quick start on demo data, a how-to per task, a definition page per measure, the device protocol, troubleshooting
- Before each release, 3–5 lab members do real tasks while someone watches; whatever blocks them is fixed first

**Labs with other recording systems**

The live device module serves only this device, which the lab designed and built; the device package is for this lab only and is not published. Records, behaviour and analysis work for any lab, and the ephys module imports Open Ephys, Intan and other common formats through Neo/SpikeInterface readers into the same NWB pipeline.

**Open-source basics**

- Public repository with licence, README, contributing guide, issue templates, changelog, semantic versions, CITATION.cff and a Zenodo DOI per release
- CI runs the tests on Windows and Linux with the demo data and the simulated device
- Third-party installers (FTDI driver, Visual C++ redistributables) stay out of the repository; the docs link to them

## Technology stack

Python end to end, so the lab's analysis code, the device driver and the program share one language.

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 | Neuroscience ecosystem (NWB, SpikeInterface, DeepLabCut, SLEAP) |
| Database | PostgreSQL (lab server); SQLite (single PC) | Reliable, multi-user, JSON fields for type-specific details |
| ORM / migrations | SQLAlchemy + Alembic | Schema changes without losing data |
| Backend API | FastAPI | Lets UI, scripts and acquisition processes talk to one core |
| UI | Desktop: PySide6 (Qt) with pyqtgraph for live signals | Smooth live video and multi-channel plots on the rig PC |
| Records UI (optional later) | Web front end on the same API | Access from office PCs without installing |
| Process communication | ZeroMQ (commands + live data) | Fast, simple, works between processes and machines |
| Video | OpenCV, FFmpeg | Capture and encoding |
| Serial | ftd2xx (FTDI D2XX, as FastSerial uses); pyftdi as an option on Linux | Device driver |
| Pose | DeepLabCut or SLEAP (model inference only) |  |
| Ephys files | pynwb | Standard format, readable by SpikeInterface and MATLAB |
| Background jobs | a simple job queue (e.g. Dramatiq or RQ with Redis) | Analysis off the UI thread |

## Roadmap

Build in five phases; each one is usable in the lab on its own before the next starts.

1. **Records** — database, entities, permissions, audit log, subject timeline, protocol checks, CSV export.
    - Done when: one real study is fully recorded in it instead of Excel.
2. **Offline behaviour analysis** — arena/zone editor, tracker, Y-maze and open field metrics on existing video files, results stored per session.
    - Done when: metrics match manual scoring on 10 old videos.
3. **Validation and paper** — the four-level comparison against EthoVision XT 11, tracker v1.0 released with a DOI, manuscript written.
    - Done when: the pre-registered analysis is complete and the manuscript is submitted.
4. **Live acquisition** — camera capture inside the session runner, home cage long recordings, sync file.
    - Done when: a full Y-maze day runs from the program, files land in the right folders automatically.
5. **Ephys device** — Python driver ported from MATLAB, acquisition process, live display, NWB export, then stimulation with limits.
    - Done when: a 2 h recording has zero dropped packets and aligns with video within 1 ms (TTL) or 1 frame (LED).
    - Status: v0.1 ported in Dec 2026 as the biodac package, with a Windows build that needs no Python (driver, recording, stimulation, sync LED, old-data converter, desktop app); FFT/PSD, power closed-loop and evoked potentials still to port; checks on the real unit pending

## Open questions

- Device: the latest MATLAB version, and the FastSerial driver (source or DLL), which holds the byte-level framing
- Device: can the firmware be changed? (Packets already carry sync bytes, a counter and a checksum.)
- Device: is there a free digital/analog input for a sync TTL?
- Stimulation: open-loop only, or closed-loop (stimulate on a detected signal)? Closed-loop needs a latency budget
- Cameras: which models, and do they have a strobe/GPIO output? IR for dark phase?
- One PC per rig, or several rigs on one PC?
- Where data is stored: local disk, lab NAS, university server? Backup location?
- How many users, and do they need access from outside the lab?
- Species and protocol rules to enforce (e.g. max surgeries per animal, weight-loss threshold)
- Who maintains the program after it is built?
- EthoVision XT 11: which modules does the lab's licence include (Multiple Body Points, Multiple Arenas, others), and which detection and smoothing settings did past experiments use?
- How many archived videos already have EthoVision XT 11 results, for which tests, and are the experiment files still there to export raw data from?
- Coat colours, lighting and cameras across those videos
- Does the ethics approval allow publishing the videos with the paper?
- Tracker name, licence (e.g. GPL-3.0 or BSD-3-Clause), authors and target journal
