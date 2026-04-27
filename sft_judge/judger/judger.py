from sft_rollout.type import Step, Trajectory

class Judger:
    def __init__(self, config):
        self.config = config
    
    async def check_trajectory(self, trajectory: Trajectory):
        assistant_final_step: Step = trajectory.traj[-1]
        if trajectory.finish_reason != "ENV_DONE":
            error_msg = f"The trajectory did not terminate properly. {trajectory.finish_reason}"
            print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
            raise Exception(error_msg)
        if hasattr(assistant_final_step, "agent_output") and assistant_final_step.agent_output:
            if "<tool>" in assistant_final_step.agent_output.llm_output.answer or "</tool>" in assistant_final_step.agent_output.llm_output.answer:
                error_msg = f"The trajectory tool call format is worng."
                print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
                raise Exception(error_msg)
        if assistant_final_step.role != "assistant":
            error_msg = f"The last step must be assistant answer but get '{assistant_final_step.role}'."
            print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
            raise Exception(error_msg)
        if not assistant_final_step.content:
            error_msg = f"The final answer is empty."
            print(f"[judge recall][{trajectory.traj_id}] {error_msg}")
            raise Exception(error_msg)