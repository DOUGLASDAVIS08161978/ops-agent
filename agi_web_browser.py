"""agi_web_browser.py

Sandboxed, toy "AGI web browsing" simulation.

Important safety notes:
- This code does NOT browse the real web.
- It does NOT create real accounts on external services.
- It does NOT generate real API keys for third-party providers.
- It can simulate form filling/clicking on in-memory pages and store *local*
    demo credentials/tokens in a local JSON vault with redacted output.
- "Self-improvement" here means generating human-reviewable suggestions; the
    system does not autonomously modify its own source code.
"""

import hashlib
import json
import os
import secrets
import time

# --- Core Cognitive Architecture ---

class GlobalWorkspace:
    """
    A central hub for broadcasting information across different "cognitive" modules.
    Inspired by Global Workspace Theory (GWT).
    """
    def __init__(self):
        self.broadcast_log = []
        self.subscribers = {}

    def subscribe(self, module_name, module):
        self.subscribers[module_name] = module
        print(f"INFO: {module_name} has subscribed to the Global Workspace.")

    def broadcast(self, source_module, event_type, payload):
        content = {"source": source_module, "type": event_type, "payload": payload}
        print(f"\nBROADCAST from {source_module} ({event_type}): {json.dumps(payload, indent=2)}")
        self.broadcast_log.append(content)
        for name, sub in self.subscribers.items():
            if name != source_module: # Don't broadcast back to the source
                sub.receive_broadcast(content)

# --- External World Interaction Modules ---

class WebDOMRepresentation:
    """A simplified representation of a webpage's Document Object Model (DOM)."""
    def __init__(self, elements):
        self.elements = elements
        self.values = {}

    def get_element(self, identifier_type, value):
        for el in self.elements:
            if el.get(identifier_type) == value:
                return el
        return None

    def set_value(self, element_id, value):
        self.values[element_id] = value

    def get_value(self, element_id, default=""):
        return self.values.get(element_id, default)


class SandboxVault:
    """Stores simulated accounts and tokens locally for this demo.

    - Passwords are stored as salted SHA-256 hashes.
    - Tokens are generated for demo purposes only and are never printed in full.
    """

    def __init__(self, path="sandbox_vault.json", reset=True):
        self.path = path
        if reset:
            self._write({"accounts": {}, "tokens": {}})
        elif not os.path.exists(self.path):
            self._write({"accounts": {}, "tokens": {}})

    def _read(self):
        with open(self.path, "r", encoding="utf-8") as f:
            return json.load(f)

    def _write(self, data):
        with open(self.path, "w", encoding="utf-8") as f:
            json.dump(data, f, indent=2, sort_keys=True)

    def _hash_password(self, password, salt_hex):
        h = hashlib.sha256()
        h.update(bytes.fromhex(salt_hex))
        h.update(password.encode("utf-8"))
        return h.hexdigest()

    def create_account(self, username, password):
        data = self._read()
        if username in data["accounts"]:
            return {"ok": False, "error": "account_already_exists"}
        salt = secrets.token_hex(16)
        pwd_hash = self._hash_password(password, salt)
        data["accounts"][username] = {"salt": salt, "pwd_hash": pwd_hash}
        self._write(data)
        return {"ok": True, "username": username}

    def issue_token(self, username, label="default"):
        data = self._read()
        if username not in data["accounts"]:
            return {"ok": False, "error": "unknown_account"}
        token = secrets.token_hex(20)
        key = f"{username}:{label}"
        data["tokens"][key] = {"token": token, "issued_at": int(time.time())}
        self._write(data)
        return {"ok": True, "token_prefix": token[:6] + "...", "label": label}

