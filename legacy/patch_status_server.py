"""
Carefully patch status_server.py for cached token support
"""
import re

with open('D:/openai/status_dev/status_server.py', 'r', encoding='utf-8') as f:
    lines = f.readlines()

output_lines = []
i = 0
while i < len(lines):
    line = lines[i]

    # 1. Update _calculate_cost signature
    if '    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int) -> dict:' in line:
        output_lines.append('    def _calculate_cost(self, model: str, prompt_tokens: int, completion_tokens: int, cached_tokens: int = 0) -> dict:\n')
        i += 1
        continue

    # 2. Update docstring
    if '        """Calculate cost for given model and tokens"""' in line:
        output_lines.append('        """Calculate cost for given model and tokens, including cached tokens"""\n')
        i += 1
        continue

    # 3. Add cached cost calculation in the model found section
    if '                prompt_cost = prompt_tokens * prompt_cost_per_token' in line:
        output_lines.append(line)
        i += 1
        output_lines.append(lines[i])  # completion_cost line
        i += 1
        # Add cached cost lines
        output_lines.append('                # Cached tokens are 90% cheaper (10% of normal cost)\n')
        output_lines.append('                cached_cost_per_token = prompt_cost_per_token * 0.1\n')
        output_lines.append('                cached_cost = cached_tokens * cached_cost_per_token\n')
        output_lines.append('\n')
        continue

    # 4. Update return in model found section
    if "                return {" in line and i > 0 and 'completion_cost' in lines[i-1]:
        output_lines.append(line)
        i += 1
        output_lines.append(lines[i])  # prompt_cost line
        i += 1
        output_lines.append(lines[i])  # completion_cost line
        i += 1
        # Add cached_cost and update total_cost
        output_lines.append("                    'cached_cost': cached_cost,\n")
        # Replace total_cost line
        if "'total_cost':" in lines[i]:
            output_lines.append("                    'total_cost': prompt_cost + completion_cost + cached_cost\n")
            i += 1
        continue

    # 5. Update fallback return
    if '        return {' in line and i > 0 and 'prompt_ratio' in lines[i-1]:
        output_lines.append(line)
        i += 1
        output_lines.append(lines[i])  # prompt_cost line
        i += 1
        output_lines.append(lines[i])  # completion_cost line
        i += 1
        # Add cached_cost
        output_lines.append("            'cached_cost': 0,\n")
        output_lines.append(lines[i])  # total_cost line
        i += 1
        continue

    # 6. Update _format_token_line docstring
    if '            token_type: "prompt" | "completion" | "total"' in line:
        output_lines.append('            token_type: "prompt" | "completion" | "total" | "cached"\n')
        i += 1
        continue

    # 7. Add cached elif in _format_token_line
    if '            elif token_type == "completion":' in line:
        output_lines.append(line)
        i += 1
        output_lines.append(lines[i])  # tokens = ...
        i += 1
        output_lines.append(lines[i])  # cost = ...
        i += 1
        # Add cached section
        output_lines.append('            elif token_type == "cached":\n')
        output_lines.append('                tokens = entry.get(\'cached\', 0)\n')
        output_lines.append('                cost = self._calculate_cost(model, 0, 0, tokens)[\'cached_cost\']\n')
        continue

    # 8. Update total section in _format_token_line to include cached
    if '            else:  # total' in line and i < len(lines) - 3:
        output_lines.append(line)
        i += 1
        output_lines.append(lines[i])  # tokens = ...
        i += 1
        output_lines.append(lines[i])  # prompt_tokens = ...
        i += 1
        output_lines.append(lines[i])  # completion_tokens = ...
        i += 1
        # Add cached_tokens
        output_lines.append('                cached_tokens = entry.get(\'cached\', 0)\n')
        # Update cost calculation
        if 'cost = self._calculate_cost' in lines[i]:
            output_lines.append('                cost = self._calculate_cost(model, prompt_tokens, completion_tokens, cached_tokens)[\'total_cost\']\n')
            i += 1
        continue

    # 9. Update display sections - Last Call
    if'                total_line = self._format_token_line(project.last_call_tokens_detailed, "total")' in line:
        # Add cached line before total
        output_lines.append('                cached_line = self._format_token_line(project.last_call_tokens_detailed, "cached")\n')
        output_lines.append(line)
        i += 1
        # Update the table.add_row line
        if 'table.add_row(f"[cyan]Last Call:[/cyan]' in lines[i]:
            output_lines.append('                table.add_row(f"[cyan]Last Call:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            i += 1
        continue

    # 10. Update display sections - Session
    if '                total_line = self._format_token_line(project.session_tokens_detailed, "total")' in line:
        output_lines.append('                cached_line = self._format_token_line(project.session_tokens_detailed, "cached")\n')
        output_lines.append(line)
        i += 1
        if 'table.add_row(f"[cyan]Session:[/cyan]' in lines[i]:
            output_lines.append('                table.add_row(f"[cyan]Session:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            i += 1
        continue

    # 11. Update display sections - Total
    if '                total_line = self._format_token_line(project.total_tokens_detailed, "total")' in line:
        output_lines.append('                cached_line = self._format_token_line(project.total_tokens_detailed, "cached")\n')
        output_lines.append(line)
        i += 1
        if 'table.add_row(f"[cyan]Total:[/cyan]' in lines[i]:
            output_lines.append('                table.add_row(f"[cyan]Total:[/cyan] {prompt_line} {completion_line} {cached_line} {total_line}")\n')
            i += 1
        continue

    # Default: keep the line as is
    output_lines.append(line)
    i += 1

# Write patched file
with open('D:/openai/status_dev/status_server.py', 'w', encoding='utf-8') as f:
    f.writelines(output_lines)

print("OK - Patched status_server.py successfully")
