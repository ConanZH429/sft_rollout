from .swe_tools import SWETool
from .opencode_tools import OpenCodeTools

def get_tools(tools_config):
    if tools_config.tool_name == "swe_tools":
        return SWETool.get_tool_descriptions_from_names(tools_config.tools)
    elif tools_config.tool_name == "opencode_tools":
        return OpenCodeTools.get_tool_descriptions_from_names(tools_config.tools)