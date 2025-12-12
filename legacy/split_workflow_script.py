"""
Split workflow_processor.py into manageable chunks.
This is NOT a refactor - just splitting the file into logical pieces.
"""

import os
import re

print("Splitting workflow_processor.py into manageable chunks...")
print()

# Create split folder
split_folder = "split"
if not os.path.exists(split_folder):
    os.makedirs(split_folder)
    print(f"[OK] Created folder: {split_folder}")
else:
    print(f"[INFO] Folder already exists: {split_folder}")

# Read the original file
with open('workflow_processor.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

print(f"[INFO] Read {len(lines)} lines from workflow_processor.py")
print()

# ============================================================================
# FILE 1: helpers.py
# Contains: imports, ValidationRerunRequested, ConditionalFormatter, timer_worker
# Lines: 1-45
# ============================================================================

helpers_content = """\"\"\"
Helper classes and utilities for the workflow processor.
Extracted from workflow_processor.py - no changes to logic.
\"\"\"

import logging
from logging import Formatter
import threading
import time

"""

# Add ValidationRerunRequested, ConditionalFormatter, timer_worker
# Find these in the original (lines ~17-45)
for i, line in enumerate(lines):
    line_num = i + 1
    if line_num >= 17 and line_num <= 45:
        helpers_content += line

with open(f'{split_folder}/helpers.py', 'w', encoding='utf-8') as f:
    f.write(helpers_content)
print("[OK] Created split/helpers.py (ValidationRerunRequested, ConditionalFormatter, timer_worker)")

# ============================================================================
# FILE 2: ai_providers.py
# Contains: AIProvider, OpenAIProvider, ClaudeProvider
# Lines: 46-527
# ============================================================================

ai_providers_content = """\"\"\"
AI Provider classes for OpenAI and Claude APIs.
Extracted from workflow_processor.py - no changes to logic.
\"\"\"

from abc import ABC, abstractmethod
from typing import Dict, Optional, Any
import json
import logging
import os
from openai import OpenAI
from anthropic import Anthropic
import time

"""

# Add the provider classes (lines 46-527)
for i, line in enumerate(lines):
    line_num = i + 1
    if line_num >= 46 and line_num <= 527:
        ai_providers_content += line

with open(f'{split_folder}/ai_providers.py', 'w', encoding='utf-8') as f:
    f.write(ai_providers_content)
print("[OK] Created split/ai_providers.py (AIProvider, OpenAIProvider, ClaudeProvider)")

# ============================================================================
# FILE 3: workflow_processor.py
# Contains: WorkflowProcessor class
# Lines: 528-6666
# ============================================================================

processor_imports = """\"\"\"
Main WorkflowProcessor class.
Extracted from workflow_processor.py - no changes to logic.
\"\"\"

import argparse
import json
import os
import logging
from typing import Dict, List, Optional, Any
from datetime import datetime
import sys
import re
from pathlib import Path

# Import from split files
from helpers import ValidationRerunRequested, ConditionalFormatter, timer_worker
from ai_providers import AIProvider, OpenAIProvider, ClaudeProvider

"""

processor_content = processor_imports

# Add the WorkflowProcessor class (lines 528-6666)
for i, line in enumerate(lines):
    line_num = i + 1
    if line_num >= 528 and line_num <= 6666:
        processor_content += line

with open(f'{split_folder}/workflow_processor.py', 'w', encoding='utf-8') as f:
    f.write(processor_content)
print("[OK] Created split/workflow_processor.py (WorkflowProcessor class)")

# ============================================================================
# FILE 4: main.py
# Contains: main() function and entry point
# Lines: 1-16 (imports) + 6667-end
# ============================================================================

main_content = """\"\"\"
Main entry point for the workflow processor.
Extracted from workflow_processor.py - no changes to logic.
\"\"\"

import argparse
import os
import logging

# Import from split files
from helpers import ConditionalFormatter
from workflow_processor import WorkflowProcessor

"""

# Add main() function (lines 6667-end)
for i, line in enumerate(lines):
    line_num = i + 1
    if line_num >= 6667:
        main_content += line

# Add the if __name__ == "__main__" block if it doesn't exist
if 'if __name__ == "__main__":' not in main_content:
    main_content += '\n\nif __name__ == "__main__":\n    main()\n'

with open(f'{split_folder}/main.py', 'w', encoding='utf-8') as f:
    f.write(main_content)
print("[OK] Created split/main.py (main() function and entry point)")

print()
print("=" * 70)
print("SPLIT COMPLETE!")
print("=" * 70)
print()
print("Files created in 'split' folder:")
print("  1. helpers.py          - Helper classes and utilities")
print("  2. ai_providers.py     - AI provider classes")
print("  3. workflow_processor.py - Main WorkflowProcessor class")
print("  4. main.py             - Entry point")
print()
print("To run the split version:")
print("  cd split")
print("  python main.py --workflow_template ../workflow.json --project_folder ../test -v")
print()
