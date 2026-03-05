import json
import os
import shlex
from pathlib import Path

from harbor.agents.installed.base import BaseInstalledAgent, ExecInput
from harbor.models.agent.context import AgentContext


class CosineCli(BaseInstalledAgent):
    def __init__(self, model_name: str | None = None, *args, **kwargs):
        super().__init__(
            model_name=model_name or kwargs.get("default_model") or "gpt-5.4",
            *args,
            **kwargs,
        )

        self._auth_file = Path(
            kwargs.get("auth_file") or os.environ.get("COSINE_AUTH_FILE") or "~/.cosine/auth.json"
        ).expanduser()
        self._system_prompt = kwargs.get("system_prompt", "lumen")
        self._reasoning = kwargs.get("reasoning", "medium")
        self._workspace = kwargs.get("workspace", "os")
        self._profile = kwargs.get("profile")

    @staticmethod
    def name() -> str:
        return "cosine-cli"

    @property
    def _install_agent_template_path(self) -> Path:
        return Path(__file__).with_name("install-cosine-cli.sh.j2")

    def populate_context_post_run(self, context: AgentContext) -> None:
        pass

    def _build_register_mcp_servers_command(self) -> str | None:
        if not self.mcp_servers:
            return None

        servers: dict[str, dict[str, object]] = {}
        for server in self.mcp_servers:
            if server.transport == "stdio":
                servers[server.name] = {
                    "transport": "stdio",
                    "command": server.command,
                    "args": server.args,
                }
                continue

            if server.transport == "streamable-http":
                servers[server.name] = {
                    "transport": "streamable",
                    "url": server.url,
                }
                continue

            servers[server.name] = {
                "transport": "sse",
                "url": server.url,
            }

        config = json.dumps({"mcpServers": servers}, indent=2)
        escaped = shlex.quote(config)
        return (
            'mkdir -p "$HOME/.cosine" '
            f"&& printf '%s' {escaped} > \"$HOME/.cosine/mcp.json\""
        )

    def _read_auth_json(self) -> str:
        if not self._auth_file.exists():
            raise FileNotFoundError(f"Cosine auth file not found: {self._auth_file}")

        return json.dumps(json.loads(self._auth_file.read_text()))

    def _read_token(self) -> str:
        data = json.loads(self._read_auth_json())
        token = data.get("token")
        if not token:
            raise ValueError(f"Cosine auth file does not contain a token: {self._auth_file}")

        return token

    def create_run_agent_commands(self, instruction: str) -> list[ExecInput]:
        env = {
            "COSINE_HARBOR_TOKEN": self._read_token(),
        }

        commands: list[ExecInput] = []

        mcp_command = self._build_register_mcp_servers_command()
        if mcp_command:
            commands.append(ExecInput(command=mcp_command))

        command_parts = [
            'export PATH="$HOME/.local/bin:$PATH"',
            'cos --api-key="$COSINE_HARBOR_TOKEN" start',
            f"--prompt {shlex.quote(instruction)}",
            "--auto-accept",
            "--auto-accept-plans",
            "--ttft=0",
        ]

        if self.model_name:
            command_parts.append(f"--model={shlex.quote(self.model_name)}")

        if self._system_prompt:
            command_parts.append(
                f"--system-prompt {shlex.quote(str(self._system_prompt))}"
            )

        if self._reasoning:
            command_parts.append(f"--reasoning={shlex.quote(str(self._reasoning))}")

        if self._workspace:
            command_parts.append(f"--workspace {shlex.quote(str(self._workspace))}")

        if self._profile:
            command_parts.append(f"--profile {shlex.quote(str(self._profile))}")

        if mcp_command:
            command_parts.append('--mcp-config "$HOME/.cosine/mcp.json"')

        command_parts.append('2>&1 | stdbuf -oL tee /logs/agent/cosine-cli.txt')

        commands.append(
            ExecInput(
                command="; ".join(
                    [command_parts[0], " ".join(command_parts[1:])]
                ),
                env=env,
            )
        )

        return commands
