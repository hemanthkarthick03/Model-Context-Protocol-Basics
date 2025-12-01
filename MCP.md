## MCP + FastMCP + LangGraph + Google ADK Cheatsheet

This cheatsheet focuses on practical patterns you’ll use in production with **FastMCP**, **LangGraph**, and **Google ADK**.

---

### 1. MCP Fundamentals (Mental Model)

- **What MCP is**: A protocol that standardizes how LLM-based agents call external capabilities ("tools") over a well-defined JSON-RPC–style interface.
- **Why it was created**: To avoid every vendor inventing its own custom tool/plugin format and transport, and to make tools reusable across clients (LangGraph, OpenAI, Claude, custom apps, etc.).
- **Key idea**: MCP servers expose tools, resources, and prompts. MCP clients (agents, IDEs, apps) discover and call them via the protocol.

Core concepts:

- **Server** – process exposing tools/resources over MCP (e.g., FastMCP script).
- **Client** – app/agent that connects to servers (e.g., `MultiServerMCPClient` in LangGraph).
- **Transport** – how bytes move (stdio, HTTP, websockets).
- **Schema** – JSON Schema used to describe tool inputs/outputs.

---

### 2. Protocol Internals: Requests, Responses, Sessions

- **JSON-RPC style**:
	- Request: `{ "jsonrpc": "2.0", "id": 1, "method": "tools.call", "params": {...} }`
	- Response: `{ "jsonrpc": "2.0", "id": 1, "result": {...} }` or `"error"`.
- **Sessions**:
	- Client opens a session, initializes, lists tools/resources, then issues calls.
	- Session may maintain state (auth, negotiated options, etc.).
- **Flows in practice**:
	1. Client connects to server (e.g., start process via stdio).
	2. `initialize` → server advertises capabilities.
	3. `tools/list` → discover available tools.
	4. `tools/call` → execute tool with JSON arguments.

Production tip:

- Treat **tool calls as remote procedure calls**: add timeouts, retries, and observability around them inside your agent orchestration (LangGraph) rather than burying all logic inside the tools.

---

### 3. MCP Components: Tools, Resources, Prompts, Messages

- **Tools**: Functions you want the LLM to call.
	- Defined with metadata (name, description, JSON schema for params).
	- Executed synchronously or asynchronously.
- **Resources**: Read-only or navigable content (files, docs, DB rows) exposed via URIs.
- **Prompts**: Reusable, parameterized prompt templates exposed by the server.
- **Messages**: Structured communication between client and server (requests, responses, notifications).

FastMCP simplifies this with decorators:

```python
from fastmcp import FastMCP

mcp = FastMCP()

@mcp.tool(name="add_numbers", description="Adds two integers.")
def add_numbers(a: int, b: int) -> int:
		return a + b

if __name__ == "__main__":
		mcp.run(transport="stdio")
```

---

### 4. Security Model: Permissions & Sandboxing

Key principles:

- **Least privilege**: Each MCP server should only see the data and systems it strictly needs (specific DB/schema, specific folders, specific APIs).
- **Separation of concerns**: Run sensitive tools in *separate* MCP servers, and connect them conditionally.
- **Auth & secrets**:
	- Never hardcode API keys; inject via env (`.env`) or a secret manager.
	- Servers should validate all inputs and outputs via schemas.
- **Human-in-the-loop for dangerous tools**:
	- For write/delete/financial operations, require explicit user confirmation in the client layer (LangGraph UI / application code).

Practical pattern with FastMCP:

- Wrap any sensitive operation (file write, DB update, API mutation) in a single, well-documented tool with narrow scope and explicit parameters.

---

### 5. Transports: stdio, HTTP, WebSockets

- **stdio (most common for local dev and LangGraph)**
	- Pros: simple, robust, no extra network config.
	- Good for: local tools, CLIs, per-request spawned workers.

	```python
	if __name__ == "__main__":
			mcp.run(transport="stdio")
	```

- **HTTP / streamable-http**
	- Pros: easy to host remotely, works with serverless / containerized MCP.
	- Use when: tools need to be shared across teams / regions.

- **WebSockets**
	- Pros: bidirectional, better for long-lived sessions and streaming.
	- Use when: heavy streaming tools (logs, monitoring, long jobs).

