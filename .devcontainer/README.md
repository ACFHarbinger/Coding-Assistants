# Dev Container

This Dev Container provisions the **Android** toolchain only: Android SDK cmdline-tools, JDK 17, and emulator dependencies (see `Dockerfile`). Opening it gets you a working `android/` build/test environment via VS Code's "Reopen in Container".

The project has no iOS client (removed 2026-10-10; mobile work resumes after the desktop 1.0), so there is no macOS-only toolchain to set up.
