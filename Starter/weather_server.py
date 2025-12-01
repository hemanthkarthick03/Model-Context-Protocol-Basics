from fastmcp import FastMCP

mcp = FastMCP()

@mcp.tool(name="get_weather", description="Gets the current weather for a given city.")
def get_weather(city: str) -> str:
    """Gets the current weather for a given city."""

    return f"The current weather in {city} is sunny with a temperature of 25°C."

if __name__ == "__main__":
    mcp.run(transport="stdio")