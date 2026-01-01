"""Run a demo using the MockBrowser adapter to simulate navigation and button clicks."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(__file__)))
from tools.mock_browser_adapter import MockBrowser

site = {
    'home': {'elements': [
        {'id': 'to_signup', 'type': 'link', 'text': 'Sign up', 'href': 'signup'},
        {'id': 'ping', 'type': 'button', 'text': 'Ping', 'on_click': 'increment_counter'},
    ]},
    'signup': {'elements': [
        {'id': 'username', 'type': 'input'},
        {'id': 'password', 'type': 'input'},
        {'id': 'create', 'type': 'button', 'action': 'submit', 'on_submit': 'create_account', 'success_page': 'success'},
    ]},
    'success': {'elements': [
        {'id': 'msg', 'type': 'text', 'text': 'Account created!'},
    ]}
}

if __name__ == '__main__':
    print('== Mock Browser Demo ==')
    b = MockBrowser(site)
    p = b.new_page()
    print('Current page:', p.current_id)
    print('Click to_signup ->', p.click('to_signup'))
    print('Now page:', p.current_id)
    print('Fill username ->', p.fill('username', 'demo_user'))
    print('Fill password ->', p.fill('password', '(redacted)'))
    print('Click create ->', p.click('create'))
    print('After create, current page:', p.current_id)
    print('Success message:', p.text('msg'))
    print('Ping:', p.click('ping'))
    print('Ping again:', p.click('ping'))
