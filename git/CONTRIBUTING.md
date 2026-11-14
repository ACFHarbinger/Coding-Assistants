# Contributing to Rogue Play

[![Godot](https://img.shields.io/badge/Godot-4.7.2-478CBF?logo=godotengine&logoColor=white)](https://godotengine.org/)
[![CI](https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/godot-game.yml/badge.svg)](https://github.com/ACFHarbinger/Project-Rogue-Play/actions/workflows/godot-game.yml)

Thank you for your interest in contributing to Rogue Play. This document covers setup, style, and the PR process. Coding agents follow [`AGENTS.md`](../AGENTS.md).

---

## Table of Contents

1. [Getting Started](#1-getting-started)
2. [Development Setup](#2-development-setup)
3. [Code Style Guidelines](#3-code-style-guidelines)
4. [Git Workflow](#4-git-workflow)
5. [Pull Request Process](#5-pull-request-process)
6. [Testing Requirements](#6-testing-requirements)
7. [Issue Reporting](#7-issue-reporting)

---

## 1. Getting Started

### 1.1 Prerequisites

- Godot 4.7.2, CMake 3.22+, a C++20 compiler, and Ninja.
- [`just`](https://github.com/casey/just) as the command runner.
- Python 3.11+ and `pre-commit` (`pip install pre-commit && pre-commit install`).
- Node.js 20 LTS when working on `docs/website/`.

### 1.2 Clone and bootstrap

```bash
git clone https://github.com/ACFHarbinger/Project-Rogue-Play.git
cd Project-Rogue-Play
just --list
```

## 2. Development Setup

The game lives under `game/`: a Godot 4.7.2 client and a C++20 `rules_core` library. See [`docs/DEVELOPMENT.md`](../docs/DEVELOPMENT.md) for the build and [`game/BUILD_CPP.md`](../game/BUILD_CPP.md) for the native library.

## 3. Code Style Guidelines

GDScript is presentation only. Rules live in `rules_core`. Follow [`.agent/rules/`](../.agent/rules/) and format GDScript with `gdformat`. Run `pre-commit run --all-files` before pushing.

## 4. Git Workflow

- Branch from `main`: `feature/<short-description>` or `fix/<short-description>`.
- Keep commits focused; write commit messages that explain *why*, not just *what*.
- Rebase onto `main` before opening a PR.

## 5. Pull Request Process

1. Fill out the [PR template](../.github/PULL_REQUEST_TEMPLATE.md) in full.
2. Ensure CI is green: `just check`.
3. Request review; address feedback with new commits (don't force-push during review).
4. Squash-merge once approved.

## 6. Testing Requirements

Each `rules_core` behaviour change needs a ctest case. Each GDScript-visible change needs a headless smoke assertion. See [`docs/TESTING.md`](../docs/TESTING.md) and [`.agent/rules/testing_qa.md`](../.agent/rules/testing_qa.md).

## 7. Issue Reporting

Use the [issue templates](../.github/ISSUE_TEMPLATE/).
