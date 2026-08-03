# Inspects function signatures, parameter default values (to mark fields as required), 
# and extracts function docstrings for tool description
from typing import Optional, TypeAlias
import inspect
import datetime
from typing import(
    Callable, Any, get_type_hints, get_origin, get_args,
    Literal, Union, Optional, Dict)
from functools import wraps
from openai.types.chat.chat_completion_message_tool_call import ChatCompletionMessageToolCall


# Type alias for OpenAI's tool call implementation
ToolCall: TypeAlias = ChatCompletionMessageToolCall

class Tool:
    def __init__(self, func: Callable, name: Optional[str] = None, description: Optional[str] = None):
        '''
        - Stores the target function func.
        - Resolves the tool name (falls back to func.__name__).
        - Resolves the description (falls back to the docstring via inspect.getdoc).
        - Inspects function signature and type hints.
        - Automatically generates parameter metadata by mapping over parameter item
        '''
        self.func = func
        self.name = name or func.__name__
        self.description = description or inspect.getdoc(func)
        self.signature = inspect.signature(func, eval_str=True)
        self.type_hints = get_type_hints(func)
        self.parameters = [
            self._build_param_schema(name, param)
            for name, param in self.signature.parameters.items()
        ]


    def _build_param_schema(self, name: str, param: inspect.Parameter) -> Dict[str, Any]:
        '''
        Combines inspect.Parameter data with _infer_json_schema_type to build the 
        full metadata dict for a single function argument, 
        checking whether it has a default value to mark required.
        '''
        param_type = self.type_hints.get(name, Any)
        schema = self._infer_json_schema_type(param_type)
        return {
            "name": name,
            "schema": schema,
            "required": param.default is inspect.Parameter.empty
        }

    def _infer_json_schema_type(self, typ: Any) -> dict:
        '''
        Recursively translates Python types (str, int, Literal, Optional, list, dict) 
        into standard JSON Schema object definitions.

        typ: str-> string
        typ: int-> integer
        typ: float-> number
        typ: bool-> boolean
        typ: list-> array
        typ: Literal['a', 'b']-> 'enum': ['a', 'b']
        '''
        origin = get_origin(typ)

        # Handle Literal (enums)
        if origin is Literal:
            return {"enum": list(get_args(typ))}

        # Handle Optional (Union with NoneType)
        if origin is Union:
            args = get_args(typ)
            non_none = [arg for arg in args if arg is not type(None)]
            if len(non_none) == 1:
                return self._infer_json_schema_type(non_none[0])
            return {"type": "string"} # Default to string for complex unions

        if origin is list:
            return {
                "type": "array",
                "items": self._infer_json_schema_type(get_args(typ)[0])
            }

        if origin is dict:
            return {
                "type": "object",
                "additionalProperties": self._infer_json_schema_type(get_args(typ)[1] if get_args(typ) else Any)
            }

        # Primitive mapping
        primitive_map = {
            str: "string",
            int: "integer",
            float: "number",
            bool: "boolean",
            datetime.date: "string",  # ISO 8601 date format
            datetime.datetime: "string",  # ISO 8601 datetime format
        }
        return {"type": primitive_map.get(typ, "string")}  # Default to string for unknown types


    def dict(self)-> dict:
        return {
            "type": "function",
            "function":
            {
                "name": self.name,
                "description": self.description,
                "parameters": {
                    "type": "object",
                    "properties": {
                        param["name"]: param["schema"]
                        for param in self.parameters
                    },
                    "required": [
                        param["name"]
                        for param in self.parameters
                        if param["required"]
                    ],
                    "additionalProperties": False
                }
            }
        }

    def __call__(self, *args, **kwargs):
        return self.func(*args, **kwargs)

    def __repr__(self):
        return f"<Tool name={self.name} description={self.description}>"


def tool(func=None, name:str=None, description:str=None):
    '''
    Decorator to wrap a function as a Tool instance.
    '''
    def wrapper(f):
        @wraps(f)
        def wrapped(*args, **kwargs):
            return f(*args, **kwargs)
        return Tool(f, name=name, description=description)
    return wrapper(func) if func is not None else wrapper