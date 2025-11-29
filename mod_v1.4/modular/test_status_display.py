"""
Test script for status display
Run this to see the status display in action
"""

import time
import sys
import os

# Add parent directory to path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from engine.status_display import get_status_display

def main():
    print("Starting status display test...\n")

    # Get display instance
    display = get_status_display()

    # Start the display
    display.start()

    # Simulate workflow progression
    time.sleep(1)

    print("Setting duration...")
    display.set_duration(30)
    time.sleep(1)

    print("Setting tones...")
    display.set_tones(["Peaceful", "Centered", "Mindful"])
    time.sleep(1)

    print("Setting theme...")
    display.set_theme("Mindfulness / Meditation")
    time.sleep(1)

    print("Setting style options...")
    display.set_brightness("Balanced Neutral")
    display.set_visual_style("Realistic Grounded")
    display.set_motion_strength("Subtle")
    time.sleep(1)

    print("Setting aesthetic...")
    display.set_aesthetic(
        "Golden Hour Serenity",
        "Warm, diffused sunlight filtering through space with gentle amber tones"
    )
    time.sleep(1)

    print("Setting idea...")
    display.set_idea(
        "Person reading by window",
        "Quiet moment of contemplation with soft morning light illuminating pages"
    )
    time.sleep(1)

    print("Setting step 1...")
    display.set_current_step("step1", "Step 1: User Input & Concept Generation")
    time.sleep(2)

    print("Adding token usage (simulating API call)...")
    display.add_tokens(1234, 567, 1801)
    time.sleep(1)

    print("Setting step 2...")
    display.set_current_step("step2", "Step 2: Text-to-Image Prompt Generation")
    time.sleep(1)

    print("Adding more token usage...")
    display.add_tokens(2345, 890, 3235)
    time.sleep(1)

    print("Adding more token usage...")
    display.add_tokens(3456, 1234, 4690)
    time.sleep(2)

    print("Setting step 3...")
    display.set_current_step("step3", "Step 3: Image → Video Prompt Generation")
    time.sleep(1)

    print("Final token usage...")
    display.add_tokens(4567, 2000, 6567)
    time.sleep(2)

    print("\n--- Simulating workflow save/resume ---")
    print("Getting current state...")
    saved_state = display.get_state()
    print(f"Saved state: {saved_state}")
    time.sleep(2)

    print("\nResetting session tokens (simulating new session)...")
    display.reset_session_tokens()
    time.sleep(2)

    print("Adding new session tokens...")
    display.add_tokens(1000, 500, 1500)
    time.sleep(2)

    print("Notice: Session shows 1,500 but Total shows cumulative across all sessions!")
    time.sleep(3)

    print("\nStopping status display...")
    display.stop()

    print("\nTest complete! The status display:")
    print("  - Stayed at the top while messages scrolled below")
    print("  - Tracked both session and total tokens separately")
    print("  - Can save/load state for workflow resume")

if __name__ == "__main__":
    main()
