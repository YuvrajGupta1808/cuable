import os
import asyncio
import json
import subprocess
import signal
import sys
from pathlib import Path
from datetime import datetime
from typing import List, Dict, Any, Optional
from contextlib import asynccontextmanager
from dotenv import load_dotenv
from computer import Computer
from agent import ComputerAgent
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel
import uvicorn
import google.generativeai as genai
import logging

# Set up logging for debug
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables from .env file
print("🔧 DEBUG: Loading environment variables...")
load_dotenv()
print("✅ DEBUG: Environment variables loaded")

# Configure Gemini API
print("🔧 DEBUG: Configuring Gemini API...")
GEMINI_API_KEY = os.getenv("GEMINI_API_KEY")
print(f"🔧 DEBUG: GEMINI_API_KEY found: {'Yes' if GEMINI_API_KEY else 'No'}")
if GEMINI_API_KEY:
    genai.configure(api_key=GEMINI_API_KEY)
    print("✅ DEBUG: Gemini API configured successfully")
else:
    print("⚠️ DEBUG: GEMINI_API_KEY not found in environment variables")

# Global agent instance and process tracking
web_agent = None
active_processes = []
cleanup_in_progress = False

def signal_handler(signum, frame):
    """Handle Ctrl+C (SIGINT) to gracefully cleanup all processes"""
    global cleanup_in_progress, active_processes, web_agent
    
    if cleanup_in_progress:
        print("\n🔄 Cleanup already in progress...")
        return
        
    cleanup_in_progress = True
    print(f"\n🛑 Received signal {signum} (Ctrl+C). Cleaning up all processes...")
    
    try:
        # Kill all tracked processes
        for process_info in active_processes:
            try:
                process = process_info.get('process')
                name = process_info.get('name', 'Unknown')
                
                if process and process.poll() is None:  # Process is still running
                    print(f"🔄 Terminating {name} (PID: {process.pid})...")
                    process.terminate()
                    
                    # Wait a bit for graceful termination
                    try:
                        process.wait(timeout=3)
                        print(f"✅ {name} terminated gracefully")
                    except subprocess.TimeoutExpired:
                        print(f"⚠️ Force killing {name}...")
                        process.kill()
                        process.wait()
                        print(f"✅ {name} force killed")
                        
            except Exception as e:
                print(f"❌ Error terminating process {name}: {e}")
        
        # Clear the process list
        active_processes.clear()
        
        # Cleanup web agent
        if web_agent:
            print("🔄 Disconnecting web agent...")
            try:
                # Run the async disconnect in a new event loop if needed
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                loop.run_until_complete(web_agent.disconnect())
                loop.close()
                print("✅ Web agent disconnected")
            except Exception as e:
                print(f"⚠️ Error disconnecting web agent: {e}")
        
        print("✅ Cleanup completed. Exiting...")
        
    except Exception as e:
        print(f"❌ Error during cleanup: {e}")
    finally:
        sys.exit(0)

# Register the signal handler
signal.signal(signal.SIGINT, signal_handler)
signal.signal(signal.SIGTERM, signal_handler)

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    print("🚀 DEBUG: FastAPI lifespan startup beginning...")
    global web_agent
    print("🔧 DEBUG: Starting Web App Agent API...")
    print("🔧 DEBUG: Creating WebAppAgent instance...")
    web_agent = WebAppAgent()
    print("🔧 DEBUG: Initializing WebAppAgent...")
    await web_agent.initialize()
    print("✅ DEBUG: WebAppAgent initialized successfully")
    yield
    # Shutdown
    print("🛑 DEBUG: FastAPI lifespan shutdown beginning...")
    print("🔧 DEBUG: Shutting down Web App Agent API...")
    if web_agent:
        print("🔧 DEBUG: Disconnecting web_agent...")
        try:
            await web_agent.disconnect()
            print("✅ DEBUG: Web_agent disconnected")
        except Exception as e:
            print(f"⚠️ DEBUG: Error disconnecting web_agent: {e}")
    else:
        print("⚠️ DEBUG: No web_agent to disconnect")
    
    # Final cleanup of any remaining processes
    global active_processes
    if active_processes:
        print("🔄 DEBUG: Final cleanup of remaining processes...")
        for process_info in active_processes:
            try:
                process = process_info.get('process')
                name = process_info.get('name', 'Unknown')
                if process and hasattr(process, 'poll') and process.poll() is None:
                    process.terminate()
                    print(f"✅ DEBUG: Terminated {name}")
            except Exception as e:
                print(f"⚠️ DEBUG: Error in final cleanup: {e}")
        active_processes.clear()
    
    print("✅ DEBUG: FastAPI lifespan shutdown complete")

app = FastAPI(title="Web App Agent API", version="1.0.0", lifespan=lifespan)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5173"],  # Frontend URL
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Pydantic models for request/response
class ChatMessage(BaseModel):
    content: str

class ChatResponse(BaseModel):
    response: str
    timestamp: str

class CreateAppRequest(BaseModel):
    description: str
    project_name: str

class CreateAppResponse(BaseModel):
    project_path: str
    setup_result: str
    vscode_result: str
    code_response: str
    success: bool
    error: Optional[str] = None

