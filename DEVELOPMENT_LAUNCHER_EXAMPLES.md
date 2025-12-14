# Development Environment Launcher - Usage Examples

## Quick Start

The easiest way to open your development environment:

```bash
# Open VS Code and Firefox for current project
python3 open_dev_environment.py
```

## Common Usage Patterns

### 1. Current Project
```bash
# Open current directory in VS Code + Firefox
python3 open_dev_environment.py
```

### 2. Specific Project
```bash
# Open a specific project
python3 open_dev_environment.py --project-path ~/Desktop/my-web-app
```

### 3. Custom Ports
```bash
# Use different ports (e.g., for Next.js on port 3000)
python3 open_dev_environment.py --frontend-port 3000 --backend-port 8080
```

### 4. Shell Script (Shorter)
```bash
# Use the shell wrapper
./open-dev.sh

# With arguments
./open-dev.sh --project-path ~/Desktop/my-project --frontend-port 3000
```

## Via Chat Interface

You can also use the AI chat interface to open the development environment:

**Example prompts:**
- "Open VS Code and Firefox"
- "Start the development environment"
- "Launch VS Code with the website"
- "Open the project in VS Code and browser"

## Via API

For programmatic access:

```bash
curl -X POST "http://localhost:8000/api/open-dev-environment" \
  -H "Content-Type: application/json" \
  -d '{
    "project_path": "/Users/username/Desktop/my-project",
    "frontend_port": 5173,
    "backend_port": 8000
  }'
```

## What Happens

When you run the launcher:

1. **VS Code Opens** 📝
   - Opens with your specified project directory
   - Configures settings for the correct port
   - Ready for code editing

2. **Browser Opens** 🌐
   - Tries Firefox first (using AppleScript)
   - Falls back to default browser if Firefox fails
   - Opens to `http://localhost:[frontend-port]`

3. **Helpful Information** 💡
   - Shows you the URLs for frontend and backend
   - Provides commands to start your servers
   - Displays next steps

## Typical Workflow

```bash
# 1. Open development environment
python3 open_dev_environment.py

# 2. Start your servers (in separate terminals)
cd frontend && npm run dev
cd backend && python main.py

# 3. Your website is now available at http://localhost:5173
```

## Troubleshooting

### VS Code doesn't open
- Make sure VS Code is installed
- Install VS Code command line tools: `code --install-extension`

### Browser doesn't open
- The script will try Firefox first, then fall back to default browser
- You can manually open `http://localhost:5173`

### Permission denied
- Make sure the script is executable: `chmod +x open_dev_environment.py`

## Integration with Your Workflow

Add this to your project's package.json scripts:

```json
{
  "scripts": {
    "open": "python3 ../open_dev_environment.py --project-path .",
    "dev-full": "python3 ../open_dev_environment.py && npm run dev"
  }
}
```

Then use:
```bash
npm run open
```