"""
Update status_server.py (Rich-based) display to show cached tokens
"""

with open('D:/openai/status_dev/status_server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

# Find and update _format_token_line method to pass cached_tokens
updated_lines = []
in_format_token_line = False

for i, line in enumerate(lines):
    if 'def _format_token_line' in line:
        in_format_token_line = True

    # Update the total cost calculation line to include cached
    if in_format_token_line and 'cost = self._calculate_cost(model, prompt_tokens, completion_tokens)' in line:
        # Get cached tokens
        updated_lines.append('                cached_tokens = entry.get(\'cached\', 0)\n')
        updated_lines.append('                cost = self._calculate_cost(model, prompt_tokens, completion_tokens, cached_tokens)[\'total_cost\']\n')
        in_format_token_line = False
        continue

    updated_lines.append(line)

# Now update the display section to add cached line
with open('D:/openai/status_dev/status_server.py', 'w', encoding='utf-8') as f:
    in_last_call = False
    in_session = False
    in_total = False
    skip_next = False

    for i, line in enumerate(updated_lines):
        if skip_next:
            skip_next = False
            f.write(line)
            continue

        # Find Last Call section and add cached line
        if '# Last Call' in line and 'table.add_row(f"[cyan]Last Call:[/cyan]' not in line:
            in_last_call = True
            f.write(line)
        elif in_last_call and 'table.add_row(f"[cyan]Last Call:[/cyan]' in line:
            # Add cached line before this
            f.write('                cached_line = self._format_token_line(project.last_call_tokens_detailed, "cached")\n')
            f.write('                table.add_row(f"[cyan]Last Call:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            in_last_call = False
            skip_next = True  # Skip the original line
        elif '# Session' in line and 'table.add_row(f"[cyan]Session:[/cyan]' not in line:
            in_session = True
            f.write(line)
        elif in_session and 'table.add_row(f"[cyan]Session:[/cyan]' in line:
            f.write('                cached_line = self._format_token_line(project.session_tokens_detailed, "cached")\n')
            f.write('                table.add_row(f"[cyan]Session:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            in_session = False
            skip_next = True
        elif '# Total' in line and 'if project.total_tokens_detailed.get' in updated_lines[i+1] if i+1 < len(updated_lines) else False:
            in_total = True
            f.write(line)
        elif in_total and 'table.add_row(f"[cyan]Total:[/cyan]' in line:
            f.write('                cached_line = self._format_token_line(project.total_tokens_detailed, "cached")\n')
            f.write('                table.add_row(f"[cyan]Total:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            in_total = False
            skip_next = True
        else:
            f.write(line)

print("Updated status_server.py display to show cached tokens")
