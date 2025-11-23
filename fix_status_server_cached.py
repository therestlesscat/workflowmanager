"""
Complete update of status_server.py for cached token support
"""

with open('D:/openai/status_dev/status_server.py', 'r', encoding='utf-8') as f:
    content = f.read()

# 1. Update _format_token_line method
old_method = '''    def _format_token_line(self, token_dict: dict, token_type: str) -> str:
        """
        Format token line: type[model1: tokens ($cost), model2: tokens ($cost)]

        Args:
            token_dict: {"total": int, "by_model": [{"model": str, "prompt": int, "completion": int, "total": int}]}
            token_type: "prompt" | "completion" | "total"

        Returns:
            Formatted string like "prompt[gpt-4o: 1000 ($0.0025), gpt-4o-mini: 500 ($0.00008)]"
        """
        if not token_dict or not token_dict.get('by_model'):
            return f"{token_type}[0 ($0.00)]"

        parts = []
        for entry in token_dict['by_model']:
            model = entry['model']

            if token_type == "prompt":
                tokens = entry.get('prompt', 0)
                cost = self._calculate_cost(model, tokens, 0)['prompt_cost']
            elif token_type == "completion":
                tokens = entry.get('completion', 0)
                cost = self._calculate_cost(model, 0, tokens)['completion_cost']
            else:  # total
                tokens = entry.get('total', 0)
                prompt_tokens = entry.get('prompt', 0)
                completion_tokens = entry.get('completion', 0)
                cost = self._calculate_cost(model, prompt_tokens, completion_tokens)['total_cost']

            parts.append(f"{model}: {tokens:,} (${cost:.6f})")

        return f"{token_type}[{', '.join(parts)}]"'''

new_method = '''    def _format_token_line(self, token_dict: dict, token_type: str) -> str:
        """
        Format token line: type[model1: tokens ($cost), model2: tokens ($cost)]

        Args:
            token_dict: {"total": int, "by_model": [{"model": str, "prompt": int, "completion": int, "total": int, "cached": int}]}
            token_type: "prompt" | "completion" | "total" | "cached"

        Returns:
            Formatted string like "prompt[gpt-4o: 1000 ($0.0025), gpt-4o-mini: 500 ($0.00008)]"
        """
        if not token_dict or not token_dict.get('by_model'):
            return f"{token_type}[0 ($0.00)]"

        parts = []
        for entry in token_dict['by_model']:
            model = entry['model']

            if token_type == "prompt":
                tokens = entry.get('prompt', 0)
                cost = self._calculate_cost(model, tokens, 0, 0)['prompt_cost']
            elif token_type == "completion":
                tokens = entry.get('completion', 0)
                cost = self._calculate_cost(model, 0, tokens, 0)['completion_cost']
            elif token_type == "cached":
                tokens = entry.get('cached', 0)
                cost = self._calculate_cost(model, 0, 0, tokens)['cached_cost']
            else:  # total
                tokens = entry.get('total', 0)
                prompt_tokens = entry.get('prompt', 0)
                completion_tokens = entry.get('completion', 0)
                cached_tokens = entry.get('cached', 0)
                cost = self._calculate_cost(model, prompt_tokens, completion_tokens, cached_tokens)['total_cost']

            parts.append(f"{model}: {tokens:,} (${cost:.6f})")

        return f"{token_type}[{', '.join(parts)}]"'''

content = content.replace(old_method, new_method)

# 2. Update display sections to add cached line
# Last Call
old_last_call = '''                prompt_line = self._format_token_line(project.last_call_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.last_call_tokens_detailed, "completion")
                total_line = self._format_token_line(project.last_call_tokens_detailed, "total")
                table.add_row(f"[cyan]Last Call:[/cyan] {prompt_line} {completion_line} {total_line}")'''

new_last_call = '''                prompt_line = self._format_token_line(project.last_call_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.last_call_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.last_call_tokens_detailed, "cached")
                total_line = self._format_token_line(project.last_call_tokens_detailed, "total")
                table.add_row(f"[cyan]Last Call:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")'''

content = content.replace(old_last_call, new_last_call)

# Session
old_session = '''                prompt_line = self._format_token_line(project.session_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.session_tokens_detailed, "completion")
                total_line = self._format_token_line(project.session_tokens_detailed, "total")
                table.add_row(f"[cyan]Session:[/cyan] {prompt_line} {completion_line} {total_line}")'''

new_session = '''                prompt_line = self._format_token_line(project.session_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.session_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.session_tokens_detailed, "cached")
                total_line = self._format_token_line(project.session_tokens_detailed, "total")
                table.add_row(f"[cyan]Session:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")'''

content = content.replace(old_session, new_session)

# Total
old_total = '''                prompt_line = self._format_token_line(project.total_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.total_tokens_detailed, "completion")
                total_line = self._format_token_line(project.total_tokens_detailed, "total")
                table.add_row(f"[cyan]Total:[/cyan] {prompt_line} {completion_line} {total_line}")'''

new_total = '''                prompt_line = self._format_token_line(project.total_tokens_detailed, "prompt")
                completion_line = self._format_token_line(project.total_tokens_detailed, "completion")
                cached_line = self._format_token_line(project.total_tokens_detailed, "cached")
                total_line = self._format_token_line(project.total_tokens_detailed, "total")
                table.add_row(f"[cyan]Total:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")'''

content = content.replace(old_total, new_total)

# Write updated content
with open('D:/openai/status_dev/status_server.py', 'w', encoding='utf-8') as f:
    f.write(content)

print("OK - Updated status_server.py with complete cached token support")
print("OK - Updated _format_token_line method")
print("OK - Updated Last Call, Session, and Total display sections")
