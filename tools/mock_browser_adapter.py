"""Mock browser adapter that mimics a Playwright/Selenium interface for safe simulation.

This adapter is purely local and deterministic. It does NOT open real browsers or
perform network I/O. Use it in tests or simulations.
"""
from typing import Dict, Any

class MockPage:
    def __init__(self, site_map, current_id):
        self.site_map = site_map
        self.current_id = current_id
        self.dom = {el['id']: el.copy() for el in site_map.get(current_id, {}).get('elements', [])}
        self.values = {}

    def goto(self, page_id: str):
        if page_id in self.site_map:
            self.current_id = page_id
            self.dom = {el['id']: el.copy() for el in self.site_map[page_id]['elements']}
            return True
        return False

    def click(self, element_id: str) -> Dict[str, Any]:
        el = self.dom.get(element_id)
        if not el:
            return {'ok': False, 'error': 'element_not_found'}
        if el.get('type') == 'link' and el.get('href'):
            self.goto(el['href'])
            return {'ok': True, 'action': 'navigate', 'target': el['href']}
        if el.get('type') == 'button':
            # simulate onclick behaviors
            if el.get('on_click') == 'increment_counter':
                cnt = self.values.get('__counter__', 0) + 1
                self.values['__counter__'] = cnt
                return {'ok': True, 'action': 'increment', 'counter': cnt}
            if el.get('action') == 'submit' and el.get('on_submit') == 'create_account':
                username = self.values.get('username')
                password = self.values.get('password')
                if not username or not password:
                    return {'ok': False, 'error': 'missing_fields'}
                return {'ok': True, 'action': 'create_account', 'username': username}
            # other buttons: no-op
            return {'ok': True, 'action': 'clicked'}
        return {'ok': False, 'error': 'unknown_click'}

    def fill(self, element_id: str, text: str):
        el = self.dom.get(element_id)
        if not el or el.get('type') != 'input':
            return {'ok': False, 'error': 'element_not_input'}
        self.values[element_id] = text
        return {'ok': True}

    def text(self, element_id: str):
        el = self.dom.get(element_id)
        if not el:
            return None
        return el.get('text')

class MockBrowser:
    def __init__(self, site_map: Dict[str, Any]):
        self.site_map = site_map
        self.page = MockPage(site_map, 'home')

    def new_page(self):
        return self.page


if __name__ == '__main__':
    # quick demo
    site = {
        'home': {'elements': [{'id': 'to_signup', 'type': 'link', 'href': 'signup'}]},
        'signup': {'elements': [{'id': 'username', 'type': 'input'}, {'id': 'submit', 'type': 'button', 'action': 'submit', 'on_submit': 'create_account'}]}
    }
    b = MockBrowser(site)
    p = b.new_page()
    print('goto signup:', p.goto('signup'))
    print('fill username:', p.fill('username', 'demo'))
    print('click submit:', p.click('submit'))
