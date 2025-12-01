from fastmcp import FastMCP

mcp = FastMCP()

@mcp.tool(name="greet_user", description="Greets the user with a personalized message.")
def greet_user(name: str) -> str:
    ''' Greets the user with a personalized message. '''
    return f"Hello, {name}! Welcome to the MCP server."

@mcp.tool(name="add_numbers", description="Adds two numbers and returns the result.")
def add_numbers(a: int, b: int) -> int:
    """
    Adds two numbers and returns the result.

    args:
        a (int): The first number.
        b (int): The second number.

    returns:
        int: The sum of the two numbers.
    """
    return a + b

if __name__ == "__main__":
    mcp.run(transport="stdio")