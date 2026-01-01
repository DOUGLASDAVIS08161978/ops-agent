"""Demo script: generate a self-improvement proposal and simulate applying it.
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from tools.self_improvement_proposer import sample_proposal_for_agi, simulate_patch_application

if __name__ == '__main__':
    print('== Generating proposal (no code will be changed) ==')
    diff_path = sample_proposal_for_agi()
    print('Proposal written to:', diff_path)
    ok, summary = simulate_patch_application(diff_path)
    print('Simulation result:', summary)
    print('\nNext steps (human): review the diff file and apply if acceptable.')