class WebInteractionModule:
    """Handles direct interaction with a web page."""
    def __init__(self, module_name, global_workspace, vault):
        self.name = module_name
        self.workspace = global_workspace
        self.current_page = None
        self.vault = vault

    def load_page(self, page_elements):
        self.current_page = WebDOMRepresentation(page_elements)
        self.workspace.broadcast(self.name, "page_loaded", {"elements": self.current_page.elements})

    def load_site(self, site_map, start_page='home'):
        """Load a site map and open the start page."""
        self.site_map = site_map
        self.current_page_id = start_page
        if start_page in self.site_map:
            self.load_page(self.site_map[start_page]['elements'])
        else:
            self.load_page([])

    def perform_action(self, action):
        print(f"ACTION: {self.name} is executing: {action}")

        if not self.current_page:
            self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "no_page_loaded"})
            return

        # Typing into inputs
        if action["type"] == "type_text":
            element = self.current_page.get_element("id", action["element_id"])
            if element and element.get("type") == "input":
                self.current_page.set_value(action["element_id"], action.get("text", ""))
                self.workspace.broadcast(self.name, "action_result", {"action": action, "result": "ok"})
            else:
                self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "element_not_input"})
            return

        # Generic click handling: buttons, links
        if action["type"] == "click":
            element = self.current_page.get_element("id", action["element_id"])
            if not element:
                self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "element_not_found"})
                return

            # Link navigation
            if element.get('type') == 'link' and element.get('href'):
                href = element.get('href')
                if href in getattr(self, 'site_map', {}):
                    self.current_page_id = href
                    self.load_page(self.site_map[href]['elements'])
                    self.workspace.broadcast(self.name, "action_result", {"action": action, "result": f"navigated:{href}"})
                else:
                    self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "bad_href"})
                return

            # Button behaviors
            if element.get('type') == 'button':
                # Submit actions (form submission)
                if element.get('action') == 'submit' and element.get('on_submit'):
                    # collect inputs present on page
                    vals = {}
                    for el in self.current_page.elements:
                        if el.get('type') == 'input':
                            vals[el.get('id')] = self.current_page.get_value(el.get('id'))
                    on = element.get('on_submit')
                    if on == 'create_account':
                        username = vals.get('username')
                        password = vals.get('password')
                        if not username or not password:
                            self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "missing_fields"})
                            return
                        res = self.vault.create_account(username=username, password=password)
                        if res.get('ok'):
                            # navigate to success page if provided
                            succ = element.get('success_page')
                            if succ and succ in getattr(self, 'site_map', {}):
                                self.current_page_id = succ
                                self.load_page(self.site_map[succ]['elements'])
                            self.workspace.broadcast(self.name, "action_result", {"action": action, "result": {"created": username}})
                        else:
                            self.workspace.broadcast(self.name, "action_error", {"action": action, "error": res.get('error')})
                        return

                    # generic submit no-op
                    self.workspace.broadcast(self.name, "action_result", {"action": action, "result": vals})
                    return

                # Button with on_click
                if element.get('on_click') == 'increment_counter':
                    cnt = getattr(self, 'counter', 0) + 1
                    self.counter = cnt
                    self.workspace.broadcast(self.name, "action_result", {"action": action, "result": {'counter': cnt}})
                    return

                # Simple navigation via data-target
                if element.get('data_target') and element.get('data_target') in getattr(self, 'site_map', {}):
                    tgt = element.get('data_target')
                    self.current_page_id = tgt
                    self.load_page(self.site_map[tgt]['elements'])
                    self.workspace.broadcast(self.name, "action_result", {"action": action, "result": f"navigated:{tgt}"})
                    return

            # Default: unknown click
            self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "unknown_click"})
            return

        # Read text
        if action["type"] == "read_text":
            element = self.current_page.get_element("id", action["element_id"])
            if element and "text" in element:
                self.workspace.broadcast(self.name, "action_result", {"action": action, "result": element["text"]})
            else:
                self.workspace.broadcast(self.name, "action_error", {"action": action, "error": "missing_text"})
            return

    def receive_broadcast(self, content):
        if content["type"] == "execute_web_action":
            self.perform_action(content["payload"])

# --- Internal Cognitive Modules ---

class LongTermMemoryModule:
    """Stores and retrieves learned facts and successful plans."""
    def __init__(self, module_name, global_workspace):
        self.name = module_name
        self.workspace = global_workspace
        self.facts = {"user_preference": "metric_units"}
        self.successful_plans = {}

    def receive_broadcast(self, content):
        if content["type"] == "query_memory":
            query = content["payload"]["query"]
            result = self.successful_plans.get(query)
            self.workspace.broadcast(self.name, "memory_response", {"query": query, "result": result})
        elif content["type"] == "store_plan":
            plan_key = content["payload"]["goal"]
            plan = content["payload"]["plan"]
            self.successful_plans[plan_key] = plan
            print(f"INFO: {self.name} stored a new plan for goal: '{plan_key}'")

