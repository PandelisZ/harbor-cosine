import json
import os
import shlex
from pathlib import Path

from harbor.agents.installed.base import BaseInstalledAgent, with_prompt_template
from harbor.environments.base import BaseEnvironment
from harbor.models.agent.context import AgentContext
from harbor.models.agent.name import AgentName
from harbor.models.trial.paths import EnvironmentPaths


class CosineCli(BaseInstalledAgent):
    @staticmethod
    def name() -> str:
        return "cosine-cli"

    def __init__(self, model_name: str | None = None, *args, **kwargs):
        super().__init__(
            model_name=model_name or kwargs.get("default_model") or "gpt-5.4",
            *args,
            **kwargs,
        )

        self._auth_file = Path(
            kwargs.get("auth_file")
            or os.environ.get("COSINE_AUTH_FILE")
            or "~/.cosine/auth.json"
        ).expanduser()
        self._system_prompt = kwargs.get("system_prompt", "lumen")
        self._reasoning = kwargs.get("reasoning", "high")
        self._workspace = kwargs.get("workspace", "os")
        self._profile = kwargs.get("profile")

    def populate_context_post_run(self, context: AgentContext) -> None:
        pass

    def get_version_command(self) -> str | None:
        return "export PATH=\"$HOME/.local/bin:$PATH\"; cos version"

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
            "mkdir -p \"$HOME/.cosine\" "
            + f"&& printf %s {escaped} > \"$HOME/.cosine/mcp.json\""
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

    async def install(self, environment: BaseEnvironment) -> None:
        await self.exec_as_root(
            environment,
            command=(
                "set -e; apt-get update; "
                "BASE_PKGS=\"ca-certificates curl fzf ripgrep unzip libx11-6 libxkbcommon0 libxss1 libnss3 libatk1.0-0 libcups2 libgbm1 libgtk-3-0 libxshmfence1 libxrandr2 libxi6 libxcomposite1 libxcursor1 libxdamage1 libxfixes3 libxtst6 libpangocairo-1.0-0 libatk-bridge2.0-0 libdrm2 libglib2.0-0\"; "
                "if apt-cache show libasound2t64 >/dev/null 2>&1; then AUDIO_PKG=libasound2t64; else AUDIO_PKG=libasound2; fi; "
                "apt-get install -y $BASE_PKGS $AUDIO_PKG"
            ),
            env={"DEBIAN_FRONTEND": "noninteractive"},
        )
        await self.exec_as_agent(
            environment,
            command=(
                "curl -fsSL https://cosine.sh/install | bash -s -- nightly && "
                "export PATH=\"$HOME/.local/bin:$PATH\" && cos version"
            ),
        )

    @with_prompt_template
    async def run(
        self, instruction: str, environment: BaseEnvironment, context: AgentContext
    ) -> None:
        env = {
            "COSINE_HARBOR_TOKEN": self._read_token(),
        }

        mcp_command = self._build_register_mcp_servers_command()
        if mcp_command:
            await self.exec_as_agent(environment, command=mcp_command, env=env)

        command_parts = [
            "export PATH=\"$HOME/.local/bin:$PATH\"",
            "cos --api-key=\"$COSINE_HARBOR_TOKEN\" start",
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
            command_parts.append("--mcp-config \"$HOME/.cosine/mcp.json\"")

        output_path = (EnvironmentPaths.agent_dir / "cosine-cli.txt").as_posix()
        command_parts.append(f"2>&1 </dev/null | tee {output_path}")

        await self.exec_as_agent(
            environment,
            command="; ".join([command_parts[0], " ".join(command_parts[1:])]),
            env=env,
        )