class GeminiOrchestrator:
    """Gemini API wrapper that orchestrates the flow: Gemini → CUA Agent → Droid CLI"""
    
    def __init__(self):
        print("🔧 DEBUG: GeminiOrchestrator.__init__() called")
        print(f"🔧 DEBUG: GEMINI_API_KEY available: {'Yes' if GEMINI_API_KEY else 'No'}")
        
        if GEMINI_API_KEY:
            print("🔧 DEBUG: Creating GenerativeModel with 'gemini-2.5-flash-lite'...")
            self.model = genai.GenerativeModel('gemini-2.5-flash-lite')
            print("✅ DEBUG: GenerativeModel created successfully")
        else:
            print("⚠️ DEBUG: No GEMINI_API_KEY, model set to None")
            self.model = None
            
        print("✅ DEBUG: GeminiOrchestrator.__init__() completed")
        
    async def process_with_orchestration(self, user_input: str, web_agent: 'WebAppAgent') -> str:
        """
        Orchestrate the flow: Gemini analyzes → CUA executes → Droid writes code
        """
        print(f"\n🧠 GEMINI ORCHESTRATION DEBUG")
        print(f"=" * 60)
        print(f"📝 User Input: {user_input}")
        
        try:
            if not self.model:
                print(f"⚠️ Gemini not available, falling back to CUA")
                # Fallback to CUA with simplified approach
                return await web_agent.process_user_request(user_input)
            
            # Step 1: Gemini analyzes the user input and creates simple React + Tailwind instructions
            gemini_prompt = f"""
            You are an AI orchestrator for React + Tailwind development. Analyze user requests and create simple, clear instructions.
            
            User request: "{user_input}"
            
            CRITICAL RULES:
            1. If the request involves creating, writing, or modifying ANY code/files/applications → set type to "code"
            2. If the request is just asking questions or needs information → set type to "chat"
            3. ONLY Droid CLI creates files - keep instructions simple and focused
            
            For CODE requests:
            - Set type to "code"
            - Create SIMPLE droid_instructions focused on React + Tailwind
            - Do NOT provide cua_instructions (leave empty)
            - Keep instructions clear and concise
            
            For CHAT requests:
            - Set type to "chat" 
            - Provide cua_instructions for information/guidance
            - Leave droid_instructions empty
            
            Examples of CODE requests: "create a landing page", "build a button", "make a navbar", "create a form"
            Examples of CHAT requests: "what is React?", "explain Tailwind", "how do hooks work?"
            
            SIMPLE DROID INSTRUCTIONS FORMAT:
            "Create a [component type] using React and Tailwind CSS. Make it [simple description]. Use modern React patterns and responsive Tailwind classes."
            
            Provide your response in this JSON format:
            {{
                "type": "chat" or "code",
                "cua_instructions": "instructions for CUA (only for chat type)",
                "droid_instructions": "simple React + Tailwind instructions for Droid CLI (only for code type)",
                "reasoning": "why you chose this approach"
            }}
            """
            
            print(f"🤖 Sending prompt to Gemini...")
            # Get Gemini's analysis
            gemini_response = self.model.generate_content(gemini_prompt)
            gemini_text = gemini_response.text
            print(f"📥 Gemini Raw Response: {gemini_text[:300]}...")
            
            # Try to parse JSON response
            try:
                analysis = json.loads(gemini_text)
                print(f"✅ JSON Parsed Successfully:")
                print(f"   Type: {analysis.get('type', 'unknown')}")
                print(f"   CUA Instructions: {analysis.get('cua_instructions', 'none')[:100]}...")
                print(f"   Droid Instructions: {analysis.get('droid_instructions', 'none')[:100]}...")
                print(f"   Reasoning: {analysis.get('reasoning', 'none')}")
            except json.JSONDecodeError:
                print(f"❌ JSON parsing failed, defaulting to chat")
                # If JSON parsing fails, treat as regular chat
                analysis = {
                    "type": "chat",
                    "cua_instructions": user_input,
                    "reasoning": "JSON parsing failed, defaulting to chat"
                }
            
            print(f"=" * 60)
            
            # Step 2: Execute based on Gemini's analysis
            if analysis["type"] == "chat":
                print(f"💬 EXECUTING: Chat mode - CUA only")
                # Regular chat - use CUA agent
                return await web_agent.process_user_request(analysis["cua_instructions"])
                
            elif analysis["type"] == "code":
                print(f"💻 EXECUTING: Code mode - DROID CLI ONLY (NO CUA)")
                # Code writing - use Droid CLI ONLY, completely bypass CUA
                
                if "droid_instructions" in analysis and analysis["droid_instructions"]:
                    print(f"🚀 Running ONLY Droid CLI - bypassing CUA completely...")
                    # Execute ONLY with Droid CLI - no CUA involvement
                    droid_response = await web_agent.run_droid_command_for_code(analysis["droid_instructions"])
                    return f"**💻 Droid CLI Execution (CUA bypassed):**\n{droid_response}"
                else:
                    print(f"⚠️ No Droid instructions provided, creating simple Droid prompt...")
                    # Create a simple Droid prompt from user input
                    simple_droid_prompt = f"Create code for: {user_input}. Write the necessary files in VS Code."
                    droid_response = await web_agent.run_droid_command_for_code(simple_droid_prompt)
                    return f"**💻 Droid CLI Execution (Direct):**\n{droid_response}"
                    
            elif analysis["type"] == "app_creation":
                print(f"🏗️ EXECUTING: App creation mode")
                # Full app creation - this will be handled by the create_app endpoint
                return f"**🧠 Analysis:** {analysis['reasoning']}\n\n**💡 Recommendation:** Use the 'Create App' feature for full application development.\n\n**🤖 AI Guidance:**\n{await web_agent.process_user_request(analysis['cua_instructions'])}"
                
            else:
                print(f"❓ EXECUTING: Unknown type, defaulting to CUA")
                # Default fallback
                return await web_agent.process_user_request(user_input)
                
        except Exception as e:
            print(f"❌ GEMINI ORCHESTRATION ERROR: {e}")
            # Fallback to CUA agent
            print(f"🔧 DEBUG: Using fallback - CUA")
            return await web_agent.process_user_request(user_input)
    
    async def orchestrate_app_creation(self, app_description: str, project_name: str, web_agent: 'WebAppAgent') -> Dict[str, Any]:
        """
        Orchestrate app creation with Gemini analysis
        """
        try:
            if not self.model:
                # Fallback to direct creation
                return await web_agent.create_web_app(app_description, project_name)
            
            # Step 1: Gemini creates detailed specifications
            gemini_prompt = f"""
            You are an expert software architect. Create detailed specifications for this web application:
            
            Description: "{app_description}"
            Project Name: "{project_name}"
            
            Provide detailed specifications in JSON format:
            {{
                "enhanced_description": "enhanced and detailed description",
                "components": ["list of React components needed"],
                "features": ["list of key features"],
                "tech_stack": ["specific technologies to use"],
                "file_structure": ["files that need to be created"],
                "cua_instructions": "instructions for CUA agent about project planning",
                "droid_instructions": "specific code writing instructions for Droid CLI"
            }}
            """
            
            gemini_response = self.model.generate_content(gemini_prompt)
            
            try:
                specs = json.loads(gemini_response.text)
                enhanced_description = specs.get("enhanced_description", app_description)
                droid_instructions = specs.get("droid_instructions", "")
            except json.JSONDecodeError:
                enhanced_description = app_description
                droid_instructions = ""
            
            # Step 2: Create the app with enhanced specifications
            result = await web_agent.create_web_app(enhanced_description, project_name)
            
            # Step 3: Add Gemini's analysis to the response
            if isinstance(result, dict) and "code_response" in result:
                result["gemini_analysis"] = gemini_response.text
                result["enhanced_description"] = enhanced_description
            
            return result
            
        except Exception as e:
            print(f"Gemini app creation orchestration error: {e}")
            # Fallback to direct creation
            return await web_agent.create_web_app(app_description, project_name)

