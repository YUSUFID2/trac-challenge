import os
import shlex
from pathlib import Path

from terminal_bench.agents.installed_agents.codex import codex_agent
from terminal_bench.agents.installed_agents.codex.codex_agent import CodexAgent
from terminal_bench.terminal.models import TerminalCommand

# Same Codex agent/harness as the combo (9Router) run, pointed at NVIDIA NIM.
# Upstream endpoint: https://integrate.api.nvidia.com/v1 ; the key is supplied
# via the NVIDIA_API_KEY GitHub secret (mapped to OPENAI_API_KEY in the
# workflow, exactly how the combo agent receives its key). Codex only speaks
# the Responses wire API, so NVIDIA_NIM_BASE_URL may point at a local
# Responses->Chat-Completions translator whose upstream is NVIDIA NIM; it
# defaults to the NVIDIA endpoint directly.
DEFAULT_MODEL = "z-ai/glm-5.3-flash"
DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"


class NvidiaNimAgent(CodexAgent):
    @staticmethod
    def name() -> str:
        return "codex-nvidia-nim"

    @property
    def _install_agent_script_path(self) -> Path:
        template_path = Path(codex_agent.__file__).parent / "setup_codex.sh.j2"
        rendered_path = Path("/tmp/setup_codex_nvidia_nim.sh")
        rendered_path.write_text(self._render_instruction(template_path.read_text()))
        return rendered_path

    def _run_agent_commands(self, instruction: str) -> list[TerminalCommand]:
        model = os.environ.get("NVIDIA_NIM_MODEL") or DEFAULT_MODEL
        base_url = os.environ.get("NVIDIA_NIM_BASE_URL") or DEFAULT_BASE_URL
        config = (
            f'model = "{model}"\n'
            'model_provider = "nvidia_nim"\n'
            'model_reasoning_effort = "low"\n'
            'approval_policy = "never"\n'
            'sandbox_mode = "danger-full-access"\n\n'
            "[model_providers.nvidia_nim]\n"
            'name = "NVIDIA NIM"\n'
            f'base_url = "{base_url}"\n'
            'env_key = "OPENAI_API_KEY"\n'
            'wire_api = "responses"\n'
            "requires_openai_auth = false\n"
        )
        escaped_instruction = shlex.quote(instruction)
        command = (
            "mkdir -p ~/.codex && cat > ~/.codex/config.toml <<'EOF'\n"
            + config
            + "EOF\n"
            "for attempt in 1 2 3 4 5 6; do "
            "echo \"=== codex attempt $attempt $(date -Is) ===\"; "
            "timeout 240 codex exec --dangerously-bypass-approvals-and-sandbox "
            f"--skip-git-repo-check -m {shlex.quote(model)} {escaped_instruction} && break; "
            "code=$?; echo \"codex attempt $attempt failed code=$code\"; "
            "sleep 5; done"
        )
        return [
            TerminalCommand(
                command=command,
                min_timeout_sec=0.0,
                max_timeout_sec=950.0,
                block=True,
                append_enter=True,
            )
        ]
