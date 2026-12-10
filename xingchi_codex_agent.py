import os
import shlex
import tempfile
from pathlib import Path

import terminal_bench.agents.installed_agents.codex.codex_agent as codex_agent_module
from terminal_bench.agents.installed_agents.codex.codex_agent import CodexAgent
from terminal_bench.terminal.models import TerminalCommand
from terminal_bench.utils.template_utils import render_setup_script


class XingchiCodexAgent(CodexAgent):
    """Codex agent routed to Xingchi's Responses API.

    The API key is supplied only through the OPENAI_API_KEY environment
    variable (a GitHub Actions secret). No credential is stored in this file.
    """

    @property
    def _install_agent_script_path(self) -> Path:
        # This subclass lives outside the terminal_bench package, so render
        # the bundled Codex setup template from inside the package.
        template_path = (
            Path(codex_agent_module.__file__).parent / "codex-setup.sh.j2"
        )
        script_content = render_setup_script(
            template_path, self._get_template_variables()
        )
        temp_file = tempfile.NamedTemporaryFile(
            mode="w", suffix=".sh", delete=False
        )
        temp_file.write(script_content)
        temp_file.close()
        os.chmod(temp_file.name, 0o755)
        return Path(temp_file.name)

    def _run_agent_commands(self, instruction: str) -> list[TerminalCommand]:
        escaped_instruction = shlex.quote(instruction)
        config = (
            'model = "gpt-6.1-sol"\n'
            'model_provider = "xingchi"\n'
            'model_reasoning_effort = "high"\n'
            "\n"
            "[model_providers.xingchi]\n"
            'name = "Xingchi"\n'
            'base_url = "https://api.xingchiapi.com/v1"\n'
            'env_key = "OPENAI_API_KEY"\n'
            'wire_api = "responses"\n'
        )
        write_config = (
            "mkdir -p ~/.codex && rm -f ~/.codex/auth.json && cat > ~/.codex/config.toml <<'EOF'\n"
            + config
            + "EOF"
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
                    "timeout 300 codex exec --config 'approval_policy=\"never\"' "
                    "--sandbox danger-full-access "
                    "--skip-git-repo-check "
                    f"--model gpt-6.1-sol "
                    "-- "
                    f"{escaped_instruction}" " < /dev/null"
                ),
                min_timeout_sec=0.0,
                max_timeout_sec=320.0,
                block=True,
                append_enter=True,
            ),
        ]
