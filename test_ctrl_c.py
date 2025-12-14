#!/usr/bin/env python3
"""
Test script to verify Ctrl+C functionality works properly
"""

import asyncio
import signal
import sys
import subprocess
import time

class TestCtrlC:
    def __init__(self):
        self.processes = []
        self.cleanup_in_progress = False
        
        # Register signal handlers
        signal.signal(signal.SIGINT, self.signal_handler)
        signal.signal(signal.SIGTERM, self.signal_handler)
    
    def signal_handler(self, signum, frame):
        """Handle Ctrl+C (SIGINT) to gracefully cleanup"""
        if self.cleanup_in_progress:
            print("\n🔄 Cleanup already in progress...")
            return
            
        self.cleanup_in_progress = True
        print(f"\n🛑 Received signal {signum} (Ctrl+C). Cleaning up...")
        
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
        self.processes.append(process_info)
        print(f"📝 Tracking process: {name} (PID: {process_info['pid']})")
    
    def cleanup_processes(self):
        """Cleanup all tracked processes"""
        print("🔄 Cleaning up tracked processes...")
        for process_info in self.processes:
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
        
        self.processes.clear()
    
    async def run_test(self):
        """Run a test that simulates long-running processes"""
        print("🧪 Testing Ctrl+C functionality...")
        print("🔄 Starting some test processes...")
        
        # Start a long-running process (sleep)
        try:
            sleep_process = subprocess.Popen(["sleep", "300"])  # 5 minutes
            self.track_process(sleep_process, "Test Sleep Process")
            
            print("✅ Test processes started")
            print("💡 Press Ctrl+C to test cleanup functionality...")
            
            # Keep running until interrupted
            counter = 0
            while True:
                await asyncio.sleep(1)
                counter += 1
                if counter % 5 == 0:  # Print every 5 seconds
                    print(f"🔄 Running for {counter} seconds... (Press Ctrl+C to test)")
                    
        except Exception as e:
            print(f"❌ Error in test: {e}")
            self.cleanup_processes()

async def main():
    test = TestCtrlC()
    try:
        await test.run_test()
    except KeyboardInterrupt:
        print("\n🛑 KeyboardInterrupt caught in main")
        test.cleanup_processes()

if __name__ == "__main__":
    try:
        asyncio.run(main())
    except KeyboardInterrupt:
        print("\n🛑 Final KeyboardInterrupt")
        sys.exit(1)