Rule of thumb:

- For **local dev & tutorials** → stdio.
- For **shared internal tools** → HTTP.
- For **highly interactive, streaming workloads** → WebSockets.

---

### 6. Schema System: JSON Schema & Validation

- MCP uses **JSON Schema** to describe tool parameters and sometimes outputs.
- FastMCP infers schemas from Python type hints.

Design tips:

- Prefer explicit types: `int`, `float`, `Literal[...]`, `Enum`, `TypedDict` or `pydantic` models.
- Use **narrow allowed values** for critical parameters (e.g., `Literal["read", "write"]`).
- Validate invariants inside tool body as a second line of defense.

Example with more structured input:

```python
from typing import Literal
from fastmcp import FastMCP

mcp = FastMCP()

@mcp.tool(name="get_weather", description="Get current weather for a city.")
def get_weather(city: str, units: Literal["metric", "imperial"] = "metric") -> str:
		# Call real API here, this is a stub
		return f"Weather in {city} is 25° ({units})."
```

---

### 7. Tool Execution Model: Sync vs Async, Errors

- Tools can be **sync** or **async** (FastMCP handles both).
- The MCP client (e.g., LangGraph) sees them as RPC calls with:
	- **Timeouts** – configure in the client or graph.
	- **Retries** – handle transient network or rate-limit errors.
	- **Error surfaces** – tool errors are serialized back as error responses.

Patterns for robust tools:

- **Wrap external calls** (HTTP, DB) in try/except and return structured error info.
- Use **idempotent** designs when possible (so retries are safe).
- Avoid long CPU-bound work inside tools; offload to background jobs and expose a "check status" tool.

---

### 8. Resource Streaming & Large Content

- MCP supports **streamed resources** for large files / datasets.
- Instead of returning one giant payload, the server can:
	- Return metadata + chunked content.
	- The client iterates over chunks.

Design guidelines:

- For large documents, expose:
	- `list_documents`
	- `get_document_metadata(id)`
	- `stream_document_chunks(id, chunk_size)`
- Let the **agent do retrieval and summarization**, not the tool itself.

---

### 9. Sessions & Stateful Workflows

- MCP sessions can hold:
	- Auth context (user, tenant).
	- Cached connections (DB pools, API clients).
	- Per-session configuration (feature flags).

Patterns:

- **Per-user session**: one session per end-user for auditability.
- **Per-task session**: one session per workflow (e.g., "ETL job run").
- Use LangGraph’s **state** to orchestrate multiple MCP calls across a workflow.

---

### 10. FastMCP Quick Reference

**Basic server skeleton**

```python
from fastmcp import FastMCP

mcp = FastMCP()

@mcp.tool
def greet(name: str) -> str:
		"""Greet a user by name."""
		return f"Hello, {name}!"

if __name__ == "__main__":
		mcp.run(transport="stdio")
```

**Multiple tools in one server**

```python
@mcp.tool
def add(a: int, b: int) -> int:
		return a + b

@mcp.tool
def multiply(a: int, b: int) -> int:
		return a * b
```

---

### 11. Using FastMCP Servers from LangGraph

**1) Start from a MultiServerMCPClient**

```python
from langchain_mcp_adapters.client import MultiServerMCPClient
from langgraph.prebuilt import create_react_agent
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from dotenv import load_dotenv
import os, asyncio

load_dotenv()

async def main():
		script_dir = os.path.dirname(os.path.abspath(__file__))

		client = MultiServerMCPClient({
				"math": {
						"command": "python",
						"args": [os.path.join(script_dir, "mcp_server.py")],
						"transport": "stdio",
				},
				"weather": {
						"command": "python",
						"args": [os.path.join(script_dir, "weather_server.py")],
						"transport": "stdio",
				},
		})

		tools = await client.get_tools()

		hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")
		base_llm = HuggingFaceEndpoint(
				repo_id="meta-llama/Meta-Llama-3.1-8B-Instruct",
				huggingfacehub_api_token=hf_token,
				task="text-generation",
				max_new_tokens=512,
				temperature=0.7,
		)

		llm = ChatHuggingFace(llm=base_llm)

		agent = create_react_agent(
				llm,
				tools,
		)

		prompt = "What is 15+27? Also, weather in NYC?"
		result = await agent.ainvoke({
				"messages": [{"role": "user", "content": prompt}],
		})

		print(result["messages"][-1]["content"])

if __name__ == "__main__":
		asyncio.run(main())
```

