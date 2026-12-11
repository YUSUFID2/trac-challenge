import os
import shlex
from pathlib import Path

from terminal_bench.agents.base_agent import AgentResult
from terminal_bench.agents.failure_mode import FailureMode
from terminal_bench.agents.installed_agents.abstract_installed_agent import AbstractInstalledAgent
from terminal_bench.terminal.models import TerminalCommand
from terminal_bench.terminal.tmux_session import TmuxSession


class NvidiaNimAgent(AbstractInstalledAgent):
    """Codex CLI agent pointed at NVIDIA NIM (same agent/harness as the combo run).

    The model comes from --model (default z-ai/glm-5.3-flash). The upstream
    endpoint is https://integrate.api.nvidia.com/v1 and the key comes from the
    NVIDIA_API_KEY environment variable (GitHub secret). Codex only speaks the
    Responses wire API, so NVIDIA_NIM_BASE_URL may point at a local
    Responses->Chat-Completions translator whose upstream is NVIDIA NIM;
    it defaults to the NVIDIA endpoint directly.
    """

    @staticmethod
    def name() -> str:
        return "codex-nvidia-nim"

    @property
    def _env(self) -> dict[str, str]:
        return {
            "NVIDIA_API_KEY": os.environ["NVIDIA_API_KEY"],
            "OPENAI_API_KEY": os.environ["NVIDIA_API_KEY"],
        }

    @property
    def _install_agent_script_path(self) -> Path:
        return Path(__file__).parent / "setup_codex.sh"

    def perform_task(
        self,
        instruction: str,
        session: TmuxSession,
        logging_dir: Path | None = None,
    ) -> AgentResult:
        model = self._model_name or "z-ai/glm-5.3-flash"
        base_url = os.environ.get(
            "NVIDIA_NIM_BASE_URL", "https://integrate.api.nvidia.com/v1"
        )
        wire_api = os.environ.get("NVIDIA_NIM_WIRE_API", "responses")
        config = (
            f'model = "{model}"\n'
            'model_provider = "nvidia_nim"\n'
            'approval_policy = "never"\n'
            'sandbox_mode = "danger-full-access"\n\n'
            "[model_providers.nvidia_nim]\n"
            'name = "NVIDIA NIM"\n'
            f'base_url = "{base_url}"\n'
            'env_key = "NVIDIA_API_KEY"\n'
            f'wire_api = "{wire_api}"\n'
            "requires_openai_auth = false\n"
        )
        session.send_keys(
            [
                "mkdir -p ~/.codex && cat > ~/.codex/config.toml <<'EOF'\n",
                config,
                "EOF\n",
            ],
            block=True,
            max_timeout_sec=30,
        )
        session.send_keys(
            [
                "codex exec --dangerously-bypass-approvals-and-sandbox "
                f"--skip-git-repo-check -m {shlex.quote(model)} "
                f"{shlex.quote(instruction)}\n",
            ],
            block=True,
            max_timeout_sec=float("inf"),
        )
        return AgentResult(total_input_tokens=0, total_output_tokens=0, failure_mode=FailureMode.NONE)
