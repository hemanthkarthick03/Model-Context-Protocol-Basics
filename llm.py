from langchain_huggingface import HuggingFaceEndpoint, ChatHuggingFace
from langchain_core.messages import HumanMessage
from rich import print
from dotenv import load_dotenv
import os

load_dotenv()

hf_token = os.getenv("HUGGINGFACEHUB_API_TOKEN")

# Initialize endpoint
base_llm = HuggingFaceEndpoint(
    repo_id="meta-llama/Llama-3.2-3B-Instruct",
    huggingfacehub_api_token=hf_token,
    task="text-generation",
    max_new_tokens=512,
    temperature=0.7
)


# Fix: Use llm=endpoint (not endpoint=endpoint)
llm = ChatHuggingFace(llm=llm)

message = HumanMessage(content="Hi")
res = llm.invoke([message])
print(res.content)
