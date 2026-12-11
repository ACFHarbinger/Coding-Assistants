/*
 * Coding-Assistants — Structurizr DSL workspace (C4 model)
 *
 * See docs/structurizr/README.md for rendering instructions.
 */

workspace "Coding-Assistants" "C4 model for the Coding-Assistants desktop app." {

    model {
        user = person "User" "Runs the desktop app and optionally pairs the Android companion app."

        llmProviders = softwareSystem "LLM Provider CLIs/APIs" "OpenCode Zen, Gemini, Anthropic, OpenAI, GitHub Copilot, Ollama, LM Studio." "External"

        system = softwareSystem "Coding-Assistants" "Desktop app for orchestrating LLM coding agents." {
            webapp = container "Dashboard" "Qt 6 Widgets UI: chat, memory, tasks, orchestration, settings, terminals." "C++17 / Qt 6" "dashboard/"
            backend = container "Control" "Routes, hub store, agent orchestration, LLM clients, harnesses, TCP 5555 and A2A listeners." "Python (stdlib) + worker processes" "control/"
            tui = container "TUI" "Keyboard-driven terminal client." "Rust / Ratatui" "crates/tui/"
            android = container "Android Companion App" "Remote-controls the desktop app over TCP/IP." "Kotlin / Jetpack Compose" "android/"
        }

        user -> webapp "Uses"
        user -> tui "Uses"
        webapp -> backend "HTTP JSON routes, /ca/events long-poll"
        tui -> backend "HTTP JSON routes"
        backend -> llmProviders "Calls"
        user -> android "Uses"
        android -> backend "TCP/IP"
    }

    views {
        systemContext system "SystemContext" {
            include *
            autoLayout
        }

        container system "Containers" {
            include *
            autoLayout
        }

        theme default
    }
}