class ExternalTools:
    """A collection of simulated external APIs the AGI can use."""
    class WeatherAPI:
        def get_forecast(self, location):
            return f"Sunny with a high of 25°C in {location}."
    
    class Calculator:
        def calculate(self, expression):
            try:
                return f"The answer is {eval(expression)}."
            except:
                return "Invalid expression."

    class SandboxTokenIssuer:
        def __init__(self, vault):
            self.vault = vault

        def issue_token(self, username, label="default"):
            return self.vault.issue_token(username=username, label=label)

class ToolUseModule:
    """Allows the AGI to select and use external tools."""
    def __init__(self, module_name, global_workspace, vault):
        self.name = module_name
        self.workspace = global_workspace
        self.tools = {
            "weather": ExternalTools.WeatherAPI(),
            "calculator": ExternalTools.Calculator(),
            "sandbox_token": ExternalTools.SandboxTokenIssuer(vault),
        }

    def use_tool(self, tool_name, params):
        if tool_name == "weather":
            result = self.tools["weather"].get_forecast(params["location"])
        elif tool_name == "calculator":
            result = self.tools["calculator"].calculate(params["expression"])
        elif tool_name == "sandbox_token":
            result = self.tools["sandbox_token"].issue_token(
                username=params.get("username", ""),
                label=params.get("label", "default"),
            )
        else:
            result = "Tool not found."
        
        self.workspace.broadcast(self.name, "tool_result", {"tool": tool_name, "result": result})

    def receive_broadcast(self, content):
        if content["type"] == "execute_tool":
            self.use_tool(content["payload"]["tool_name"], content["payload"]["params"])

class GoalPlannerModule:
    """Manages high-level goals and breaks them down into actionable plans."""
    def __init__(self, module_name, global_workspace):
        self.name = module_name
        self.workspace = global_workspace
        self.goals = []
        self.current_plan = []
        self.current_goal = None
        self.last_plan = []

    def set_goal(self, goal_description):
        print(f"INFO: {self.name} received new goal: '{goal_description}'")
        self.current_goal = goal_description
        self.goals.append({"description": goal_description, "status": "pending"})
        self.workspace.broadcast(self.name, "query_memory", {"query": goal_description})

    def create_plan(self, goal_description):
        print(f"INFO: {self.name} is creating a new plan for: '{goal_description}'")
        # Advanced planning: Decompose goal and decide if a tool or web action is needed.
        goal_l = goal_description.lower()
        if "weather" in goal_l and "london" in goal_l:
            # This plan involves using the web browser
            plan = [
                {"module": "WebInteractionModule", "action": {"type": "click", "element_id": "search_btn"}},
                {"module": "WebInteractionModule", "action": {"type": "read_text", "element_id": "result_1"}},
            ]
        elif "create sandbox account" in goal_l:
            # This plan involves simulated form fill + submit
            plan = [
                {"module": "WebInteractionModule", "action": {"type": "type_text", "element_id": "username", "text": "demo_user"}},
                {"module": "WebInteractionModule", "action": {"type": "type_text", "element_id": "password", "text": "(redacted)"}},
                {"module": "WebInteractionModule", "action": {"type": "click", "element_id": "submit_signup"}},
            ]
        elif "issue sandbox token" in goal_l:
            # This plan uses a sandbox-only token issuer.
            plan = [
                {
                    "module": "ToolUseModule",
                    "action": {"tool_name": "sandbox_token", "params": {"username": "demo_user", "label": "demo"}},
                }
            ]
        elif "calculate" in goal_l:
            # This plan involves using a tool
            expression = goal_description.split("calculate ")[1]
            plan = [
                {"module": "ToolUseModule", "action": {"tool_name": "calculator", "params": {"expression": expression}}},
            ]
        else:
            plan = []

        self.current_plan = list(plan)
        self.last_plan = list(plan)
        self.workspace.broadcast(self.name, "new_plan", {"goal": goal_description, "plan": plan})
        self.execute_next_step()

    def execute_next_step(self):
        if not self.current_plan:
            print("INFO: Plan complete.")
            if self.current_goal and self.last_plan:
                self.workspace.broadcast(self.name, "store_plan", {"goal": self.current_goal, "plan": self.last_plan})
            return

        step = self.current_plan.pop(0)
        if step["module"] == "WebInteractionModule":
            self.workspace.broadcast(self.name, "execute_web_action", step["action"])
        elif step["module"] == "ToolUseModule":
            self.workspace.broadcast(self.name, "execute_tool", step["action"])

    def receive_broadcast(self, content):
        if content["type"] == "api_request":
            self.set_goal(content["payload"]["task"])
        elif content["type"] == "memory_response":
            if content["payload"]["result"]:
                print(f"INFO: {self.name} found a plan in memory!")
                self.current_plan = content["payload"]["result"]
                self.execute_next_step()
            else:
                print(f"INFO: {self.name} found no plan in memory. Creating a new one.")
                self.create_plan(content["payload"]["query"])
        elif content["type"] in ["action_result", "tool_result"]:
            print(f"INFO: {self.name} received result: {content['payload']['result']}")
            # In a real system, this result would be processed.
            self.execute_next_step()


