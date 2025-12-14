#!/usr/bin/env python3
"""
Test script to verify Droid CLI integration with the backend
"""

import asyncio
import sys
import os
sys.path.append('backend')

from backend.main import WebAppAgent

async def test_droid_integration():
    """Test the droid integration"""
    print("🧪 Testing Droid CLI Integration")
    print("=" * 50)
    
    # Create agent
    agent = WebAppAgent()
    
    # Test droid CLI
    await agent._test_droid_cli()
    
    print("\n" + "=" * 50)
    print("🔧 Testing Droid Command Execution")
    
    # Test simple droid command
    test_prompt = "What is the current date and time?"
    print(f"Testing prompt: {test_prompt}")
    
    result = await agent.run_droid_command_for_code(test_prompt)
    print(f"Result: {result}")
    
    print("\n" + "=" * 50)
    print("🎯 Testing Code Generation")
    
    # Test code generation
    code_prompt = "Create a simple HTML file with 'Hello World' and save it as test.html"
    print(f"Testing code prompt: {code_prompt}")
    
    # Create a test directory
    test_dir = "/tmp/droid_test"
    os.makedirs(test_dir, exist_ok=True)
    
    result = await agent.run_droid_command_for_code(code_prompt, test_dir)
    print(f"Code generation result: {result}")
    
    # Check if file was created
    test_file = os.path.join(test_dir, "test.html")
    if os.path.exists(test_file):
        print("✅ File created successfully!")
        with open(test_file, 'r') as f:
            content = f.read()
            print(f"File content: {content[:100]}...")
    else:
        print("❌ File was not created")
    
    print("\n" + "=" * 50)
    print("🎉 Droid integration test complete!")

if __name__ == "__main__":
    asyncio.run(test_droid_integration())