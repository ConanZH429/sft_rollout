import json
import aiofiles
from pathlib import Path
from .rollout_engine import RolloutEngine

from ..type import AgentOutput, UserMessage, Step, Trajectory, Question

class CursorCloudAgentEngine(RolloutEngine):    
    # async def generate_trajecory(self, data: Question) -> Trajectory:
    #     agent, env = await self.init_env_and_agent(data=data)
    #     question = data.question
    #     repo = await self.format_repo(data.metadata["repo"])
    #     question = UserMessage(
    #         args={
    #             "question": question,
    #             "repo": repo 
    #         }
    #     )
    #     await agent.update_from_environment(question)
    #     agent_output = await agent.act(self.smaphore)
    #     if not agent.llm.session.closed:
    #         await agent.llm.session.close()
    #     trajectory: Trajectory = await self.conv2traj(agent_output)
    #     trajectory.question = data
    #     return trajectory
    
    async def generate_trajecory(self, data: Question):
        async def format_rollout(trajectory_path: Path):
            if trajectory_path.exists():
                async with aiofiles.open(str(trajectory_path), "r", encoding="utf-8") as f:
                    trajectory_from_file = await f.read()
                    trajectory_from_file = json.loads(trajectory_from_file)
                data_from_file = {
                    "question": trajectory_from_file["question"],
                    "traj": trajectory_from_file["traj"],
                    "finish_reason": "ENV_DONE"
                }
                trajectory = Trajectory(**data_from_file)
            else:
                trajectory = Trajectory()
            return trajectory
        
        async with self.semaphore:
            print(f"[rollout][{data.id}] Start rollout trajectory.")
            rollout_folder = Path(r"D:\Document\sft_rollout\rollout\deepcodebench\cursor_0123")
            trajectory_path = rollout_folder / f"{data.id}.json"
            
            trajectory = await format_rollout(trajectory_path=trajectory_path)
            
            print(f"[rollout][{data.id}] Rollout trajectory done.")
            return trajectory
    
    async def format_repo(self, repo: str) -> str:
        repo = repo.split("/")[-1].split(".")[0]
        return f"https://github.com/ConanZH429/{repo}"
    
    async def conv2traj(self, agent_output: AgentOutput) -> Trajectory:
        traj = []
        finish_reason = ""
        if agent_output.parse_answer_succeed:
            for message in agent_output.parsed_answer["messages"]:
                content = message["text"]
                if message["type"] == "user_message":
                    step = Step(
                        role="user",
                        content=content
                    )
                elif message["type"] == "assistant_message":
                    step = Step(
                        role="assistant",
                        content=content,
                        agent_output=AgentOutput(
                            response=content,
                            answer=content,
                            parsed_answer=content,
                            request_succeed=True,
                            parse_succeed=True,
                        )
                    )
                traj.append(step)
            finish_reason = "ENV_DONE"
        else:
            step = Step(
                role="assistant",
                content="",
                agent_output=agent_output
            )
            traj.append(step)
            finish_reason = "AGENT_ERROR"
        return Trajectory(traj=traj, finish_reason=finish_reason)