class SelfImprovementModule:
    """Produces human-reviewable suggestions based on the run log.

    This module does not modify source code. It writes a suggestions file that a
    developer can review and apply manually.
    """

    def __init__(self, module_name, global_workspace, output_path="self_improvement_suggestions.md"):
        self.name = module_name
        self.workspace = global_workspace
        self.output_path = output_path

    def receive_broadcast(self, content):
        if content["type"] == "request_self_improvement_suggestions":
            self._write_suggestions()

    def _write_suggestions(self):
        log = self.workspace.broadcast_log
        counts = {}
        for e in log:
            counts[e["type"]] = counts.get(e["type"], 0) + 1

        lines = [
            "# Self-improvement suggestions (human review)",
            "",
            "This is a sandbox demo. Suggestions are informational only.",
            "",
            "## Observations", 
            json.dumps(counts, indent=2, sort_keys=True),
            "",
            "## Suggestions", 
            "- Add stricter schema validation for actions and tool params.",
            "- Persist successful plans with versioned schemas for forward compatibility.",
            "- Add unit tests for the sandbox DOM (type_text/click/read_text).",
        ]
        with open(self.output_path, "w", encoding="utf-8") as f:
            f.write("\n".join(lines) + "\n")

        self.workspace.broadcast(
            self.name,
            "self_improvement_suggestions_written",
            {"path": self.output_path},
        )

class APIServerModule:
    """Simulates an API endpoint to receive tasks from the outside world."""
    def __init__(self, module_name, global_workspace):
        self.name = module_name
        self.workspace = global_workspace

    def receive_request(self, task_description):
        print(f"INFO: {self.name} received API request: '{task_description}'")
        self.workspace.broadcast(self.name, "api_request", {"task": task_description})

    def receive_broadcast(self, content):
        pass # This module only sends requests, it doesn't act on broadcasts

# --- Main AGI System ---

