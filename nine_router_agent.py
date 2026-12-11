import os
import shlex
import tempfile
from pathlib import Path

import terminal_bench.agents.installed_agents.codex.codex_agent as codex_agent_module
from terminal_bench.agents.installed_agents.codex.codex_agent import CodexAgent
from terminal_bench.terminal.models import TerminalCommand
from terminal_bench.utils.template_utils import render_setup_script

MODEL = "openrouter/nvidia/nemotron-3.5-lightning:free"


class NineRouterAgent(CodexAgent):
    """Codex agent routed through local 9Router to free Nemotron.

    The API key is supplied only through OPENAI_API_KEY, mapped in GitHub
    Actions from the OPENROUTER_API_KEY secret. No credential is stored here.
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
        escaped_instruction = shlex.quote(instruction)
        config = (
            f'model = "{MODEL}"\n'
            'model_provider = "ninerouter"\n'
            'model_reasoning_effort = "low"\n'
            "\n"
            "[model_providers.ninerouter]\n"
            'name = "9Router"\n'
            'base_url = "http://host.docker.internal:20128/v1"\n'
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
                    f"--model {MODEL} "
                    "-- "
                    f"{escaped_instruction} < /dev/null && break; "
                    "echo \"Nemotron attempt $attempt failed; waiting 90s for free-tier rate limit\"; "
                    "sleep 90; "
                    "done"
                ),
                min_timeout_sec=0.0,
                max_timeout_sec=950.0,
                block=True,
                append_enter=True,
            ),
        ]