Key production tips:

- Use **absolute paths** for `args` when launching MCP servers.
- Consider **one MCP client per request** for isolation, or a shared long-lived client for performance (with proper cleanup).

---

### 12. LangGraph Agent Cheatsheet (Non-MCP Tools)

Minimal LangGraph agent with a simple tool:

```python
from langchain_core.tools import tool
from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain.agents import create_agent
from dotenv import load_dotenv
import os

load_dotenv()

hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")
base_llm = HuggingFaceEndpoint(
		repo_id="meta-llama/Llama-3.2-3B-Instruct",
		huggingfacehub_api_token=hf_token,
		task="text-generation",
		max_new_tokens=512,
		temperature=0.7,
)
llm = ChatHuggingFace(llm=base_llm)

@tool
def get_current_time() -> str:
		"""Get the current time."""
		from datetime import datetime
		return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

tools = [get_current_time]
llm_with_tools = llm.bind_tools(tools)
agent = create_agent(model=llm_with_tools, tools=tools)

result = agent.invoke({
		"messages": [{"role": "user", "content": "What is the current time?"}],
})
print(result)
```

Common pitfalls:

- Passing a raw string instead of `{"messages": [...]}` to `invoke`.
- Forgetting to bind tools: always call `llm.bind_tools(tools)`.

---

### 13. Google ADK + MCP / LangGraph Integration

You have `google-adk` and `google-genai` installed; the typical pattern is:

1. **Wrap Google models as tools or LLMs**.
2. **Expose them via MCP or call directly from LangGraph**.

#### 13.1. Using Google ADK as an LLM in LangGraph

Skeleton (conceptual):

```python
from google import genai
from langchain_core.language_models import BaseChatModel

client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

class GoogleChatModel(BaseChatModel):
		def _generate(self, messages, stop=None, **kwargs):
				text = "".join(m.content for m in messages)
				resp = client.models.generate_content(
						model="gemini-2.0-flash",  # example
						contents=text,
				)
				return self._create_chat_result(resp.text)

# Then plug GoogleChatModel into LangGraph instead of HuggingFaceEndpoint
```

**Production tips**:

- Centralize **rate limiting and retries** for Google APIs (middleware or helper functions).
- Wrap critical Google calls as **MCP tools** if you want them to be reusable by multiple clients (not just this LangGraph app).

#### 13.2. Exposing Google ADK actions via FastMCP

Example: Google-based summarization tool as an MCP tool:

```python
from fastmcp import FastMCP
from google import genai
import os

mcp = FastMCP()
client = genai.Client(api_key=os.getenv("GOOGLE_API_KEY"))

@mcp.tool(name="google_summarize", description="Summarize text using a Google model.")
def google_summarize(text: str) -> str:
		resp = client.models.generate_content(
				model="gemini-2.0-flash",  # example
				contents=text,
		)
		return resp.text

if __name__ == "__main__":
		mcp.run(transport="stdio")
```

This tool can now be consumed by any MCP-aware client (LangGraph, other agents, IDEs).

---

### 14. Production Tricks & Best Practices

- **Logging & tracing**
	- Log one line per tool call (name, duration, success/fail, key params).
	- In LangGraph, use callbacks / observers to trace flows through the graph.

- **Timeouts**
	- Set timeouts on both MCP server side (for external APIs) and client side (LangGraph node or tool wrapper).

- **Circuit breakers**
	- If a particular MCP server is failing repeatedly, temporarily disable those tools and fall back to other strategies.

- **Schema-first design**
	- Think about your tool’s JSON schema first; code second. This keeps tools reusable across different LLM vendors.

- **Versioning**
	- For breaking changes, publish a new tool name (e.g., `get_weather_v2`) or a new MCP server entry.

---

### 15. Quick Checklist

