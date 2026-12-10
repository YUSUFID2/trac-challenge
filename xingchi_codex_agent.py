import shlex

from terminal_bench.agents.installed_agents.codex.codex_agent import CodexAgent
from terminal_bench.terminal.models import TerminalCommand


class XingchiCodexAgent(CodexAgent):
    """Codex agent routed to Xingchi's Responses API.

    The API key is supplied only through the OPENAI_API_KEY environment
    variable (a GitHub Actions secret). No credential is stored in this file.
    """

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
            "mkdir -p ~/.codex && cat > ~/.codex/config.toml <<'EOF'\n"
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
                    "codex exec "
                    "--sandbox danger-full-access "
                    "--skip-git-repo-check "
                    f"--model {self._model_name} "
                    "-- "
                    f"{escaped_instruction}"
                ),
                min_timeout_sec=0.0,
                max_timeout_sec=float("inf"),
                block=True,
                append_enter=True,
            ),
        ]
