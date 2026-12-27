# Architecture

## High-level flow
```mermaid
flowchart LR
  User["Demo user"] --> UI["{{UI_COMPONENT}}"]
  UI --> API["{{API_COMPONENT}}"]
  API --> Model["{{MODEL_OR_SERVICE}}"]
  API --> Store["{{DATA_STORE}}"]
```

## Component responsibilities
| Component | Responsibility | Configuration |
|---|---|---|
| {{COMPONENT}} | {{RESPONSIBILITY}} | {{CONFIG_FILE}} |

## Request lifecycle
1. {{STEP_1}}
2. {{STEP_2}}
3. {{STEP_3}}

## Boundaries and assumptions
- {{ASSUMPTION}} (**NOT VERIFIED** until tested)
