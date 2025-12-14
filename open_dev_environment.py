#!/usr/bin/env python3
"""
Development Environment Launcher
Opens VS Code and Firefox to view your website
"""

import os
import sys
import subprocess
import asyncio
import argparse
import signal
from pathlib import Path

class DevEnvironmentLauncher:
    def __init__(self, project_path=None, frontend_port=5173, backend_port=8000):
        self.project_path = project_path or os.getcwd()
        self.frontend_port = frontend_port
        self.backend_port = backend_port
        self.active_processes = []
        self.cleanup_in_progress = False
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle Ctrl+C (SIGINT) to gracefully cleanup all processes"""
        if self.cleanup_in_progress:
            print("\n🔄 Cleanup already in progress...")
            return
            
        self.cleanup_in_progress = True
        print(f"\n🛑 Received signal {signum} (Ctrl+C). Cleaning up all processes...")
        
        try:
            self.cleanup_processes()
            print("✅ Cleanup completed. Exiting...")
        except Exception as e:
            print(f"❌ Error during cleanup: {e}")
        finally:
            sys.exit(0)
    
    def track_process(self, process, name: str):
        """Track a process for cleanup"""
        process_info = {
            'process': process,
            'name': name,
            'pid': process.pid if hasattr(process, 'pid') else None
        }
        self.active_processes.append(process_info)
        print(f"📝 Tracking process: {name} (PID: {process_info['pid']})")
    
    def cleanup_processes(self):
        """Cleanup all tracked processes"""
        print("🔄 Cleaning up tracked processes...")
        for process_info in self.active_processes:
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
        
        self.active_processes.clear()
        
    async def open_development_environment(self):
        """Open VS Code and Firefox to view the website"""
        print(f"🚀 Opening Development Environment...")
        print(f"📁 Project path: {self.project_path}")
        print(f"🌐 Frontend port: {self.frontend_port}")
        print(f"🔧 Backend port: {self.backend_port}")
        print("-" * 50)
        
        results = []
        
        try:
            # STEP 1: PRIORITY - Open Droid CLI FIRST
            print(f"🤖 PRIORITY: Opening Droid CLI first...")
            droid_script = '''
            tell application "Terminal"
                activate
                do script "droid"
            end tell
            '''
            
            try:
                droid_result = subprocess.run(
                    ["osascript", "-e", droid_script],
                    capture_output=True,
                    text=True,
                    timeout=10
                )
                
                # Track the process
                self.track_process(droid_result, "Droid CLI AppleScript")
                
                if droid_result.returncode == 0:
                    results.append(f"✅ Droid CLI opened in Terminal")
                    print(f"✅ Droid CLI opened successfully")
                else:
                    results.append(f"⚠️ Droid CLI failed to open: {droid_result.stderr}")
                    print(f"⚠️ Droid CLI failed to open")
                    
            except Exception as droid_error:
                results.append(f"⚠️ Droid CLI error: {droid_error}")
                print(f"⚠️ Droid CLI error: {droid_error}")
            
            # Wait for Droid CLI to load
            print(f"⏳ Waiting for Droid CLI to load...")
            await asyncio.sleep(3)
            
            # Step 2: Open VS Code with the project
            if os.path.exists(self.project_path):
                print(f"💻 Opening VS Code with project...")
                vscode_result = subprocess.run(["code", self.project_path], check=True)
                
                # Track VS Code process
                self.track_process(vscode_result, "VS Code")
                
                results.append(f"✅ VS Code opened with project: {self.project_path}")
                print(f"✅ VS Code opened successfully")
            else:
                print(f"❌ Project path does not exist: {self.project_path}")
                return
            
            # Step 3: Wait a moment for VS Code to load
            print(f"⏳ Waiting for VS Code to load...")
            await asyncio.sleep(2)
            
            # Step 4: Open Firefox with the frontend URL
            frontend_url = f"http://localhost:{self.frontend_port}"
            print(f"🦊 Opening Firefox with URL: {frontend_url}")
            
            # Try Firefox first (using AppleScript on macOS)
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
                
                # Track Firefox process
                self.track_process(firefox_result, "Firefox AppleScript")
                
                if firefox_result.returncode == 0:
                    results.append(f"✅ Firefox opened with URL: {frontend_url}")
                    print(f"✅ Firefox opened successfully")
                else:
                    raise Exception("Firefox AppleScript failed")
                    
            except Exception as firefox_error:
                print(f"⚠️ Firefox opening failed, trying default browser...")
                # Fallback to system default browser
                try:
                    browser_result = subprocess.run(["open", frontend_url], check=True)
                    self.track_process(browser_result, "Default Browser")
                    results.append(f"✅ Default browser opened with URL: {frontend_url}")
                    print(f"✅ Default browser opened successfully")
                except Exception as browser_error:
                    results.append(f"❌ Failed to open browser: {browser_error}")
                    print(f"❌ Failed to open browser: {browser_error}")
            
            # Step 5: Display helpful information
            print("\n" + "=" * 50)
            print(f"🎯 Development Environment Ready!")
            print(f"🤖 Droid CLI: Ready for React + Tailwind code creation")
            print(f"📝 VS Code: Edit your code")
            print(f"🌐 Browser: View your website at {frontend_url}")
            print(f"🔧 Backend API: http://localhost:{self.backend_port}")
            print("\n💡 Workflow:")
            
            # Check if we're in the main project directory
            frontend_path = Path(self.project_path) / "frontend"
            backend_path = Path(self.project_path) / "backend"
            
            print(f"   1. Use Droid CLI to create React components with Tailwind CSS")
            if frontend_path.exists():
                print(f"   2. Start frontend: cd {frontend_path} && npm run dev")
            else:
                print(f"   2. Start frontend: npm run dev (if in frontend directory)")
                
            if backend_path.exists():
                print(f"   3. Start backend: cd {backend_path} && python main.py")
            else:
                print(f"   3. Start backend: python main.py (if in backend directory)")
                
            print(f"   4. Your website will be available at {frontend_url}")
            print("=" * 50)
            
            return "\n".join(results)
            
        except Exception as e:
            error_msg = f"❌ Error opening development environment: {str(e)}"
            print(error_msg)
            return error_msg

async def main_async():
    parser = argparse.ArgumentParser(description="Open VS Code and Firefox for web development")
    parser.add_argument("--project-path", "-p", 
                       help="Path to the project directory (default: current directory)")
    parser.add_argument("--frontend-port", "-f", type=int, default=5173,
                       help="Frontend development server port (default: 5173)")
    parser.add_argument("--backend-port", "-b", type=int, default=8000,
                       help="Backend server port (default: 8000)")
    
    args = parser.parse_args()
    
    # Create launcher instance
    launcher = DevEnvironmentLauncher(
        project_path=args.project_path,
        frontend_port=args.frontend_port,
        backend_port=args.backend_port
    )
    
    # Run the launcher
    try:
        await launcher.open_development_environment()
        
        # Keep the script running to handle Ctrl+C properly
        print("\n💡 Development environment is ready!")
        print("🔄 Press Ctrl+C to cleanup and exit...")
        
        # Wait for signal
        try:
            while True:
                await asyncio.sleep(1)
        except KeyboardInterrupt:
            pass  # Will be handled by signal handler
            
    except KeyboardInterrupt:
        print("\n🛑 Cancelled by user")
        launcher.cleanup_processes()
        sys.exit(1)
    except Exception as e:
        print(f"❌ Error: {e}")
        launcher.cleanup_processes()
        sys.exit(1)

def main():
    try:
        asyncio.run(main_async())
    except KeyboardInterrupt:
        print("\n🛑 Interrupted")
        sys.exit(1)

if __name__ == "__main__":
    main()