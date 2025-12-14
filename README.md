# Cuable - AI Web App Agent

A modern web application builder powered by AI that can create web applications, manage VS Code, and provide intelligent assistance through a chat interface.

## Features

🤖 **Triple AI Orchestration**: 
  - **Gemini Pro** analyzes requests and orchestrates the workflow
  - **CUA/Claude Sonnet 4.5** for intelligent chat responses and guidance  
  - **Droid CLI** for writing code directly in VS Code
📁 **Project Management**: Automatically creates project folders on desktop
💻 **VS Code Integration**: Opens VS Code with proper configuration (port 5173)
🎨 **Accenture UI Components**: Uses modern UI components for beautiful interfaces
💬 **Context Management**: Maintains conversation context (up to 10 messages)
🔄 **Real-time Communication**: HTTP API-based communication between frontend and backend
✍️ **Code Writing**: Droid CLI writes code directly in your VS Code editor

## AI Orchestration Flow

```
User Input → Gemini Pro → CUA Agent → Droid CLI → VS Code
```

1. **Gemini Pro** analyzes the user request and determines:
   - Is this a chat/information request?
   - Is this a code writing request?  
   - Is this an app creation request?

2. **CUA/Claude Sonnet 4.5** receives detailed instructions from Gemini and:
   - Provides intelligent responses and guidance
   - Plans project structure and approach
   - Handles complex reasoning and context

3. **Droid CLI** receives specific code instructions and:
   - Writes actual code files in VS Code
   - Creates project structures
   - Executes terminal commands

4. **Context Management**: All interactions maintain conversation history (10 messages) for better continuity

## Prerequisites

- Python 3.8+ (Required: 3.12 or 3.13 for CUA agent)
- Node.js 16+
- VS Code (optional, for automatic project opening)

## Quick Start

### Option 1: Automated Setup
```bash
./start.sh
```

This will automatically:
- Install backend dependencies
- Start the FastAPI backend server (port 8000)
- Install frontend dependencies  
- Start the React frontend (port 5173)

### Option 2: Manual Setup

**1. Set Up Python Virtual Environment**
```bash
cd backend
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

**2. Install Backend Dependencies**
```bash
pip install -r requirements.txt
# Also install CUA dependencies:
pip install cua-computer "cua-agent[all]"
```

**3. Set Up Environment File**
```bash
echo "CUA_API_KEY=sk_cua" > .env
echo "GEMINI_API_KEY=your_gemini_api_key_here" >> .env
```

**4. Install Frontend Dependencies**
```bash
cd ../frontend
npm install
```

**5. Run Backend**
```bash
cd ../backend
source venv/bin/activate  # On Windows: venv\Scripts\activate
python main.py
```

**6. Run Frontend (in new terminal)**
```bash
cd frontend
npm run dev
```

**7. Access the Application**
- Frontend: http://localhost:5173
- Backend API: http://localhost:8000
- API Docs: http://localhost:8000/docs

## Usage

1. **Access the Application**: Go to http://localhost:5173
2. **Navigate to Build**: Click "Start Building" or go to the "/build" page
3. **Chat Interface**: Use the chat panel to describe what you want to build
4. **Quick Suggestions**: Click on predefined suggestions for common app types:
   - Landing Page
   - E-commerce Store
   - Portfolio Site
   - Dashboard
5. **App Creation**: The agent will:
   - Create a project folder on your desktop
   - Set up the project with Accenture UI components
   - Open VS Code with proper configuration
   - Generate code based on your requirements

## Development Environment Launcher

### Quick Launch Scripts

**Option 1: Python Script**
```bash
# Open VS Code and Firefox for current project
python3 open_dev_environment.py

# Open with specific project path
python3 open_dev_environment.py --project-path /path/to/your/project

# Open with custom ports
python3 open_dev_environment.py --frontend-port 3000 --backend-port 8080
```

**Option 2: Shell Script**
```bash
# Quick launcher
./open-dev.sh

# With arguments
./open-dev.sh --project-path /path/to/your/project
```

**Option 3: Via Chat Interface**
Simply ask the AI assistant:
- "Open VS Code and Firefox"
- "Start development environment"
- "Open the website"
- "Launch VS Code"

**Option 4: API Endpoint**
```bash
curl -X POST "http://localhost:8000/api/open-dev-environment" \
  -H "Content-Type: application/json" \
  -d '{
    "project_path": "/path/to/your/project",
    "frontend_port": 5173,
    "backend_port": 8000
  }'
```

### What It Does

The development environment launcher automatically:
1. 🔧 **Opens VS Code** with your project directory
2. 🦊 **Opens Firefox** (or default browser) to `http://localhost:5173`
3. 📋 **Provides helpful commands** for starting servers
4. ⚙️ **Configures VS Code settings** for the correct port

### Command Line Options

- `--project-path, -p`: Path to project directory (default: current directory)
- `--frontend-port, -f`: Frontend server port (default: 5173)
- `--backend-port, -b`: Backend server port (default: 8000)

## Process Management & Cleanup

### Ctrl+C Functionality

The system now includes robust Ctrl+C (SIGINT) handling to gracefully cleanup all processes:

**What gets cleaned up:**
- 🤖 Droid CLI processes
- 💻 VS Code processes  
- 🦊 Browser processes
- 🔧 Backend agent connections
- 📝 All tracked subprocesses

**How to use:**
1. **During development**: Press `Ctrl+C` in any terminal running the system
2. **Automatic cleanup**: All processes are terminated gracefully
3. **Force cleanup**: If graceful termination fails, processes are force-killed

### Manual Cleanup

**Via API:**
```bash
# Cleanup all processes
curl -X POST "http://localhost:8000/api/cleanup"

# List tracked processes
curl "http://localhost:8000/api/processes"
```

**Via Chat Interface:**
Ask the AI assistant: "cleanup all processes" or "stop all processes"

### Test Ctrl+C Functionality

```bash
# Run the test script
python3 test_ctrl_c.py

# Press Ctrl+C to verify cleanup works
```

### Process Tracking

The system automatically tracks:
- AppleScript processes (for opening apps)
- Subprocess calls
- Long-running development servers
- Background tasks

All tracked processes are cleaned up when you press Ctrl+C.

## API Endpoints

- `POST /api/chat` - Send chat messages (Gemini → CUA → Droid orchestration)
- `POST /api/create-app` - Create a new web application (Gemini → CUA → Droid)
- `POST /api/write-code` - Use Droid CLI to write code in VS Code
- `GET /api/messages` - Get chat history
- `DELETE /api/messages` - Clear chat history
- `GET /health` - Health check

## Troubleshooting

### Python Version Error
If you see `ModuleNotFoundError: No module named 'computer'`, you likely have the wrong Python version.

**Your current version:** Python 3.11 (from the error)
**Required version:** Python 3.12 or 3.13

**Fix:**
1. Install Python 3.12 or 3.13 from [python.org](https://python.org)
2. Use the correct Python version:
   ```bash
   python3.12 -m venv venv  # or python3.13
   source venv/bin/activate
   pip install cua-computer "cua-agent[all]" fastapi uvicorn python-dotenv websockets
   ```

### Module Not Found Errors
Make sure you're in the virtual environment:
```bash
cd backend
source venv/bin/activate  # On Windows: venv\Scripts\activate
```