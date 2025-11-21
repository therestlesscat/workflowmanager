"""
Unit tests for display modules
"""

import pytest
from modules.display.print_header import PrintHeaderModule
from modules.display.print_section import PrintSectionModule
from modules.display.print_separator import PrintSeparatorModule


@pytest.mark.unit
class TestPrintHeaderModule:
    """Test PrintHeaderModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = PrintHeaderModule()
        assert module.module_id == "display.print_header"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = PrintHeaderModule()
        input_names = [i.name for i in module.inputs]

        assert "text" in input_names
        assert "emoji" in input_names
        assert "width" in input_names

    def test_no_outputs(self):
        """Test module has no outputs (side-effect only)"""
        module = PrintHeaderModule()
        assert len(module.outputs) == 0

    def test_print_header_basic(self, execution_context, caplog):
        """Test printing basic header without emoji"""
        module = PrintHeaderModule()
        inputs = {"text": "TEST HEADER"}

        module.execute(inputs, execution_context)

        # Check output matches original script format
        output = caplog.text
        assert "=" * 80 in output
        assert "TEST HEADER" in output

    def test_print_header_with_emoji(self, execution_context, caplog):
        """Test printing header with emoji"""
        module = PrintHeaderModule()
        inputs = {
            "text": "GENERATED CAPTIONS",
            "emoji": "📝"
        }

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "📝 GENERATED CAPTIONS" in output
        assert "=" * 80 in output

    def test_print_header_custom_width(self, execution_context, caplog):
        """Test printing header with custom width"""
        module = PrintHeaderModule()
        inputs = {
            "text": "NARROW HEADER",
            "width": 40
        }

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "=" * 40 in output
        assert "NARROW HEADER" in output

    def test_validation_missing_text(self):
        """Test validation fails when text is missing"""
        module = PrintHeaderModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid
        assert "text" in error.lower()


@pytest.mark.unit
class TestPrintSectionModule:
    """Test PrintSectionModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = PrintSectionModule()
        assert module.module_id == "display.print_section"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = PrintSectionModule()
        input_names = [i.name for i in module.inputs]

        assert "text" in input_names
        assert "separator" in input_names
        assert "separator_width" in input_names

    def test_print_section_basic(self, execution_context, caplog):
        """Test printing basic section"""
        module = PrintSectionModule()
        inputs = {"text": "Section Name"}

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "### Section Name" in output

    def test_print_section_with_separator(self, execution_context, caplog):
        """Test printing section with separator"""
        module = PrintSectionModule()
        inputs = {
            "text": "Theme Colors",
            "separator": "─",
            "separator_width": 80
        }

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "### Theme Colors" in output
        assert "─" * 80 in output

    def test_validation_missing_text(self):
        """Test validation fails when text is missing"""
        module = PrintSectionModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert not is_valid


@pytest.mark.unit
class TestPrintSeparatorModule:
    """Test PrintSeparatorModule functionality"""

    def test_module_id(self):
        """Test module has correct ID"""
        module = PrintSeparatorModule()
        assert module.module_id == "display.print_separator"

    def test_inputs(self):
        """Test module declares correct inputs"""
        module = PrintSeparatorModule()
        input_names = [i.name for i in module.inputs]

        assert "character" in input_names
        assert "width" in input_names
        assert "newline_before" in input_names
        assert "newline_after" in input_names

    def test_print_separator_default(self, execution_context, caplog):
        """Test printing separator with defaults"""
        module = PrintSeparatorModule()
        inputs = {}

        module.execute(inputs, execution_context)

        output = caplog.text
        # Default is ─ character, 80 width
        assert "─" * 80 in output

    def test_print_separator_custom_character(self, execution_context, caplog):
        """Test printing separator with custom character"""
        module = PrintSeparatorModule()
        inputs = {
            "character": "=",
            "width": 60
        }

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "=" * 60 in output

    def test_print_separator_with_newlines(self, execution_context, caplog):
        """Test printing separator with newlines"""
        module = PrintSeparatorModule()
        inputs = {
            "character": "-",
            "width": 40,
            "newline_before": True,
            "newline_after": True
        }

        module.execute(inputs, execution_context)

        output = caplog.text
        assert "-" * 40 in output
        # Should have extra newlines around separator
        lines = output.strip().split('\n')
        assert len(lines) >= 3  # blank, separator, blank

    def test_validation_always_valid(self):
        """Test validation always passes (no required inputs)"""
        module = PrintSeparatorModule()
        inputs = {}

        is_valid, error = module.validate_inputs(inputs)
        assert is_valid
