import json
import os
from langchain_core.messages import HumanMessage
from .llm_config import get_vision_llm, get_llm

class ProctorAgent:
    def __init__(self):
        self.vision_llm = get_vision_llm(temperature=0.0)
        self.chat_llm = get_llm(temperature=0.1)
        self._load_prompts()
        
    def _load_prompts(self):
        prompt_path = os.path.join(os.path.dirname(__file__), "prompts", "proctor_prompts.json")
        with open(prompt_path, "r") as f:
            self.prompts = json.load(f)
            
    async def analyze_vision_frame(self, base64_image: str) -> str:
        """
        Takes a base64 encoded image frame from the student's webcam
        and analyzes it for academic dishonesty based on strict rules.
        """
        vision_prompt = self.prompts["vision_proctor"]["system_prompt"]
        format_req = self.prompts["vision_proctor"]["output_format"]
        
        # Build the multimodal LangChain message
        message = HumanMessage(
            content=[
                {"type": "text", "text": f"{vision_prompt}\n\nOutput exactly in this format:\n{format_req}"},
                {
                    "type": "image_url",
                    "image_url": {"url": f"data:image/jpeg;base64,{base64_image}"}
                }
            ]
        )
        
        response = await self.vision_llm.ainvoke([message])
        return response.content

    async def analyze_chat_message(self, message_text: str) -> str:
        """
        Monitors a live meeting chat message for toxic or suspicious behavior.
        """
        prompt = f"Analyze this student chat message for toxicity, cheating requests, or inappropriate content: '{message_text}'. Return JSON with 'status' (SAFE or WARNING) and 'reason'."
        response = await self.chat_llm.ainvoke(prompt)
        return response.content
