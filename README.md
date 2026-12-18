# OpenLabManager

**One place for an animal research lab's records and experiments.** It covers who did what, to which animal, under which protocol, and where the data are. Experiments run from it, so every file links to its subject automatically.

> **Status: design stage.** The design is complete ([docs/DESIGN.md](docs/DESIGN.md)) and the programmable log is drafted ([docs/LOG-ACTIONS.md](docs/LOG-ACTIONS.md)). The code so far is the module loader. Work starts after Trita reaches its first stable release.

## The idea

```mermaid
flowchart LR
    R[Researcher] --> P[Project] --> S([Subject]) --> L[Log]
    L -. runs .-> T[Trita<br/>recording, stimulation]
    L -. runs .-> V[OpenLabVision<br/>video tracking]
```

- **Researcher → Project → Subject → Log.** Every record and data file traces back to one subject.
- **The log is programmable.** Each kind of log entry is a *log action*: a versioned definition of fields, steps, modules and outputs. A Y-maze session, for example, records with Trita, films and tracks with OpenLabVision, and links the recording, video and metrics back to the subject. The built-in actions (procedure, weight check, ephys recording, Y-maze, open field, home cage) are ordinary definitions. A lab can add its own without changing the code.
- **Ethics built in:**
  - nothing can be saved against an expired protocol;
  - warnings when a project nears its animal limit or a subject loses weight;
  - an audit log of every change;
  - nothing is ever hard-deleted.
- **Modules, not a monolith.** Trita and OpenLabVision are separate programs that also run on their own. OpenLabManager finds them through the `openlabmanager.modules` entry point; they never depend on it.

## Planned features

| Area | |
|---|---|
| **Records** | Researchers, ethics protocols, projects, groups, subjects, cages and housing, procedures and implants, health and weights |
| **Subject page** | Full timeline: arrival, housing, procedures, sessions, health, end point |
| **Experiments** | Log actions that run modules, with live preview and files placed automatically |
| **Analysis** | Versioned pipelines run in the background; results stored against their session; CSV export for R / SPSS / Prism |
| **Data** | PostgreSQL (or SQLite on a single PC) for records; files on disk or NAS with checksums; NWB for ephys |
| **Roles** | Admin / PI, researcher, technician, viewer |

## The three projects

| Project | What | Status |
|---|---|---|
| **[OpenLabManager](https://github.com/abdihere/OpenLabManager)** | Records and experiment log (this repository) | Design |
| **[Trita](https://github.com/abdihere/Trita-BioDAC-ES1782)** | Recording and stimulation with the Trita BioDAC ES1782 | 0.1.1, in testing |
| **[OpenLabVision](https://github.com/abdihere/OpenLabVision)** | Video tracking validated against EthoVision XT 11 | Design |

## Development

```
python3 -m venv .venv && source .venv/bin/activate
pip install -e ".[test]"
pytest
openlabmanager modules      # lists installed modules
```

## Licence

Copyright © 2026 Muhammad.

Free software under the [GNU General Public License v3.0 or later](LICENSE): you may use, study, share and modify it; versions you distribute must stay under the same licence, with their source.

## Author

Muhammad · abdisayshi@gmail.com
