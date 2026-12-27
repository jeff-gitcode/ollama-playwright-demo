# Installation

## 1. Obtain source
```bash
{{CLONE_COMMAND}}
```

## 2. Configure environment
Copy the provided `.env.example` to `.env` and replace placeholders. Never commit `.env`.

## 3. Start services
```bash
{{START_COMMAND}}
```

## 4. Verify readiness
```bash
{{HEALTH_CHECK_COMMAND}}
```
Expected: {{HEALTH_CHECK_EXPECTED}}

## 5. Reset demo
```bash
{{RESET_COMMAND}}
```

## Platform notes
- Windows: {{WINDOWS_NOTE}}
- WSL2 / Docker: {{WSL_DOCKER_NOTE}}

## Known setup issues
See [Troubleshooting](09-troubleshooting.md).
