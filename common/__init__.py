"""Code that more than one module needs: paths, the GPU lock and safe file writes.

Standard library only, and nothing here imports ``control``, ``pipeline``, ``harness`` or
``generation``. Import the modules by name with the repository root on ``sys.path``
(``from common import gpu_lock``); loading one by file path would give it separate state.
"""
