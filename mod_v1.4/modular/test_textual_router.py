"""
Test script for TextualRouter
"""

from engine.textual_router import get_textual_router
from engine.status_display import get_status_display
import time


def workflow_logic():
    """
    Simulated workflow logic that runs in background thread
    """
    router = get_textual_router()
    display = get_status_display()

    # Start router
    router.start()

    # Write some messages
    router.write_info('Starting workflow...')
    router.write_info('Setting initial values...')

    # Set status values
    display.set_duration(60)
    time.sleep(0.5)

    display.set_tones(['Energetic', 'Confident'])
    time.sleep(0.5)

    display.set_theme('Neon Cityscape')
    time.sleep(0.5)

    router.write_info('Configuration complete')
    router.write_info('')

    # Simulate workflow steps
    for i in range(3):
        display.set_current_step(f"step{i}", f"Processing step {i+1}/3")
        router.write_info(f"Executing step {i+1}...")
        time.sleep(1)

    router.write_info('')
    router.write_info('Now testing user input...')

    # Test prompt
    name = router.prompt("What is your name? ")
    router.write_info(f"Hello, {name}!")

    color = router.prompt("What is your favorite color? ")
    router.write_info(f"Nice! {color} is a great color.")

    router.write_info('')
    router.write_info('Workflow completed successfully!')

    # Wait a bit before exiting
    time.sleep(2)

    # Exit app
    router.app.exit()


if __name__ == '__main__':
    router = get_textual_router()
    router.run(workflow_logic)
