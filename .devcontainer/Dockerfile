# Dev Container image: Python control, the Qt 6 dashboard, the Rust TUI and
# the Android/Kotlin toolchain.
FROM ubuntu:24.04

ENV DEBIAN_FRONTEND=noninteractive

RUN apt-get update && apt-get install -y \
    curl \
    git \
    build-essential \
    pkg-config \
    python3 \
    python3-venv \
    cmake \
    ninja-build \
    qt6-base-dev \
    libvterm-dev \
    openjdk-21-jdk-headless \
    && rm -rf /var/lib/apt/lists/*

# Tools go in the vscode user's home so postCreateCommand (run as vscode) finds them.
RUN useradd -m -s /bin/bash vscode
USER vscode
ENV PATH="/home/vscode/.local/bin:/home/vscode/.cargo/bin:${PATH}"

# uv (Python environments), pre-commit, and the Rust toolchain (crates/tui)
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
RUN uv tool install pre-commit
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable

WORKDIR /app

CMD ["/bin/bash"]
