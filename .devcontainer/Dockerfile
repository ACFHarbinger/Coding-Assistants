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

# uv (Python environments) and the Rust toolchain (crates/tui)
RUN curl -LsSf https://astral.sh/uv/install.sh | sh
RUN curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh -s -- -y --default-toolchain stable
ENV PATH="/root/.local/bin:/root/.cargo/bin:${PATH}"

# Create a non-root user for development
RUN useradd -m -s /bin/bash vscode
USER vscode
WORKDIR /app

CMD ["/bin/bash"]
