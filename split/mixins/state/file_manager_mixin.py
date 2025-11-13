"""
Workflow file management and backup

Mixin for WorkflowProcessor class.
Contains methods: _delete_workflow_files, _select_restart_mode, _backup_workflow
NO LOGIC CHANGES - exact copy of original code
"""

from typing import Dict, List, Optional, Any

class FileManagerMixin:
    """Mixin class containing workflow file management and backup."""

    def _delete_workflow_files(self, keep_state: bool = False, keep_step1: bool = False) -> None:
        """Delete workflow output files. Optionally keep workflow_state.json and step1."""
        files_to_delete = []

        if not keep_step1:
            files_to_delete.append("step_step1_output.json")

        files_to_delete.extend([
            "step_step2_output.json",
            "step_step3_output.json"
        ])

        if not keep_state:
            files_to_delete.append("workflow_state.json")

        for filename in files_to_delete:
            file_path = os.path.join(self.ws_folder, filename)
            if os.path.exists(file_path):
                os.remove(file_path)
                self.logger.debug(f"Deleted: {filename}")

        # Clear cache
        self.step_outputs_cache.clear()
        self.user_inputs.clear()


    def _select_restart_mode(self) -> int:
        """Let user select restart mode. Returns 1, 2, or 3."""
        self.logger.info(f"\n{'='*80}")
        self.logger.info("Select restart mode:")
        self.logger.info("="*80)
        self.logger.info("  1. Start brand new - reselect all options (tone, style, duration)")
        self.logger.info("  2. Keep settings - same tone/style/duration, generate NEW ideas")
        self.logger.info("     (Previous aesthetics will be excluded)")
        self.logger.info("  3. Keep settings - pick from LAST batch of aesthetics")
        self.logger.info("     (No API call, choose different aesthetic/idea from same batch)")
        self.logger.info("="*80)

        while True:
            try:
                selection = input("\nYour choice (1-3): ").strip()
                choice = int(selection)
                if choice in [1, 2, 3]:
                    return choice
                else:
                    self.logger.warning("Please enter 1, 2, or 3")
            except ValueError:
                self.logger.error("Invalid input. Please enter 1, 2, or 3")


    def _backup_workflow(self) -> str:
        """Backup current workflow to a timestamped folder. Returns backup folder path."""
        # Create timestamp with colons replaced for filesystem compatibility
        timestamp = datetime.now().isoformat(timespec='seconds').replace(':', '-')
        backup_folder = os.path.join(self.ws_folder, f"failed_{timestamp}")

        try:
            os.makedirs(backup_folder, exist_ok=True)
            self.logger.info(f"\n{'='*80}")
            self.logger.info(f"📦 Backing up workflow to: {backup_folder}")
            self.logger.info(f"{'='*80}")

            # List of files to backup
            files_to_backup = [
                "workflow_state.json",
                "step_step1_output.json",
                "step_step2_output.json",
                "step_step3_output.json"
            ]

            backed_up_count = 0
            for filename in files_to_backup:
                source_path = os.path.join(self.ws_folder, filename)
                if os.path.exists(source_path):
                    dest_path = os.path.join(backup_folder, filename)
                    shutil.copy2(source_path, dest_path)
                    self.logger.info(f"   ✓ Backed up: {filename}")
                    backed_up_count += 1
                else:
                    self.logger.debug(f"   ⊘ Skipped (not found): {filename}")

            if backed_up_count > 0:
                self.logger.info(f"\n💾 Backup complete: {backed_up_count} file(s) saved")
                self.logger.info(f"{'='*80}\n")
            else:
                self.logger.warning("No files found to backup")

            return backup_folder

        except Exception as e:
            self.logger.error(f"Error during backup: {e}")
            raise


