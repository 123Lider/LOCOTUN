import ipaddress
import unittest
from types import SimpleNamespace
from starlette.requests import Request
import backend.app as app


def request(host, client='127.0.0.1', forwarded_host=None):
    headers = [(b'host', host.encode())]
    if forwarded_host:
        headers.append((b'x-forwarded-host', forwarded_host.encode()))
    scope = {'type':'http','method':'GET','path':'/','headers':headers,
             'client':(client,1234),'scheme':'http','query_string':b''}
    return Request(scope)

class HostPolicyTests(unittest.TestCase):
    def setUp(self):
        self.hosts = app.TRUSTED_HOSTS[:]
        self.proxies = app.TRUSTED_PROXY_NETWORKS[:]
        self.allowlist_enforced = app.HOST_ALLOWLIST_ENFORCED
        app.TRUSTED_HOSTS[:] = ['localhost','127.0.0.1','public.example.test']
        app.TRUSTED_PROXY_NETWORKS[:] = [ipaddress.ip_network('127.0.0.1/32')]
        app.HOST_ALLOWLIST_ENFORCED = False

    def tearDown(self):
        app.TRUSTED_HOSTS[:] = self.hosts
        app.TRUSTED_PROXY_NETWORKS[:] = self.proxies
        app.HOST_ALLOWLIST_ENFORCED = self.allowlist_enforced

    def test_localhost_and_configured_public_host(self):
        self.assertEqual(app.request_origin(request('localhost')), 'http://localhost')
        self.assertEqual(app.request_origin(request('public.example.test')), 'http://public.example.test')

    def test_any_valid_development_host_is_current_origin(self):
        self.assertEqual(app.request_origin(request('evil.example:8443', client='10.0.0.5')), 'http://evil.example:8443')
        self.assertTrue(app._host_is_allowed('dashboard.tunnel.test', '/dashboard'))
        self.assertTrue(app._host_is_allowed('gateway.tunnel.test', '/user/project'))

    def test_malformed_host_rejected(self):
        with self.assertRaises(Exception): app.request_origin(request('evil.example@attacker.test'))
        self.assertFalse(app._host_is_allowed('bad host', '/dashboard'))

    def test_forwarded_host_requires_trusted_proxy(self):
        self.assertEqual(app.request_origin(request('localhost', client='10.0.0.5', forwarded_host='evil.example')), 'http://localhost')
        self.assertEqual(app.request_origin(request('localhost', forwarded_host='public.example.test')), 'http://public.example.test')

    def test_arbitrary_dynamic_host_and_trusted_forwarding(self):
        self.assertEqual(app.request_origin(request('random.trycloudflare.com')), 'http://random.trycloudflare.com')
        self.assertEqual(
            app.request_origin(request('localhost', forwarded_host='dynamic.example.test')),
            'http://dynamic.example.test'
        )
        # An untrusted peer cannot replace the actual request host.
        self.assertEqual(
            app.request_origin(request('random.trycloudflare.com', client='10.0.0.5', forwarded_host='attacker.test')),
            'http://random.trycloudflare.com'
        )

if __name__ == '__main__': unittest.main()