class AGI_Browser:
    """The integrated AGI system."""
    def __init__(self):
        self.workspace = GlobalWorkspace()

        self.vault = SandboxVault(reset=True)
        
        # Initialize all cognitive and interaction modules
        self.api_server = APIServerModule("APIServer", self.workspace)
        self.planner = GoalPlannerModule("GoalPlanner", self.workspace)
        self.memory = LongTermMemoryModule("LongTermMemory", self.workspace)
        self.web_module = WebInteractionModule("WebInteraction", self.workspace, self.vault)
        self.tool_module = ToolUseModule("ToolUse", self.workspace, self.vault)
        self.self_improve = SelfImprovementModule("SelfImprove", self.workspace)

        # Subscribe modules to the global workspace
        self.workspace.subscribe("GoalPlanner", self.planner)
        self.workspace.subscribe("LongTermMemory", self.memory)
        self.workspace.subscribe("WebInteraction", self.web_module)
        self.workspace.subscribe("ToolUse", self.tool_module)
        self.workspace.subscribe("SelfImprove", self.self_improve)

    def run_simulation(self):
        print("--- AGI BROWSER SIMULATION START ---")
        
        # --- SCENARIO 1: Use a tool ---
        print("\n\n--- SCENARIO 1: FULFILL API REQUEST USING A TOOL ---")
        self.api_server.receive_request("calculate 10 * 5")
        time.sleep(0.2) # Allow time for processing

        # --- SCENARIO 2: Use the web browser and learn ---
        print("\n\n--- SCENARIO 2: FULFILL API REQUEST USING WEB BROWSER & STORE PLAN ---")
        # Simulate loading a search engine page
        initial_page = [{"id": "search_box", "type": "input"}, {"id": "search_btn", "type": "button", "text": "Search"}]
        self.web_module.load_page(initial_page)
        time.sleep(0.1)
        self.api_server.receive_request("find the weather in london")
        time.sleep(0.4) # Allow time for web interaction simulation

        # --- SCENARIO 3: Use learned plan from memory ---
        print("\n\n--- SCENARIO 3: FULFILL SAME REQUEST USING MEMORY ---")
        self.api_server.receive_request("find the weather in london")
        time.sleep(0.2)

        # --- SCENARIO 4: Simulated account creation (local vault only) ---
        print("\n\n--- SCENARIO 4: SIMULATED ACCOUNT CREATION (SANDBOX ONLY) ---")
        signup_page = [
            {"id": "username", "type": "input", "text": ""},
            {"id": "password", "type": "input", "text": ""},
            {"id": "submit_signup", "type": "button", "text": "Create account"},
        ]
        self.web_module.load_page(signup_page)
        self.api_server.receive_request("create sandbox account")
        time.sleep(0.3)

        # --- SCENARIO 5: Simulated token issuance (not a real API key) ---
        print("\n\n--- SCENARIO 5: ISSUE SANDBOX TOKEN (LOCAL ONLY) ---")
        self.api_server.receive_request("issue sandbox token")
        time.sleep(0.2)

        # --- SCENARIO 6: Self-improvement suggestions (no self-modifying code) ---
        print("\n\n--- SCENARIO 6: GENERATE SELF-IMPROVEMENT SUGGESTIONS (HUMAN REVIEW) ---")
        self.workspace.broadcast("APIServer", "request_self_improvement_suggestions", {})
        time.sleep(0.1)

        # --- SCENARIO 7: MULTI-PAGE SITE NAVIGATION & BUTTON INTERACTION ---
        print("\n\n--- SCENARIO 7: MULTI-PAGE SITE NAVIGATION & BUTTON INTERACTION ---")
        site = {
            'home': {
                'elements': [
                    {'id': 'to_signup', 'type': 'link', 'text': 'Sign up', 'href': 'signup'},
                    {'id': 'alert_btn', 'type': 'button', 'text': 'Ping', 'on_click': 'increment_counter'},
                ]
            },
            'signup': {
                'elements': [
                    {'id': 'username', 'type': 'input'},
                    {'id': 'password', 'type': 'input'},
                    {'id': 'submit', 'type': 'button', 'text': 'Create', 'action': 'submit', 'on_submit': 'create_account', 'success_page': 'signup_success'},
                ]
            },
            'signup_success': {
                'elements': [
                    {'id': 'success_msg', 'type': 'text', 'text': 'Account created successfully!'},
                    {'id': 'confirm_btn', 'type': 'button', 'text': 'Confirm', 'data_target': 'home'},
                ]
            }
        }
        self.web_module.load_site(site, start_page='home')
        time.sleep(0.1)
        # click link to signup
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'click', 'element_id': 'to_signup'})
        time.sleep(0.1)
        # press ping button on home to increment counter
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'click', 'element_id': 'alert_btn'})
        time.sleep(0.1)
        # fill signup
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'type_text', 'element_id': 'username', 'text': 'multi_user'})
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'type_text', 'element_id': 'password', 'text': '(redacted)'})
        time.sleep(0.1)
        # submit form
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'click', 'element_id': 'submit'})
        time.sleep(0.1)
        # click confirm to return home
        self.workspace.broadcast('TestRunner', 'execute_web_action', {'type': 'click', 'element_id': 'confirm_btn'})
        time.sleep(0.1)

        print("\n--- AGI BROWSER SIMULATION COMPLETE ---")


# --- Simulation ---
if __name__ == "__main__":
    agi_browser = AGI_Browser()
    agi_browser.run_simulation()