class WebAppAgent:
    def __init__(self):
        print("🔧 DEBUG: WebAppAgent.__init__() called")
        print("🔧 DEBUG: Creating Computer instance...")
        self.computer = Computer(
            os_type="linux",  # Changed to Linux as you mentioned
            provider_type="cloud",
            name="l-linux-rrsaprp4"
        )
        print("✅ DEBUG: Computer instance created")
        
        print("🔧 DEBUG: Initializing agent as None...")
        self.agent = None
        
        print("🔧 DEBUG: Creating GeminiOrchestrator...")
        self.gemini_orchestrator = GeminiOrchestrator()
        print("✅ DEBUG: GeminiOrchestrator created")
        
        print("🔧 DEBUG: Initializing message history...")
        self.messages_history = []
        self.max_context_messages = 10
        
        print("🔧 DEBUG: Setting desktop path...")
        self.desktop_path = Path.home() / "Desktop"
        print(f"✅ DEBUG: Desktop path set to: {self.desktop_path}")
        
        # Process tracking for cleanup
        self.tracked_processes = []
        
        print("✅ DEBUG: WebAppAgent.__init__() completed")
    
    def track_process(self, process, name: str):
        """Track a process for cleanup on Ctrl+C"""
        global active_processes
        process_info = {
            'process': process,
            'name': name,
            'pid': process.pid if hasattr(process, 'pid') else None
        }
        self.tracked_processes.append(process_info)
        active_processes.append(process_info)
        print(f"📝 Tracking process: {name} (PID: {process_info['pid']})")
    
    def cleanup_processes(self):
        """Cleanup all tracked processes"""
        print("🔄 Cleaning up tracked processes...")
        for process_info in self.tracked_processes:
            try:
                process = process_info.get('process')
                name = process_info.get('name', 'Unknown')
                
                if process and hasattr(process, 'poll') and process.poll() is None:
                    print(f"🔄 Terminating {name}...")
                    process.terminate()
                    try:
                        process.wait(timeout=2)
                        print(f"✅ {name} terminated")
                    except subprocess.TimeoutExpired:
                        process.kill()
                        print(f"⚠️ {name} force killed")
                        
            except Exception as e:
                print(f"❌ Error cleaning up {process_info.get('name', 'Unknown')}: {e}")
        
        self.tracked_processes.clear()
    
    def open_droid_cli_tool(self) -> str:
        """Tool function for CUA agent to open Droid CLI in Terminal"""
        print(f"🛠️ DEBUG: open_droid_cli_tool() called by CUA agent")
        
        try:
            # Use AppleScript to open Terminal and run droid
            applescript = '''
            tell application "Terminal"
                activate
                do script "droid"
            end tell
            '''
            
            print(f"🔧 DEBUG: Executing AppleScript to open Droid CLI...")
            result = subprocess.run(
                ["osascript", "-e", applescript],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            # Track the AppleScript process (though it completes quickly)
            self.track_process(result, "Droid CLI AppleScript")
            
            if result.returncode == 0:
                print(f"✅ DEBUG: Droid CLI tool executed successfully")
                return "SUCCESS: Droid CLI opened in Terminal. You can now type prompts in the Droid CLI interface."
            else:
                print(f"❌ DEBUG: Droid CLI tool failed: {result.stderr}")
                return f"ERROR: Failed to open Droid CLI - {result.stderr}"
                
        except Exception as e:
            print(f"❌ DEBUG: open_droid_cli_tool() error: {e}")
            return f"ERROR: Exception opening Droid CLI - {str(e)}"
    
    def send_to_droid_tool(self, prompt: str) -> str:
        """Tool function for CUA agent to send prompts to Droid CLI"""
        print(f"🛠️ DEBUG: send_to_droid_tool() called with: {prompt}")
        
        try:
            # Use AppleScript to send prompt to Terminal
            send_script = f'''
            tell application "Terminal"
                activate
                do script "{prompt}" in front window
            end tell
            '''
            
            print(f"🔧 DEBUG: Sending prompt to Droid CLI via tool...")
            result = subprocess.run(
                ["osascript", "-e", send_script],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                print(f"✅ DEBUG: Prompt sent to Droid CLI successfully via tool")
                return f"SUCCESS: Prompt '{prompt}' sent to Droid CLI"
            else:
                print(f"❌ DEBUG: Failed to send prompt via tool: {result.stderr}")
                return f"ERROR: Failed to send prompt to Droid CLI - {result.stderr}"
                
        except Exception as e:
            print(f"❌ DEBUG: send_to_droid_tool() error: {e}")
            return f"ERROR: Exception sending prompt to Droid CLI - {str(e)}"
    
    def open_dev_environment_tool(self, project_path: str = None, frontend_port: int = 5173) -> str:
        """Tool function for CUA agent to open Droid CLI FIRST, then VS Code and Firefox"""
        print(f"🛠️ DEBUG: open_dev_environment_tool() called")
        print(f"📁 Project path: {project_path}")
        print(f"🌐 Frontend port: {frontend_port}")
        
        try:
            # Use current directory if no project path provided
            if not project_path:
                project_path = os.getcwd()
            
            results = []
            
            # STEP 1: PRIORITY - Open Droid CLI FIRST
            print(f"🤖 PRIORITY: Opening Droid CLI first...")
            droid_result = self.open_droid_cli_tool()
            results.append(f"🤖 {droid_result}")
            
            # Wait for Droid CLI to load
            import time
            time.sleep(2)
            
            # Step 2: Open VS Code
            if os.path.exists(project_path):
                print(f"💻 Opening VS Code with project: {project_path}")
                subprocess.run(["code", project_path], check=True)
                results.append(f"✅ VS Code opened with project: {project_path}")
            else:
                subprocess.run(["code", "."], check=True)
                results.append(f"✅ VS Code opened with current directory")
            
            # Step 3: Open Firefox
            frontend_url = f"http://localhost:{frontend_port}"
            print(f"🦊 Opening Firefox with URL: {frontend_url}")
            
            firefox_script = f'''
            tell application "Firefox"
                activate
                open location "{frontend_url}"
            end tell
            '''
            
            try:
                firefox_result = subprocess.run(
                    ["osascript", "-e", firefox_script],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if firefox_result.returncode == 0:
                    results.append(f"✅ Firefox opened with URL: {frontend_url}")
                else:
                    # Fallback to default browser
                    subprocess.run(["open", frontend_url], check=True)
                    results.append(f"✅ Default browser opened with URL: {frontend_url}")
                    
            except Exception:
                # Fallback to default browser
                subprocess.run(["open", frontend_url], check=True)
                results.append(f"✅ Default browser opened with URL: {frontend_url}")
            
            results.append(f"")
            results.append(f"🎯 Development environment ready!")
            results.append(f"🤖 Droid CLI is open - you can now send prompts to create React + Tailwind code")
            results.append(f"💻 VS Code is ready for editing")
            results.append(f"🌐 Browser is ready at {frontend_url}")
            results.append(f"")
            results.append(f"💡 Next steps:")
            results.append(f"   1. Use Droid CLI to create React components with Tailwind")
            results.append(f"   2. Start frontend: cd frontend && npm run dev")
            results.append(f"   3. Start backend: cd backend && python main.py")
            
            return "\n".join(results)
            
        except Exception as e:
            error_msg = f"ERROR: Failed to open development environment - {str(e)}"
            print(f"❌ DEBUG: open_dev_environment_tool() error: {error_msg}")
            return error_msg
    
    async def test_droid_tools(self) -> str:
        """Test the Droid CLI tools directly"""
        print(f"🧪 DEBUG: Testing Droid CLI tools...")
        
        try:
            # Test opening Droid CLI
            print(f"🔧 DEBUG: Testing open_droid_cli_tool...")
            open_result = self.open_droid_cli_tool()
            print(f"📝 DEBUG: Open result: {open_result}")
            
            # Wait a moment
            await asyncio.sleep(2)
            
            # Test sending a prompt
            print(f"🔧 DEBUG: Testing send_to_droid_tool...")
            send_result = self.send_to_droid_tool("Hello Droid CLI!")
            print(f"📝 DEBUG: Send result: {send_result}")
            
            return f"Tool test results:\nOpen: {open_result}\nSend: {send_result}"
            
        except Exception as e:
            error_msg = f"Error testing Droid tools: {str(e)}"
            print(f"❌ DEBUG: test_droid_tools() error: {error_msg}")
            return error_msg
        
    async def initialize(self):
        """Initialize both CUA agent and check Droid CLI"""
        print("🔧 DEBUG: WebAppAgent.initialize() called")
        try:
            print("🔧 DEBUG: Starting computer.run()...")
            # Initialize CUA agent for chat responses
            await self.computer.run()
            print("✅ DEBUG: computer.run() completed")
            
            print("🔧 DEBUG: Creating ComputerAgent with custom Droid CLI tools...")
            self.agent = ComputerAgent(
                model="cua/anthropic/claude-haiku-4.5",  # CUA-routed model
                tools=[self.computer, self.open_droid_cli_tool, self.send_to_droid_tool, self.open_dev_environment_tool],
                max_trajectory_budget=5.0
            )
            
            print("✅ DEBUG: CUA Agent initialized successfully")
            
            print("🔧 DEBUG: Testing Droid CLI...")
            # Check if droid command is available for code writing
            await self._test_droid_cli()
            print("✅ DEBUG: Droid CLI test completed")
            
        except Exception as e:
            print(f"❌ DEBUG: Initialization error: {e}")
            print(f"⚠️ DEBUG: Initialization warning: {e}")
            # Continue anyway, will handle errors in individual calls
        
        print("✅ DEBUG: WebAppAgent.initialize() completed")
        
    async def create_project_folder(self, project_name: str) -> str:
        """Create a project folder on desktop"""
        print(f"🔧 DEBUG: create_project_folder() called with: {project_name}")
        print(f"🔧 DEBUG: Desktop path: {self.desktop_path}")
        
        project_path = self.desktop_path / project_name
        print(f"🔧 DEBUG: Full project path: {project_path}")
        
        print(f"🔧 DEBUG: Creating directory...")
        project_path.mkdir(exist_ok=True)
        print(f"✅ DEBUG: Directory created successfully")
        
        result = str(project_path)
        print(f"✅ DEBUG: create_project_folder() returning: {result}")
        return result
        
    async def open_vscode(self, project_path: str, port: int = 5173):
        """Open VS Code with the project and configure port"""
        print(f"🔧 DEBUG: open_vscode() called")
        print(f"🔧 DEBUG: Project path: {project_path}")
        print(f"🔧 DEBUG: Port: {port}")
        
        try:
            print(f"🔧 DEBUG: Running 'code {project_path}' command...")
            # Open VS Code with the project folder directly
            result = subprocess.run(["code", project_path], check=True)
            print(f"✅ DEBUG: VS Code command executed, return code: {result.returncode}")
            
            print(f"🔧 DEBUG: Creating .vscode directory...")
            # Create VS Code settings for the port
            vscode_settings_dir = Path(project_path) / ".vscode"
            vscode_settings_dir.mkdir(exist_ok=True)
            print(f"✅ DEBUG: .vscode directory created: {vscode_settings_dir}")
            
            print(f"🔧 DEBUG: Creating VS Code settings...")
            settings = {
                "liveServer.settings.port": port,
                "preview.port": port
            }
            print(f"🔧 DEBUG: Settings object: {settings}")
            
            settings_file = vscode_settings_dir / "settings.json"
            print(f"🔧 DEBUG: Writing settings to: {settings_file}")
            with open(settings_file, "w") as f:
                json.dump(settings, f, indent=2)
            print(f"✅ DEBUG: Settings file written successfully")
                
            result_msg = f"VS Code opened with project at {project_path} configured for port {port}"
            print(f"✅ DEBUG: open_vscode() returning: {result_msg}")
            return result_msg
        except Exception as e:
            error_msg = f"Error opening VS Code: {str(e)}"
            print(f"❌ DEBUG: open_vscode() error: {error_msg}")
            return error_msg
            
    async def setup_accenture_ui_project(self, project_path: str):
        """Setup a new project with Accenture UI components"""
        print(f"🔧 DEBUG: setup_accenture_ui_project() called")
        print(f"🔧 DEBUG: Project path: {project_path}")
        
        try:
            print(f"🔧 DEBUG: Getting current working directory...")
            # Change to project directory
            original_cwd = os.getcwd()
            print(f"🔧 DEBUG: Original CWD: {original_cwd}")
            
            print(f"🔧 DEBUG: Changing to project directory...")
            os.chdir(project_path)
            print(f"✅ DEBUG: Changed to: {os.getcwd()}")
            
            print(f"🔧 DEBUG: Running 'npm init -y'...")
            # Initialize npm project
            result = subprocess.run(["npm", "init", "-y"], check=True)
            print(f"✅ DEBUG: npm init completed, return code: {result.returncode}")
            
            print(f"🔧 DEBUG: Preparing package list...")
            # Install Accenture UI and dependencies
            packages = [
                "react", "react-dom", "@types/react", "@types/react-dom",
                "vite", "@vitejs/plugin-react", "typescript",
                "tailwindcss", "autoprefixer", "postcss",
                "@radix-ui/react-accordion", "@radix-ui/react-dialog",
                "@radix-ui/react-button", "class-variance-authority",
                "clsx", "tailwind-merge", "lucide-react"
            ]
            print(f"🔧 DEBUG: Installing {len(packages)} packages...")
            print(f"🔧 DEBUG: Packages: {', '.join(packages[:5])}... (showing first 5)")
            
            install_cmd = ["npm", "install"] + packages
            print(f"🔧 DEBUG: Running npm install command...")
            result = subprocess.run(install_cmd, check=True)
            print(f"✅ DEBUG: npm install completed, return code: {result.returncode}")
            
            print(f"🔧 DEBUG: Creating project directory structure...")
            # Create basic project structure
            dirs = ["src", "src/components", "src/components/ui", "public"]
            for dir_name in dirs:
                dir_path = Path(project_path) / dir_name
                print(f"🔧 DEBUG: Creating directory: {dir_path}")
                dir_path.mkdir(exist_ok=True)
                print(f"✅ DEBUG: Directory created: {dir_path}")
            
            print(f"🔧 DEBUG: Returning to original directory...")
            # Return to original directory
            os.chdir(original_cwd)
            print(f"✅ DEBUG: Returned to: {os.getcwd()}")
                
            result_msg = "Project setup completed with Accenture UI"
            print(f"✅ DEBUG: setup_accenture_ui_project() returning: {result_msg}")
            return result_msg
        except Exception as e:
            error_msg = f"Error setting up project: {str(e)}"
            print(f"❌ DEBUG: setup_accenture_ui_project() error: {error_msg}")
            return error_msg
            

    

    

    

    
    def manage_message_context(self, new_message: Dict[str, Any]):
        """Manage message context to keep only last 10 messages"""
        self.messages_history.append(new_message)
        
        # Keep only the last 10 messages
        if len(self.messages_history) > self.max_context_messages:
            self.messages_history = self.messages_history[-self.max_context_messages:]
            
    async def process_user_request(self, user_input: str) -> str:
        """Process user request using CUA Agent with custom Droid CLI tools"""
        print(f"🔧 DEBUG: process_user_request() called with CUA agent + Droid CLI tools")
        print(f"📝 DEBUG: User input: {user_input}")
        
        try:
            # Add user message to context
            user_message = {
                "role": "user", 
                "content": user_input,
                "timestamp": datetime.now().isoformat()
            }
            self.manage_message_context(user_message)
            
            # Create messages for CUA agent with explicit tool usage instructions
            messages = [
                {"role": "system", "content": """You are a React + Tailwind development assistant with access to custom tools.

CRITICAL: You have these custom tools available:
- open_droid_cli_tool() - Opens Droid CLI in Terminal
- send_to_droid_tool(prompt) - Sends prompts to Droid CLI
- open_dev_environment_tool(project_path, frontend_port) - Opens Droid CLI FIRST, then VS Code and Firefox

MANDATORY WORKFLOW FOR ANY CODE/FILE CREATION:
1. FIRST: Call open_droid_cli_tool() to open Droid CLI
2. SECOND: Call send_to_droid_tool(simple_react_tailwind_request) to send the request
3. NEVER use touch, mkdir, echo, cat, or any manual file creation commands
4. ONLY use the Droid CLI tools for creating files and code

DEVELOPMENT ENVIRONMENT:
- If user asks to "open VS Code", "open Firefox", "view website", "start development", or similar, use open_dev_environment_tool()
- This tool opens Droid CLI FIRST (priority), then VS Code and Firefox
- Default frontend port is 5173 (Vite default)

REACT + TAILWIND FOCUS:
- Always create simple, clean React components
- Use Tailwind CSS for all styling
- Keep components functional and modern
- Use TypeScript when possible
- Make responsive designs with Tailwind classes

SIMPLE PROMPTS TO DROID:
- "Create a simple React landing page with Tailwind CSS"
- "Make a React button component with Tailwind styling"
- "Build a React navbar with Tailwind responsive design"
- Keep prompts clear and focused on React + Tailwind

If user asks for code/files/apps, you MUST use these tools."""},
                {"role": "user", "content": f"I need help with: {user_input}. Please use the appropriate tools if this involves creating code or files."}
            ]
            
            print(f"🔧 DEBUG: Sending request to CUA agent with Droid CLI tools...")
            response_text = ""
            async for result in self.agent.run(messages):
                for item in result["output"]:
                    if item["type"] == "message":
                        response_text += item["content"][0]["text"]
            
            print(f"✅ DEBUG: Got CUA response with tools: {response_text[:100]}...")
                        
            # Add agent response to context
            agent_message = {
                "role": "assistant",
                "content": response_text,
                "timestamp": datetime.now().isoformat()
            }
            self.manage_message_context(agent_message)
            
            return response_text
            
        except Exception as e:
            error_msg = f"Error processing request: {str(e)}"
            print(f"❌ DEBUG: process_user_request() error: {error_msg}")
            return error_msg
    
    async def open_droid_cli(self) -> str:
        """Function that CUA agent can call to open Droid CLI in Terminal"""
        print(f"🤖 DEBUG: open_droid_cli() function called")
        
        try:
            # Use AppleScript to open Terminal and run droid
            applescript = '''
            tell application "Terminal"
                activate
                do script "droid"
            end tell
            '''
            
            print(f"🔧 DEBUG: Opening Terminal and executing 'droid' command...")
            result = subprocess.run(
                ["osascript", "-e", applescript],
                capture_output=True,
                text=True,
                timeout=10
            )
            
            if result.returncode == 0:
                print(f"✅ DEBUG: Droid CLI opened successfully in Terminal")
                return "✅ Droid CLI opened in Terminal successfully! You can now type prompts in the Droid CLI interface."
            else:
                print(f"❌ DEBUG: Failed to open Droid CLI: {result.stderr}")
                return f"❌ Failed to open Droid CLI: {result.stderr}"
                
        except Exception as e:
            print(f"❌ DEBUG: open_droid_cli() error: {e}")
            return f"❌ Error opening Droid CLI: {str(e)}"
    
    async def send_prompt_to_droid(self, prompt: str) -> str:
        """Function that CUA agent can call to send a prompt to Droid CLI"""
        print(f"📤 DEBUG: send_prompt_to_droid() called with: {prompt}")
        
        try:
            # Use AppleScript to send the prompt to the active Terminal window
            send_script = f'''
            tell application "Terminal"
                activate
                do script "{prompt}" in front window
            end tell
            '''
            
            print(f"🔧 DEBUG: Sending prompt to Droid CLI...")
            result = subprocess.run(
                ["osascript", "-e", send_script],
                capture_output=True,
                text=True,
                timeout=5
            )
            
            if result.returncode == 0:
                print(f"✅ DEBUG: Prompt sent to Droid CLI successfully")
                return f"✅ Prompt sent to Droid CLI: {prompt}"
            else:
                print(f"❌ DEBUG: Failed to send prompt: {result.stderr}")
                return f"❌ Failed to send prompt to Droid CLI: {result.stderr}"
                
        except Exception as e:
            print(f"❌ DEBUG: send_prompt_to_droid() error: {e}")
            return f"❌ Error sending prompt to Droid CLI: {str(e)}"
    
    async def execute_droid_cli_directly(self, user_input: str) -> str:
        """Execute Droid CLI workflow: open CLI then send prompt"""
        print(f"🤖 DEBUG: execute_droid_cli_directly() called")
        print(f"📝 DEBUG: User input: {user_input}")
        
        try:
            # Step 1: Open Droid CLI
            print(f"🔧 DEBUG: Step 1 - Opening Droid CLI...")
            open_result = await self.open_droid_cli()
            
            if "✅" not in open_result:
                return open_result  # Return error if opening failed
            
            # Step 2: Wait for Droid CLI to load
            print(f"⏳ DEBUG: Step 2 - Waiting for Droid CLI to load...")
            await asyncio.sleep(3)
            
            # Step 3: Send prompt to Droid CLI
            print(f"📤 DEBUG: Step 3 - Sending prompt to Droid CLI...")
            send_result = await self.send_prompt_to_droid(user_input)
            
            return f"{open_result}\n{send_result}\n\n🔍 Check your Terminal app to see Droid CLI processing your request and creating files in VS Code."
                
        except Exception as e:
            print(f"❌ DEBUG: execute_droid_cli_directly() error: {e}")
            return f"❌ Error executing Droid CLI workflow: {str(e)}"
    
    async def process_with_gemini_orchestration(self, user_input: str) -> str:
        """Process user request - simplified approach using CUA with Droid instructions"""
        print(f"🔧 DEBUG: process_with_gemini_orchestration() called")
        print(f"📝 DEBUG: User input: {user_input}")
        
        # For all requests, use the simplified CUA approach with Droid instructions
        return await self.process_user_request(user_input)
    

    

    

            
    async def create_web_app(self, app_description: str, project_name: str):
        """Create a complete web application based on description"""
        print(f"\n🏗️ WEB APP CREATION DEBUG")
        print(f"=" * 60)
        print(f"📝 App Description: {app_description}")
        print(f"📁 Project Name: {project_name}")
        
        try:
            # Step 1: Create project folder
            print(f"📂 STEP 1: Creating project folder...")
            project_path = await self.create_project_folder(project_name)
            print(f"✅ Project folder created: {project_path}")
            
            # Step 2: Setup project with Accenture UI
            print(f"⚙️ STEP 2: Setting up project with Accenture UI...")
            setup_result = await self.setup_accenture_ui_project(project_path)
            print(f"✅ Setup result: {setup_result}")
            
            # Step 3: Open VS Code
            print(f"💻 STEP 3: Opening VS Code...")
            vscode_result = await self.open_vscode(project_path)
            print(f"✅ VS Code result: {vscode_result}")
            
            # Step 4: Generate app code using Droid CLI ONLY
            print(f"🤖 STEP 4: Generating code with Droid CLI...")
            code_prompt = f"""
            Create a simple React app for: {app_description}

            Use React + TypeScript + Tailwind CSS. Make it clean and responsive.

            Create these files:
            - src/App.tsx (main component)
            - src/main.tsx (entry point)
            - src/index.css (Tailwind styles)
            - vite.config.ts (Vite config)
            - tailwind.config.js (Tailwind config)

            Keep it simple and modern. Use Tailwind classes for styling.
            """
            
            print(f"📤 Sending to Droid CLI...")
            code_response = await self.run_droid_command_for_code(code_prompt, project_path)
            print(f"📥 Droid CLI completed!")
            
            return {
                "project_path": project_path,
                "setup_result": setup_result,
                "vscode_result": vscode_result,
                "code_response": code_response
            }
            
        except Exception as e:
            print(f"❌ WEB APP CREATION ERROR: {e}")
            return {"error": f"Error creating web app: {str(e)}"}
    
    async def create_web_app_with_gemini(self, app_description: str, project_name: str):
        """Create a web application with Gemini orchestration"""
        print(f"\n🧠 GEMINI WEB APP CREATION DEBUG")
        print(f"=" * 60)
        return await self.gemini_orchestrator.orchestrate_app_creation(app_description, project_name, self)
    
    async def _test_droid_cli(self):
        """Test droid CLI to see which method works"""
        try:
            # Test 1: Check if droid exists
            result = subprocess.run(["which", "droid"], capture_output=True, text=True)
            if result.returncode != 0:
                print("⚠️ Droid CLI not found in PATH")
                return
            
            print(f"✅ Droid CLI found at: {result.stdout.strip()}")
            
            # Test 2: Try version command
            try:
                result = subprocess.run(["droid", "--version"], capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    print(f"✅ Droid version: {result.stdout.strip()}")
                else:
                    print("⚠️ Droid version command failed")
            except:
                print("⚠️ Droid version check failed")
            
            # Test 3: Try help command
            try:
                result = subprocess.run(["droid", "--help"], capture_output=True, text=True, timeout=10)
                if result.returncode == 0:
                    print("✅ Droid help command works")
                else:
                    print("⚠️ Droid help command failed")
            except:
                print("⚠️ Droid help check failed")
                
            print("✅ Droid CLI ready for code writing")
            
        except Exception as e:
            print(f"⚠️ Droid CLI test failed: {e}")
            
    async def open_development_environment(self, project_path: str = None, frontend_port: int = 5173, backend_port: int = 8000) -> str:
        """Open Droid CLI FIRST, then VS Code and Firefox to view the website"""
        print(f"🚀 DEBUG: open_development_environment() called")
        print(f"📁 Project path: {project_path}")
        print(f"🌐 Frontend port: {frontend_port}")
        print(f"🔧 Backend port: {backend_port}")
        
        results = []
        
        try:
            # STEP 1: PRIORITY - Open Droid CLI FIRST
            print(f"🤖 PRIORITY: Opening Droid CLI first...")
            droid_result = await self.open_droid_cli()
            results.append(f"🤖 {droid_result}")
            
            # Wait for Droid CLI to load
            await asyncio.sleep(3)
            
            # Step 2: Open VS Code with the project
            if project_path and os.path.exists(project_path):
                print(f"💻 Opening VS Code with project: {project_path}")
                vscode_result = subprocess.run(["code", project_path], check=True)
                results.append(f"✅ VS Code opened with project: {project_path}")
            else:
                # Open VS Code with current workspace
                current_dir = os.getcwd()
                print(f"💻 Opening VS Code with current directory: {current_dir}")
                vscode_result = subprocess.run(["code", "."], check=True)
                results.append(f"✅ VS Code opened with current directory: {current_dir}")
            
            # Step 3: Wait a moment for VS Code to load
            await asyncio.sleep(2)
            
            # Step 4: Open Firefox with the frontend URL
            frontend_url = f"http://localhost:{frontend_port}"
            print(f"🦊 Opening Firefox with URL: {frontend_url}")
            
            # Use AppleScript to open Firefox (works better on macOS)
            firefox_script = f'''
            tell application "Firefox"
                activate
                open location "{frontend_url}"
            end tell
            '''
            
            try:
                firefox_result = subprocess.run(
                    ["osascript", "-e", firefox_script],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                if firefox_result.returncode == 0:
                    results.append(f"✅ Firefox opened with URL: {frontend_url}")
                else:
                    # Fallback to system default browser
                    print(f"🔧 Firefox AppleScript failed, trying system default browser...")
                    subprocess.run(["open", frontend_url], check=True)
                    results.append(f"✅ Default browser opened with URL: {frontend_url}")
                    
            except Exception as firefox_error:
                print(f"⚠️ Firefox opening failed: {firefox_error}")
                # Fallback to system default browser
                try:
                    subprocess.run(["open", frontend_url], check=True)
                    results.append(f"✅ Default browser opened with URL: {frontend_url}")
                except Exception as browser_error:
                    results.append(f"❌ Failed to open browser: {browser_error}")
            
            # Step 5: Provide helpful information
            results.append(f"")
            results.append(f"🎯 Development Environment Ready!")
            results.append(f"🤖 Droid CLI: Ready for React + Tailwind code creation")
            results.append(f"📝 VS Code: Edit your code")
            results.append(f"🌐 Browser: View your website at {frontend_url}")
            results.append(f"🔧 Backend API: Running at http://localhost:{backend_port}")
            results.append(f"")
            results.append(f"💡 Workflow:")
            results.append(f"   1. Use Droid CLI to create React components with Tailwind CSS")
            results.append(f"   2. Start frontend: cd frontend && npm run dev")
            results.append(f"   3. Start backend: cd backend && python main.py")
            results.append(f"   4. View your app at {frontend_url}")
            
            return "\n".join(results)
            
        except Exception as e:
            error_msg = f"❌ Error opening development environment: {str(e)}"
            print(f"❌ DEBUG: open_development_environment() error: {error_msg}")
            results.append(error_msg)
            return "\n".join(results)

    async def disconnect(self):
        """Disconnect from CUA computer and cleanup processes"""
        print("🔄 WebAppAgent disconnect called...")
        
        # Cleanup tracked processes first
        self.cleanup_processes()
        
        # Disconnect from CUA computer
        if self.computer:
            try:
                await self.computer.disconnect()
                print("✅ CUA computer disconnected")
            except Exception as e:
                print(f"⚠️ Error disconnecting CUA computer: {e}")
        
        print("✅ WebAppAgent disconnect completed")



# API Endpoints
@app.post("/api/chat", response_model=ChatResponse)
async def chat_endpoint(message: ChatMessage):
    """Process chat messages with Gemini orchestration → CUA Agent → Droid CLI"""
    print(f"\n🌐 DEBUG: /api/chat endpoint called")
    print(f"📝 DEBUG: Message content: {message.content}")
    
    try:
        print(f"🔧 DEBUG: Checking global web_agent...")
        global web_agent
        if not web_agent:
            print(f"⚠️ DEBUG: web_agent is None, creating new instance...")
            web_agent = WebAppAgent()
            await web_agent.initialize()
            print(f"✅ DEBUG: New web_agent created and initialized")
        else:
            print(f"✅ DEBUG: Using existing web_agent")
            
        print(f"🔧 DEBUG: Calling process_with_gemini_orchestration...")
        # Use Gemini orchestration for intelligent routing
        response = await web_agent.process_with_gemini_orchestration(message.content)
        print(f"✅ DEBUG: Got response from orchestration: {response[:100]}...")
        
        print(f"🔧 DEBUG: Creating ChatResponse object...")
        chat_response = ChatResponse(
            response=response,
            timestamp=datetime.now().isoformat()
        )
        print(f"✅ DEBUG: /api/chat endpoint returning response")
        return chat_response
        
    except Exception as e:
        print(f"❌ DEBUG: /api/chat endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/api/create-app", response_model=CreateAppResponse)
async def create_app_endpoint(request: CreateAppRequest):
    """Create a new web application with Gemini orchestration → CUA Agent → Droid CLI"""
    print(f"\n🌐 DEBUG: /api/create-app endpoint called")
    print(f"📝 DEBUG: Description: {request.description}")
    print(f"📁 DEBUG: Project name: {request.project_name}")
    
    try:
        print(f"🔧 DEBUG: Checking global web_agent...")
        global web_agent
        if not web_agent:
            print(f"⚠️ DEBUG: web_agent is None, creating new instance...")
            web_agent = WebAppAgent()
            await web_agent.initialize()
            print(f"✅ DEBUG: New web_agent created and initialized")
        else:
            print(f"✅ DEBUG: Using existing web_agent")
            
        print(f"🔧 DEBUG: Calling create_web_app_with_gemini...")
        # Use Gemini orchestration for enhanced app creation
        result = await web_agent.create_web_app_with_gemini(request.description, request.project_name)
        print(f"✅ DEBUG: Got result from create_web_app_with_gemini")
        print(f"🔧 DEBUG: Result keys: {list(result.keys()) if isinstance(result, dict) else 'Not a dict'}")
        
        if "error" in result:
            print(f"❌ DEBUG: Error found in result: {result['error']}")
            return CreateAppResponse(
                project_path="",
                setup_result="",
                vscode_result="",
                code_response="",
                success=False,
                error=result["error"]
            )
        
        print(f"🔧 DEBUG: Creating successful CreateAppResponse...")
        response = CreateAppResponse(
            project_path=result["project_path"],
            setup_result=result["setup_result"],
            vscode_result=result["vscode_result"],
            code_response=result["code_response"],
            success=True
        )
        print(f"✅ DEBUG: /api/create-app endpoint returning success response")
        return response
        
    except Exception as e:
        print(f"❌ DEBUG: /api/create-app endpoint error: {e}")
        raise HTTPException(status_code=500, detail=str(e))

@app.get("/api/messages")
async def get_messages():
    """Get chat message history"""
    global web_agent
    if not web_agent:
        return {"messages": []}
    return {"messages": web_agent.messages_history}

@app.delete("/api/messages")
async def clear_messages():
    """Clear chat message history"""
    global web_agent
    if web_agent:
        web_agent.messages_history = []
    return {"message": "Chat history cleared"}

class CodeRequest(BaseModel):
    prompt: str
    project_path: Optional[str] = None

class CodeResponse(BaseModel):
    result: str
    success: bool
    timestamp: str

@app.post("/api/write-code", response_model=CodeResponse)
async def write_code_endpoint(request: CodeRequest):
    """Use Droid CLI to write code in VS Code"""
    try:
        global web_agent
        if not web_agent:
            web_agent = WebAppAgent()
            await web_agent.initialize()
            
        result = await web_agent.run_droid_command_for_code(request.prompt, request.project_path)
        
        return CodeResponse(
            result=result,
            success=True,
            timestamp=datetime.now().isoformat()
        )
    except Exception as e:
        return CodeResponse(
            result=f"Error: {str(e)}",
            success=False,
            timestamp=datetime.now().isoformat()
        )

@app.get("/health")
async def health_check():
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.post("/api/cleanup")
async def cleanup_endpoint():
    """Manually trigger cleanup of all processes"""
    try:
        global web_agent, active_processes
        
        cleanup_results = []
        
        # Cleanup web agent processes
        if web_agent:
            web_agent.cleanup_processes()
            cleanup_results.append("✅ Web agent processes cleaned up")
        
        # Cleanup global processes
        if active_processes:
            for process_info in active_processes:
                try:
                    process = process_info.get('process')
                    name = process_info.get('name', 'Unknown')
                    
                    if process and hasattr(process, 'poll') and process.poll() is None:
                        process.terminate()
                        cleanup_results.append(f"✅ Terminated {name}")
                        
                except Exception as e:
                    cleanup_results.append(f"❌ Error terminating {name}: {e}")
            
            active_processes.clear()
            cleanup_results.append("✅ Global process list cleared")
        
        return {
            "status": "success",
            "message": "Cleanup completed",
            "results": cleanup_results,
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Cleanup failed: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

@app.get("/api/processes")
async def list_processes_endpoint():
    """List all tracked processes"""
    try:
        global web_agent, active_processes
        
        process_list = []
        
        # Get web agent processes
        if web_agent and hasattr(web_agent, 'tracked_processes'):
            for process_info in web_agent.tracked_processes:
                process_list.append({
                    "name": process_info.get('name', 'Unknown'),
                    "pid": process_info.get('pid'),
                    "source": "web_agent",
                    "running": process_info.get('process') and 
                              hasattr(process_info.get('process'), 'poll') and 
                              process_info.get('process').poll() is None
                })
        
        # Get global processes
        for process_info in active_processes:
            process_list.append({
                "name": process_info.get('name', 'Unknown'),
                "pid": process_info.get('pid'),
                "source": "global",
                "running": process_info.get('process') and 
                          hasattr(process_info.get('process'), 'poll') and 
                          process_info.get('process').poll() is None
            })
        
        return {
            "status": "success",
            "processes": process_list,
            "total_count": len(process_list),
            "timestamp": datetime.now().isoformat()
        }
        
    except Exception as e:
        return {
            "status": "error",
            "message": f"Failed to list processes: {str(e)}",
            "timestamp": datetime.now().isoformat()
        }

@app.get("/test-droid-tools")
async def test_droid_tools_endpoint():
    """Test endpoint to verify Droid CLI tools are working"""
    try:
        global web_agent
        if not web_agent:
            web_agent = WebAppAgent()
            await web_agent.initialize()
            
        result = await web_agent.test_droid_tools()
        return {"status": "success", "result": result, "timestamp": datetime.now().isoformat()}
        
    except Exception as e:
        return {"status": "error", "error": str(e), "timestamp": datetime.now().isoformat()}

class OpenDevEnvironmentRequest(BaseModel):
    project_path: Optional[str] = None
    frontend_port: Optional[int] = 5173
    backend_port: Optional[int] = 8000

class OpenDevEnvironmentResponse(BaseModel):
    result: str
    success: bool
    timestamp: str

@app.post("/api/open-dev-environment", response_model=OpenDevEnvironmentResponse)
async def open_dev_environment_endpoint(request: OpenDevEnvironmentRequest):
    """Open VS Code and Firefox to view the website"""
    try:
        global web_agent
        if not web_agent:
            web_agent = WebAppAgent()
            await web_agent.initialize()
            
        result = await web_agent.open_development_environment(
            project_path=request.project_path,
            frontend_port=request.frontend_port,
            backend_port=request.backend_port
        )
        
        return OpenDevEnvironmentResponse(
            result=result,
            success=True,
            timestamp=datetime.now().isoformat()
        )
        
    except Exception as e:
        return OpenDevEnvironmentResponse(
            result=f"Error: {str(e)}",
            success=False,
            timestamp=datetime.now().isoformat()
        )



if __name__ == "__main__":
    uvicorn.run("main:app", host="0.0.0.0", port=8000, reload=True)