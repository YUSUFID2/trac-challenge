import os
import shlex
import tempfile
from pathlib import Path

import terminal_bench.agents.installed_agents.codex.codex_agent as codex_agent_module
from terminal_bench.agents.installed_agents.codex.codex_agent import CodexAgent
from terminal_bench.terminal.models import TerminalCommand
from terminal_bench.utils.template_utils import render_setup_script

DEFAULT_MODEL = "z-ai/glm-5.3-flash"
DEFAULT_BASE_URL = "https://integrate.api.nvidia.com/v1"


class NvidiaNimAgent(CodexAgent):
    """Codex agent routed to a free external model on NVIDIA NIM.

    Same agent/harness as the combo (9Router) run. Upstream endpoint is
    https://integrate.api.nvidia.com/v1. The API key is supplied only
    through OPENAI_API_KEY, mapped in GitHub Actions from the
    NVIDIA_API_KEY secret. No credential is stored here.
    Codex only speaks the Responses wire API, so NVIDIA_NIM_BASE_URL may
    point at a local Responses->Chat-Completions translator whose
    upstream is NVIDIA NIM; it defaults to the NVIDIA endpoint directly.
    Cost cap: free model only.
    """

    @property
    def _install_agent_script_path(self) -> Path:
        template_path = Path(codex_agent_module.__file__).parent / "codex-setup.sh.j2"
        script_content = render_setup_script(template_path, self._get_template_variables())
        temp_file = tempfile.NamedTemporaryFile(mode="w", suffix=".sh", delete=False)
        temp_file.write(script_content)
        temp_file.close()
        os.chmod(temp_file.name, 0o755)
        return Path(temp_file.name)

    def _run_agent_commands(self, instruction: str) -> list[TerminalCommand]:
        model = os.environ.get("NVIDIA_NIM_MODEL") or DEFAULT_MODEL
        base_url = os.environ.get("NVIDIA_NIM_BASE_URL") or DEFAULT_BASE_URL
        escaped_instruction = shlex.quote(instruction)
        config = (
            f'model = "{model}"\n'
            'model_provider = "nvidia_nim"\n'
            'model_reasoning_effort = "low"\n'
            "\n"
            "[model_providers.nvidia_nim]\n"
            'name = "NVIDIA NIM"\n'
            f'base_url = "{base_url}"\n'
            'env_key = "OPENAI_API_KEY"\n'
            'wire_api = "responses"\n'
        )
        write_config = (
            "mkdir -p ~/.codex && rm -f ~/.codex/auth.json && printf '%b' '"
            + config.replace(chr(10), chr(92) + "n")
            + "' > ~/.codex/config.toml"
        )
        return [
            TerminalCommand(
                command=write_config,
                min_timeout_sec=0.0,
                max_timeout_sec=30.0,
                block=True,
                append_enter=True,
            ),
            TerminalCommand(
                command=(
                    "for attempt in 1 2 3; do "
                    "timeout 240 codex exec --config 'approval_policy=\"never\"' "
                    "--sandbox danger-full-access "
                    "--skip-git-repo-check "
                    f"--model {model} "
                    "-- "
                    f"{escaped_instruction} < /dev/null && break; "
                    "echo \"NVIDIA NIM attempt $attempt failed; waiting 90s for free-tier rate limit\"; "
                    "sleep 90; "
                    "done"
                ),
                min_timeout_sec=0.0,
                max_timeout_sec=950.0,
                block=True,
                append_enter=True,
            ),
        ]
