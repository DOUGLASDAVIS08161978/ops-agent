"""Generate human-reviewable self-improvement proposals (diffs) without applying them.

This module reads files, applies suggested text edits in memory, and writes unified
patch diffs to the proposals/ directory for review. It never mutates the working tree.
"""
import difflib
import os
from typing import Dict, Tuple

PROPOSAL_DIR = 'proposals'

os.makedirs(PROPOSAL_DIR, exist_ok=True)


def make_proposal(changes: Dict[str, str], title: str = 'proposal') -> str:
    """changes: mapping from file_path -> new_file_content
    returns path to written diff file
    """
    diffs = []
    for path, new_content in changes.items():
        if not os.path.exists(path):
            old_lines = []
        else:
            with open(path, 'r', encoding='utf-8') as f:
                old_lines = f.read().splitlines()
        new_lines = new_content.splitlines()
        ud = difflib.unified_diff(old_lines, new_lines, fromfile=f'a/{path}', tofile=f'b/{path}', lineterm='')
        diffs.extend(list(ud))

    if not diffs:
        raise ValueError('No diffs generated')

    fname = os.path.join(PROPOSAL_DIR, f'{title}.diff')
    with open(fname, 'w', encoding='utf-8') as f:
        f.write('\n'.join(diffs) + '\n')

    # also write a README entry
    meta = os.path.join(PROPOSAL_DIR, f'{title}.md')
    with open(meta, 'w', encoding='utf-8') as f:
        f.write(f'# Proposal: {title}\n')
        f.write('\nThis is a generated proposal for human review. It contains a unified diff in the .diff file. Do NOT apply automatically.\n')

    return fname


def sample_proposal_for_agi():
    # Example: small, safe change — add more informative logging to agi_web_browser.py
    path = 'agi_web_browser.py'
    with open(path, 'r', encoding='utf-8') as f:
        content = f.read()

    new_content = content.replace(
        "print(\"--- AGI BROWSER SIMULATION START ---\")",
        "print(\"--- AGI BROWSER SIMULATION START ---\")\nprint(\"NOTE: Running in SANDBOXED MODE (no real web interactions).\")",
    )

    return make_proposal({path: new_content}, title='add-sandbox-note')


def simulate_patch_application(diff_path: str) -> Tuple[bool, str]:
    """Simulate what would happen if the patch were applied.
    Returns (ok, summary_message)
    """
    if not os.path.exists(diff_path):
        return False, 'diff not found'
    with open(diff_path, 'r', encoding='utf-8') as f:
        diff = f.read()

    # For simulation: report the files that would be changed and number of lines added/removed
    files_changed = set()
    adds = 0
    removes = 0
    for line in diff.splitlines():
        if line.startswith('+++ b/'):
            files_changed.add(line[len('+++ b/'):])
        elif line.startswith('+') and not line.startswith('+++'):
            adds += 1
        elif line.startswith('-') and not line.startswith('---'):
            removes += 1
    summary = f"Simulated patch: files={sorted(files_changed)}, +{adds}/-{removes} lines"
    return True, summary

if __name__ == '__main__':
    diff = sample_proposal_for_agi()
    ok, summary = simulate_patch_application(diff)
    print('written diff:', diff)
    print('simulation:', summary)
