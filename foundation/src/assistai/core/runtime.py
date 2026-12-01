from assistai.agents import AgentLoop
from assistai.config import Settings
from assistai.logging import configure
from assistai.memory import MemoryStore
from assistai.tools import ToolRegistry
from assistai.llm import ModelRouter

class Runtime:
    def __init__(self, settings: Settings | None = None):
        self.settings = settings or Settings.from_env()
        self.logger = configure(self.settings.log_level)
        self.memory = MemoryStore(self.settings.memory_path)
        self.tools = ToolRegistry()
        self.router = ModelRouter(self.settings)
        self.agent = AgentLoop(self.memory, self.tools, self.router)

    def run(self, task: str, session_id: str = "default", model: str | None = None):
        self.logger.info("running task")
        return self.agent.run(task, session_id=session_id, model=model)
