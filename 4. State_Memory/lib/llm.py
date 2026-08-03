from typing import List, Optional, Dict, Any
from openai import BaseModel, OpenAI
from lib.messages import AnyMessage, AIMessage, HumanMessage, SystemMessage, ToolMessage,  BaseMessage
from lib.tooling import Tool

class LLM:
    def __init__(
            self,
            model: str = "gpt-4o-mini",
            temperature: float = 0.0,
            tools: Optional[List[Tool]] = None,
            api_key: Optional[str] = None,
        ):
        self.model = model
        self.temperature = temperature
        self.client = OpenAI(api_key=api_key) if api_key else OpenAI()
        self.tools: Dict[str, Tool] = {
            tool.name: tool for tool in tools} if tools else {}

    def register_tool(self, tool: Tool):
        self.tools[tool.name] = tool

    def _build_payload(self, messages: List[AnyMessage]) -> Dict[str, Any]:
        payload = { 
            "model": self.model,
            "temperature": self.temperature,
            "messages": [message.dict() for message in messages],
        }
        if self.tools:
            payload["tools"] = [tool.dict() for tool in self.tools.values()]
            payload["tool_choice"] = "auto"

        return payload

    def _convert_input(self, input: Any) -> List[BaseMessage]:
        '''
        This ensures that downstream LLM pipeline functions always receive a consistent, 
        standardized list format to process.
        '''
        if isinstance(input, BaseMessage):
            return [input]
        elif isinstance(input, str):
            return [HumanMessage(content=input)]
        elif isinstance(input, list) and all(isinstance(msg, BaseMessage) for msg in input):
            return input
        else:
            raise ValueError("Input must be a string or a list of messages.")


    def invoke(self, input:str | BaseMessage | List[BaseMessage],
               response_format: BaseModel=None)->AIMessage:
        '''
        Accepts a string or a list of messages, constructs the payload, and invokes the LLM.
        Returns an AIMessage containing the model's response.
        '''
        messages = self._convert_input(input)
        payload = self._build_payload(messages)
        if response_format:
            payload.update({"response_format": response_format})
            # print(type(payload))
            response = self.client.chat.completions.parse(**payload)
        else:
            response = self.client.chat.completions.create(**payload)
        choice = response.choices[0]
        message = choice.message
        ai_message = AIMessage(
            content=message.content,
            tool_calls=message.tool_calls
        )
        return response, ai_message