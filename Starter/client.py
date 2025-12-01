from langchain_mcp_adapters.client import MultiServerMCPClient
from langchain.agents import create_agent
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
import asyncio
from rich import print
import os
import sys
import warnings
from dotenv import load_dotenv

load_dotenv()

async def main():
    # Get the directory where this script is located
    script_dir = os.path.dirname(os.path.abspath(__file__))
    
    client = MultiServerMCPClient({
        "math": {
            "command" : "python",
            "args": [os.path.join(script_dir, "mcp_server.py")],
            "transport": "stdio",
        },
        "weather": {
            "command" : "python",
            "args": [os.path.join(script_dir, "weather_server.py")],
            "transport": "stdio",
        }
    })

    tools = await client.get_tools()

    print("\n=== LOADED MCP TOOLS ===")
    for i, tool in enumerate(tools, 1):
        print(f"\n{i}. {tool.name}")
        print(f"   Description: {tool.description}")
    
    print(f"\nTotal tools loaded: {len(tools)}")


    # Get API token from environment variable
    hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")
    if not hf_token:
        print("Error: HUGGINGFACEHUB_API_TOKEN not found in environment variables")
        

    print("Hugging Face API Token found. Proceeding...")

    # Initialize endpoint
    llm = HuggingFaceEndpoint(
        repo_id="meta-llama/Meta-Llama-3.1-8B-Instruct",
        huggingfacehub_api_token=hf_token,
        task="text-generation",
        max_new_tokens=512,
        temperature=0.7
    )

    # Fix: Use llm=endpoint (not endpoint=endpoint)
    llm = ChatHuggingFace(llm=llm)

    res = llm.invoke("You are a helpful assistant that can use tools to answer user queries.")
    print(res)
    
if __name__ == "__main__":
    asyncio.run(main())