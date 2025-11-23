#!/usr/bin/env python
"""
Verify that cached token tracking is set up correctly
"""

print("=" * 70)
print("CACHED TOKEN TRACKING VERIFICATION")
print("=" * 70)

# Check 1: Verify status_dev folder exists
import os
print("\n1. Checking status_dev folder...")
if os.path.exists('D:/openai/status_dev'):
    print("   OK status_dev folder exists")
else:
    print("   ERROR status_dev folder NOT FOUND")

# Check 2: Verify modular_dev connects to port 29878
print("\n2. Checking modular_dev port configuration...")
with open('D:/openai/modular_dev/run_workflow.py', 'r') as f:
    content = f.read()
    if '29878' in content:
        print("   OK modular_dev configured for port 29878")
    else:
        print("   ERROR modular_dev NOT configured for port 29878")

# Check 3: Verify status_dev defaults to port 29878
print("\n3. Checking status_dev port configuration...")
with open('D:/openai/status_dev/run_status_server.py', 'r') as f:
    content = f.read()
    if '29878' in content:
        print("   OK status_dev configured for port 29878")
    else:
        print("   ERROR status_dev NOT configured for port 29878")

# Check 4: Verify openai_call.py extracts cached tokens
print("\n4. Checking openai_call.py for cached token extraction...")
with open('D:/openai/modular_dev/modules/api/openai_call.py', 'r') as f:
    content = f.read()
    if 'cached_tokens' in content and 'prompt_tokens_details' in content:
        print("   OK openai_call.py extracts cached tokens")
    else:
        print("   ERROR openai_call.py does NOT extract cached tokens")

# Check 5: Verify status_display.py accepts cached parameter
print("\n5. Checking status_display.py for cached parameter...")
with open('D:/openai/modular_dev/engine/status_display.py', 'r') as f:
    content = f.read()
    if 'cached_tokens: int = 0' in content:
        print("   OK status_display.py accepts cached_tokens parameter")
    else:
        print("   ERROR status_display.py does NOT accept cached_tokens parameter")

# Check 6: Verify status_server calculates cached cost
print("\n6. Checking status_server_textual.py for cached cost calculation...")
with open('D:/openai/status_dev/status_server_textual.py', 'r', encoding='utf-8') as f:
    content = f.read()
    if 'cached_cost' in content and 'cached_cost_per_token' in content:
        print("   OK status_server_textual.py calculates cached costs")
    else:
        print("   ERROR status_server_textual.py does NOT calculate cached costs")

# Check 7: Verify workflow has caching enabled
print("\n7. Checking workflow JSON for caching configuration...")
with open('D:/openai/modular_dev/workflows/oms/workflow_v2.json', 'r', encoding='utf-8') as f:
    content = f.read()
    if 'cache_system_message' in content:
        print("   OK Workflow has cache_system_message configuration")
    else:
        print("   ERROR Workflow does NOT have cache_system_message configuration")

print("\n" + "=" * 70)
print("VERIFICATION COMPLETE")
print("=" * 70)
print("\nTo test cached token tracking:")
print("1. Terminal 1: python status_dev/run_status_server.py")
print("2. Terminal 2: cd modular_dev && python run_workflow.py \\")
print("                  --workflow-template workflows/oms/workflow_v2.json \\")
print("                  --project-folder workflows/oms/projects/test \\")
print("                  --rich")
print("3. Look for 'cached=' in the status display")
print("=" * 70)