- [ ] MCP server written with FastMCP, tools annotated and typed.
- [ ] Server runs with `mcp.run(transport="stdio")` (or HTTP/WebSockets if needed).
- [ ] Client (LangGraph) uses `MultiServerMCPClient` with **absolute paths** and `await client.get_tools()`.
- [ ] LLM configured via env-based secrets (HuggingFace / Google / others).
- [ ] Agent created with correct call pattern: `agent.invoke({"messages": [...]})`.
- [ ] Sensitive tools gated by human approval or strong validation.
- [ ] Logging, timeouts, and basic retries in place.

This file is meant to be a living reference—add your own project-specific patterns as you iterate.

---

## Google ADK (Google AI Developer Kit) Cheatsheet

This section focuses specifically on **Google ADK / Google GenAI** usage patterns, with concrete code snippets you can adapt.

### 1. Core Concepts

- **Client**: Entry point to Google’s generative models (Gemini, etc.).
- **Model**: Identified by a string like `"gemini-2.0-flash"`.
- **Content**: Text, images, or multi-modal input provided to the model.
- **Tools** (functions): Structured functions the model can call, similar to LangChain tools / MCP tools.

In this cheatsheet we’ll focus on **Python** usage.

---

### 2. Basic Setup

#### 2.1 Install & Import

Packages are already installed in this repo (see notebook kernel info), but generally you need:

```bash
pip install google-adk google-genai
```

Typical imports:

```python
from google import genai
import os
from dotenv import load_dotenv

load_dotenv()
```

#### 2.2 Create a Client

```python
api_key = os.getenv("GOOGLE_API_KEY")
if not api_key:
	raise RuntimeError("GOOGLE_API_KEY not set in environment or .env")

client = genai.Client(api_key=api_key)
```

> Tip: Keep the client as a singleton in your app; reuse across requests.

---

### 3. Text Generation with Gemini

#### 3.1 Simple Prompt → Text

```python
response = client.models.generate_content(
	model="gemini-2.0-flash",  # or another available model
	contents="Explain Model Context Protocol (MCP) in simple terms.",
)

print(response.text)
```

#### 3.2 Multi-turn Chat Style

```python
messages = [
	{"role": "user", "content": "You are a helpful assistant"},
	{"role": "user", "content": "Summarize MCP in 3 bullet points."},
]

response = client.models.generate_content(
	model="gemini-2.0-flash",
	contents=messages,
)

print(response.text)
```

Production tips:

- Use **short, explicit system instructions** in the first message.
- Limit output size with settings if your workload is latency-sensitive.

---

### 4. JSON / Structured Output

#### 4.1 Ask for JSON by Instruction

```python
prompt = """
Return a JSON object with fields:
- "summary": string
- "key_points": list of strings

Text: Model Context Protocol standardizes tools for LLMs...
"""

response = client.models.generate_content(
	model="gemini-2.0-flash",
	contents=prompt,
)

print(response.text)  # parse as JSON with json.loads if valid
```

#### 4.2 Safer Pattern: Validate Output

```python
import json

try:
	data = json.loads(response.text)
except json.JSONDecodeError:
	# fallback: re-ask, or log error
	data = {"summary": response.text, "key_points": []}
```

Best practice:

- For critical flows, validate keys/types and fall back if malformed.

---

### 5. Function Calling / Tool Use (Google ADK)

You can define **tools** (functions) that the model can call, similar to LangChain tools.

Conceptual example:

```python
def get_current_time() -> str:
	from datetime import datetime
	return datetime.now().isoformat()

tools = [
	{
		"name": "get_current_time",
		"description": "Get the current ISO timestamp.",
		"parameters": {
			"type": "object",
			"properties": {},
			"required": [],
		},
	}
]

response = client.models.generate_content(
	model="gemini-2.0-flash",
	contents="What time is it now? You can call tools.",
	tools=tools,
)

# Pseudo-handling of tool calls depending on ADK version
for part in response.candidates[0].content.parts:
	if part.function_call:
		# Inspect function name and arguments
		fn_name = part.function_call.name
		if fn_name == "get_current_time":
			result = get_current_time()
			# Send result back in a follow-up call if needed
```

Note:

- Exact tool-calling surface can vary by ADK version; check the `google-adk` docs for the latest function-calling API.

