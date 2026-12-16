<p align="center">
  <img src="assets/banner.svg" alt="ScanOBD" width="100%">
</p>

# ScanOBD

## Overview

ScanOBD explores local automotive diagnostics: communication with diagnostic adapters, CAN data, OBD-II/UDS responses, diagnostic trouble codes, coverage information and reporting.

The full project includes a React interface, a Python/FastAPI backend, physical and simulated adapter backends, capture/replay workflows and safety controls. This repository shares only an offline decoding subset.

## Application screenshots

Captured from the actual local application using its built-in virtual vehicle and a fresh isolated data directory. All vehicle readings and the VIN shown are simulation fixtures, not customer data. The public code subset below does not include the full UI.

### Diagnostic overview

![ScanOBD overview](screenshots/02-overview.png)

### Trouble codes and module coverage

![Trouble codes](screenshots/03-trouble-codes.png)

![Control modules](screenshots/04-all-systems.png)

### Live sensor values

![Live data](screenshots/05-live-data.png)

### Additional views

| Virtual adapter setup | Inspection reports | CAN monitor |
| --- | --- | --- |
| [![Adapter setup](screenshots/01-virtual-adapter.png)](screenshots/01-virtual-adapter.png) | [![Reports](screenshots/06-reports.png)](screenshots/06-reports.png) | [![CAN monitor](screenshots/07-can-monitor.png)](screenshots/07-can-monitor.png) |

## Architecture

```mermaid
flowchart LR
    A[Recorded or synthetic frames] --> B[CAN frame model]
    B --> C[ISO-TP assembly]
    C --> D[OBD-II / UDS decoding]
    D --> E[Structured values and DTCs]
    E --> F[Reports and UI in private application]
```

## Included source

- CAN frame and diagnostic data models.
- ISO-TP payload assembly.
- OBD-II supported PID, live-value and diagnostic trouble-code decoding.
- UDS diagnostic trouble-code response decoding.
- Existing unit tests using fixed synthetic byte sequences.

## Run the offline tests

Python 3.12 or later is recommended.

```bash
python -m venv .venv
source .venv/bin/activate
python -m pip install -r requirements-dev.txt
python -m pytest -q
```

No vehicle connection, hardware adapter, network request or API key is required. The subset does not transmit diagnostic commands or modify a vehicle. It is not a comprehensive diagnostic product or a substitute for professional diagnosis.

## Stack

Python · Pydantic · pytest (offline sample); FastAPI · React · TypeScript · CAN/OBD-II (full project)

## Repository scope

The full application, proprietary data catalogs, physical adapter controls, vehicle captures and private settings are excluded.
