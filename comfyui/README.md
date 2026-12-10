# comfyui

Stdio MCP server for building Rogue Play's own ComfyUI model nodes with `comfy-cli`: authoring, validating and packaging custom nodes, and packaging a local install into a Comfy build.

`comfy skills show comfy-build` and `comfy skills show comfy-deploy` document the build and deploy surfaces, and the `comfy-custom-nodes-*` skills cover node authoring.

Builds and deploys only ever read a models tree kept for builds, never the main `models/` folder. Deploying is Cross's step.