---

### 6. Using Google ADK as an LLM inside LangGraph

Pattern: create a small adapter class that implements the minimal chat model interface you need, then plug it into LangGraph instead of HuggingFace.

```python
from google import genai
from langchain_core.language_models import BaseChatModel
from langchain_core.messages import AIMessage, HumanMessage
from typing import List
import os


class GoogleChatModel(BaseChatModel):
	def __init__(self, model_name: str = "gemini-2.0-flash"):
		api_key = os.getenv("GOOGLE_API_KEY")
		if not api_key:
			raise RuntimeError("GOOGLE_API_KEY not set")
		self.client = genai.Client(api_key=api_key)
		self.model_name = model_name

	def _generate(self, messages: List[HumanMessage], stop=None, **kwargs):
		text = "\n".join(m.content for m in messages)
		resp = self.client.models.generate_content(
			model=self.model_name,
			contents=text,
		)
		return self._create_chat_result(resp.text)

	async def _agenerate(self, messages: List[HumanMessage], stop=None, **kwargs):
		# Simple async wrapper
		import asyncio

		loop = asyncio.get_running_loop()
		return await loop.run_in_executor(None, self._generate, messages, stop)


# Usage with LangGraph
from langchain_core.tools import tool
from langchain.agents import create_agent


@tool
def get_current_time() -> str:
	from datetime import datetime
	return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

tools = [get_current_time]
llm = GoogleChatModel()
llm_with_tools = llm.bind_tools(tools)
agent = create_agent(model=llm_with_tools, tools=tools)

result = agent.invoke({
	"messages": [{"role": "user", "content": "What is the current time?"}],
})
print(result)
```

Key points:

- The adapter centralizes Google-specific logic.
- You can swap HuggingFace ↔ Google just by swapping LLM construction.

---

### 7. Exposing Google ADK Models as MCP Tools (via FastMCP)

This pattern lets any MCP client (LangGraph, IDEs, other agents) use Google models through a standard MCP interface.

```python
from fastmcp import FastMCP
from google import genai
import os

mcp = FastMCP()


def _get_genai_client() -> genai.Client:
	api_key = os.getenv("GOOGLE_API_KEY")
	if not api_key:
		raise RuntimeError("GOOGLE_API_KEY not set")
	return genai.Client(api_key=api_key)


@mcp.tool(name="google_summarize", description="Summarize text using a Google Gemini model.")
def google_summarize(text: str) -> str:
	client = _get_genai_client()
	resp = client.models.generate_content(
		model="gemini-2.0-flash",
		contents=f"Summarize this text in 3 bullet points:\n\n{text}",
	)
	return resp.text


if __name__ == "__main__":
	mcp.run(transport="stdio")
```

Then, in your LangGraph / MCP client, you just treat `google_summarize` like any other MCP tool.

---

### 8. Best Practices for Production

- **Secrets**
  - Store `GOOGLE_API_KEY` in `.env` or a secret manager.
  - Never log the API key; redact it in logs.

- **Rate limiting & retries**
  - Wrap calls in retry logic for transient 5xx/429 errors.
  - For workflows, centralize retry policy rather than duplicating in every tool.

- **Cost controls**
  - Prefer cheaper/faster models (e.g., `gemini-2.0-flash`) for exploratory flows.
  - Use smaller `max_output_tokens` and concise prompts.

- **Observability**
  - Log: model name, token usage (if exposed), latency, and high-level prompt type.
  - For sensitive tasks, log *only* metadata, not raw user content.

- **Safety**
  - If using tool calling, place guardrails on what tools can do (esp. when combined with MCP tools that touch external systems).

---

### 9. Quick Google ADK Checklist

- [ ] `GOOGLE_API_KEY` configured in environment.
- [ ] Single shared `genai.Client` instance per process.
- [ ] Clear choice of model (e.g., `gemini-2.0-flash` vs higher-quality models).
- [ ] Structured output validated where required.
- [ ] Retry + timeout logic around API calls.
- [ ] (Optional) Exposed critical Google actions as tools (LangChain / MCP / ADK tools).

Use this section as your go-to reference when wiring Google models into LangGraph agents or MCP tools.
