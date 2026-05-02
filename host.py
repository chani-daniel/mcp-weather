import asyncio
import os
from contextlib import AsyncExitStack
from typing import Any

import google.generativeai as genai
from google.generativeai.types import content_types
from client import MCPClient
from dotenv import load_dotenv


import ssl
import httpx
import urllib3
# 1. ביטול אימות SSL ברמה הגלובלית של פייתון (משפיע על רוב הספריות הבסיסיות)
ssl._create_default_https_context = ssl._create_unverified_context

# 2. השתקת אזהרות בטרמינל על כך שמתבצעת גלישה ללא אימות
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# 3. הפאצ' שלך ל-httpx - הפעם גם לגרסה הסינכרונית וגם לאסינכרונית
_original_client = httpx.Client
class UnverifiedClient(_original_client):
    def __init__(self, *args, **kwargs):
        kwargs['verify'] = False
        super().__init__(*args, **kwargs)
httpx.Client = UnverifiedClient

_original_async_client = httpx.AsyncClient
class UnverifiedAsyncClient(_original_async_client):
    def __init__(self, *args, **kwargs):
        kwargs['verify'] = False
        super().__init__(*args, **kwargs)
httpx.AsyncClient = UnverifiedAsyncClient


import requests

# פאצ' לספריית requests (שבה גוגל משתמשת כעת)
_original_session_request = requests.Session.request

def unverified_session_request(self, *args, **kwargs):
    kwargs['verify'] = False
    return _original_session_request(self, *args, **kwargs)

requests.Session.request = unverified_session_request
# טעינת משתני הסביבה (קובץ .env)
load_dotenv()

# הגדרת המפתח של ג'מיני
#genai.configure(api_key=os.environ.get("GEMINI_API_KEY"))
genai.configure(api_key=os.environ.get("GEMINI_API_KEY"), transport="rest")

# פונקציית עזר שמנקה שדות שג'מיני לא מכיר מהסכמה (כמו 'title')
def clean_schema(schema: Any) -> Any:
    if isinstance(schema, dict):
        return {k: clean_schema(v) for k, v in schema.items() if k != 'title'}
    elif isinstance(schema, list):
        return [clean_schema(item) for item in schema]
    return schema


class ChatHost:
    def __init__(self):
        self.mcp_clients: list[MCPClient] = [MCPClient("./weather_Israel.py")]
        self.tool_clients: dict[str, tuple[MCPClient, str]] = {}
        self.clients_connected = False
        self.exit_stack = AsyncExitStack()

    async def connect_mcp_clients(self):
        """Connect all configured MCP clients once."""
        if self.clients_connected:
            return

        for client in self.mcp_clients:
            if client.session is None:
                await client.connect_to_server()

        if not self.mcp_clients:
            raise RuntimeError("No MCP clients are connected")

        self.clients_connected = True

    async def get_available_tools(self) -> list[dict[str, Any]]:
        """Collect tools from all MCP clients and map them back to their owner."""
        await self.connect_mcp_clients()
        self.tool_clients = {}
        available_tools = []

        for client in self.mcp_clients:
            if client.session is None:
                print(f"Warning: MCP client {client.client_name} is not connected, skipping")
                continue

            try:
                response = await client.session.list_tools()
                for tool in response.tools:
                    safe_client_name = client.client_name.replace("-", "_")
                    exposed_name = f"{safe_client_name}__{tool.name}"
                    
                    if exposed_name in self.tool_clients:
                        raise RuntimeError(f"Duplicate tool name detected: {exposed_name}")

                    self.tool_clients[exposed_name] = (client, tool.name)
                    
                    # שימוש בפונקציית הניקוי שלנו לפני שמעבירים לג'מיני
                    safe_input_schema = clean_schema(tool.inputSchema)
                    
                    available_tools.append(
                        genai.types.FunctionDeclaration(
                            name=exposed_name,
                            description=f"[{client.client_name}] {tool.description}",
                            parameters=safe_input_schema
                        )
                    )
            except Exception as e:
                print(f"Warning: Failed to get tools from {client.client_name}: {str(e)}")
                continue

        if not available_tools:
            raise RuntimeError("No tools available from any MCP client")

        return available_tools

    async def process_query(self, query: str) -> str:
        """Process a query using Gemini and available tools"""
        available_tools = await self.get_available_tools()
        
        model = genai.GenerativeModel(
            model_name='gemini-1.5-pro-latest',
            tools=available_tools
        )
        
        chat = model.start_chat()
        final_text = []

        response = chat.send_message(query)

        while True:
            function_called = False
            
            for part in response.parts:
                if part.text:
                    final_text.append(part.text)
                
                if part.function_call:
                    function_called = True
                    tool_name = part.function_call.name
                    
                    tool_args = {}
                    for key, value in part.function_call.args.items():
                        tool_args[key] = value

                    if tool_name not in self.tool_clients:
                        raise RuntimeError(f"Unknown tool requested by model: {tool_name}")

                    client, original_tool_name = self.tool_clients[tool_name]
                    if client.session is None:
                        raise RuntimeError(f"MCP client {client.client_name} is not connected")

                    final_text.append(f"[מפעיל את הכלי {tool_name} עם הערכים: {tool_args}]")
                    
                    result = await client.session.call_tool(original_tool_name, tool_args)
                    
                    tool_result_content = ""
                    if result.content:
                        tool_result_content = result.content[0].text

                    response = chat.send_message(
                        content_types.Part.from_function_response(
                            name=tool_name,
                            response={"result": tool_result_content}
                        )
                    )
                    break 

            if not function_called:
                break

        return "\n".join(final_text)
    
    async def chat_loop(self):
        """Run an interactive chat loop"""
        print("\nGemini MCP Client Started!")
        print("Type your queries or 'quit' to exit.")
        
        while True:
            try:
                query = input("\nQuery: ").strip()
                
                if query.lower() == 'quit':
                    break
                
                response = await self.process_query(query)
                print("\n" + response)
                
            except Exception as e:
                print(f"\nchat_loop Error: {str(e)}")
                
    async def cleanup(self):
        """Clean up resources"""
        for client in reversed(self.mcp_clients):
            await client.cleanup()
        await self.exit_stack.aclose()


async def main():
    host = ChatHost()
    try:
        await host.chat_loop()
    finally:
        await host.cleanup()
        
if __name__ == "__main__":
    asyncio.run(main())