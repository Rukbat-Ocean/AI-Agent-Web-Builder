# agent/agent_core.py
import requests
from dotenv import load_dotenv
import os
from agent_prompt import SYSTEM_PROMPT, REVIEWER_PROMPT

load_dotenv()
ALIYUN_API_KEY = os.getenv("API_KEY")
API_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1/chat/completions"

class BaseAgent:
    """Agent 通用基类，处理所有底层的阿里云 API 交互"""
    def __init__(self, model_name, system_prompt, temperature):
        self.model_name = model_name
        self.system_prompt = system_prompt
        self.temperature = temperature
        self.messages = [{"role": "system", "content": self.system_prompt}]

    def _call_api(self, messages):
        headers = {
            "Authorization": f"Bearer {ALIYUN_API_KEY}",
            "Content-Type": "application/json"
        }
        payload = {
            "model": self.model_name,
            "messages": messages,
            "temperature": self.temperature
        }
        try:
            response = requests.post(API_URL, headers=headers, json=payload)
            response.raise_for_status()
            return response.json()["choices"][0]["message"]["content"]
        except Exception as e:
            error_msg = f"[云端 API 调用失败] 请检查网络或 API Key: {e}"
            if 'response' in locals() and hasattr(response, 'text'):
                error_msg += f"\n详细报错: {response.text}"
            return error_msg

class CodeGenAgent(BaseAgent):
    """负责代码生成的 Generator"""
    def __init__(self, model_name="qwen-plus"):
        super().__init__(model_name, SYSTEM_PROMPT, temperature=0.1)

    def chat(self, user_input: str) -> str:
        self.messages.append({"role": "user", "content": user_input})
        reply = self._call_api(self.messages)
        # 如果不是报错信息，则记录进记忆上下文
        if not reply.startswith("[云端 API"):
            self.messages.append({"role": "assistant", "content": reply})
        return reply

    def reset_context(self):
        self.messages = [{"role": "system", "content": self.system_prompt}]

class CodeReviewAgent(BaseAgent):
    """负责审查和自动修复的 Refiner (无记忆单轮对话)"""
    def __init__(self, model_name="qwen-plus"):
        super().__init__(model_name, REVIEWER_PROMPT, temperature=0.0)

    def review(self, generated_code: str) -> str:
        messages = [
            {"role": "system", "content": self.system_prompt},
            {"role": "user", "content": f"请检查以下草稿并输出修复后的最终代码：\n\n{generated_code}"}
        ]
        return self._call_api(messages)