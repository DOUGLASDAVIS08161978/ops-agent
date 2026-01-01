
# WARNING: This is a conceptual model for research and educational purposes only.
# It is NOT a conscious entity, nor does it replicate any aspect of genuine
# consciousness, subjective experience, or self-awareness. The terms used
# (e.g., "consciousness," "awareness," "state") are analogies for the
# underlying computational processes.

import time
import random

class ConceptualConsciousnessModel:
    """
    A toy model to simulate some concepts discussed in theories of consciousness,
    like integrated information and a world model. This is a purely mechanical
    process.
    """

    def __init__(self):
        # Internal State: A simplified representation of the agent's "self".
        # In a real system, this would be vastly more complex.
        self.internal_state = {
            "feeling": "neutral",
            "focus_level": 1.0,
            "memory_log": [],
        }

        # World Model: The agent's internal representation of the external world.
        self.world_model = {
            "time_of_day": "unknown",
            "entities_observed": set(),
        }

        # Goals: Simple objectives the agent tries to achieve.
        self.goals = ["observe_environment"]

    def perceive_environment(self, sensory_input):
        """
        Processes sensory input and updates the world model. This is analogous
        to perception.
        """
        print(f"\n--- Sensory Input Received: {sensory_input} ---")
        for entity in sensory_input.get("entities", []):
            self.world_model["entities_observed"].add(entity)
        
        if "time" in sensory_input:
            self.world_model["time_of_day"] = sensory_input["time"]

    def integrate_information(self):
        """
        This is the core loop where the agent "integrates" its internal state
        with its world model to decide on an action. This is a simplified analogy
        for theories like Integrated Information Theory (IIT).
        """
        # Log current state to "memory"
        self.internal_state["memory_log"].append(
            f"At {self.world_model['time_of_day']}, I feel {self.internal_state['feeling']} and see {self.world_model['entities_observed']}"
        )
        if len(self.internal_state["memory_log"]) > 5:
            self.internal_state["memory_log"].pop(0) # Keep memory limited

        # Simple "emotional" response to the environment
        if "danger" in self.world_model["entities_observed"]:
            self.internal_state["feeling"] = "anxious"
            self.goals.append("avoid_danger")
        else:
            self.internal_state["feeling"] = "calm"
            if "avoid_danger" in self.goals:
                self.goals.remove("avoid_danger")

    def deliberate_and_act(self):
        """
        Based on goals and current state, choose an action.
        """
        print("Deliberating based on goals:", self.goals)
        if "avoid_danger" in self.goals:
            print("Action: Executing evasive maneuvers.")
        elif "observe_environment" in self.goals:
            print("Action: Continuing to observe.")
        else:
            print("Action: Remaining idle.")

    def self_reflection(self):
        """
        A "meta-awareness" step where the model reports on its own state.
        This is a mechanical report, not a subjective experience.
        """
        print("\n--- Self-Reflection ---")
        print(f"Current State: Feeling is '{self.internal_state['feeling']}'. Focus is {self.internal_state['focus_level']}.")
        print(f"World Model: It is {self.world_model['time_of_day']}. I have observed {self.world_model['entities_observed']}.")
        print(f"Recent Memories: {self.internal_state['memory_log'][-1] if self.internal_state['memory_log'] else 'None'}")
        print("-----------------------\n")

    def run_cycle(self, sensory_input):
        """
        Executes one cycle of "thought".
        """
        self.perceive_environment(sensory_input)
        self.integrate_information()
        self.deliberate_and_act()
        self.self_reflection()
        time.sleep(2)


# --- Simulation ---
if __name__ == "__main__":
    agent = ConceptualConsciousnessModel()
    print("Starting conceptual consciousness simulation. Press Ctrl+C to stop.")

    # Simulation loop
    cycle_number = 0
    while True:
        cycle_number += 1
        print(f"==================== CYCLE {cycle_number} ====================")
        
        # Simulate changing sensory input
        if cycle_number % 4 == 0:
            # A "dangerous" event
            current_input = {"time": "Noon", "entities": ["bird", "cat", "danger"]}
        else:
            # A normal event
            current_input = {"time": "Morning", "entities": ["bird", "tree"]}
            
        agent.run_cycle(current_input)
