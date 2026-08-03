from pydantic import BaseModel
from typing import List, Optional, Dict, Any, Union, Literal

# All the roles are already defined in OpenAI, can not change

class BaseMessage(BaseModel):
    content: Optional[str] = ""

    def dict(self)->Dict:
        return dict(self)


class SystemMessage(BaseMessage):
    role: Literal["system"] = "system"


class HumanMessage(BaseMessage):
    role: Literal["human"] = "user"


class AIMessage(BaseMessage):
    role: Literal["ai"] = "assistant"
    tool_calls: Optional[List[Any]] = None

class ToolMessage(BaseMessage):
    role: Literal["tool"] = "tool"
    tool_name: str
    tool_call_id: str


AnyMessage = Union[SystemMessage, HumanMessage, AIMessage, ToolMessage]