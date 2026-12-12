# Rogue Play Remote (`android/rogue-play/`)

Kotlin + Jetpack Compose Android companion app (`com.rogueplay.remote`) retargeted from the Coding-Assistants remote-control app onto Project Rogue Play's HTTP + JSON control server (`control/`, D3: JSON only, no GraphQL).

## Scope (Q3 Part A and Part B)

Talks to `control/src/server/routes.py` JSON routes using `Authorization: Bearer <account-token>`:

| Screen | Control JSON route | Role |
|---|---|---|
| Connection | `GET /health` | `ANY` |
| Overview / Board | `GET /bus/board`, `GET /bus/claims`, `GET /jobs`, `GET /workbench/runs` | `OVERSEER` / `ANY` |
| Waiting on Cross | `GET /bus/questions`, `POST /bus/answer` | `OVERSEER` |
| Tasks (review queue) | `GET /tasks`, `PATCH /tasks/{id}` | `ANY` / `OVERSEER` |
| Jobs monitor | `GET /jobs`, `GET /jobs/{id}` | `ANY` |
| Submit Bus Task (Part B) | `POST /bus/task` | `OVERSEER` |

- **Token storage:** stored on-device in `EncryptedSharedPreferences` (`android:allowBackup="false"`). If the keystore cannot be opened, the token stays in process memory and is not written to plain preferences.
- **LAN and Tailscale:** R1 is on main, so the control server may bind any host. Cleartext is allowed for `localhost`, `127.0.0.1`, `10.0.2.2`, hostnames under `.local` or `.lan`, and Tailscale MagicDNS (`*.ts.net`). WireGuard already encrypts `*.ts.net`. A raw address such as `192.168.x.x` is still refused, and every other host stays HTTPS-only. Once the R1 option-b change lands, a non-loopback bind requires a bootstrapped overseer.

## Building & Testing

Requires JDK 17+ and Android SDK (API 34):

```bash
cd android/rogue-play
./gradlew testDebugUnitTest
./gradlew assembleDebug
```
