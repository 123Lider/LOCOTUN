import unittest
from backend.app import rewrite_public_body

PREFIX = '/md-tahsen/sms-reader'

class RewriteRegressionTests(unittest.TestCase):
    def test_javascript_source_is_byte_preserved(self):
        source = b'''<html><head></head><body><script>const x = /[&<>"']/g; /* APP TOAST */ fetch("/api/dashboard");</script></body></html>'''
        result = rewrite_public_body(source, 'text/html; charset=utf-8', PREFIX).decode()
        self.assertIn('/[&<>"' + "'" + ']/g', result)
        self.assertIn('/* APP TOAST */', result)
        self.assertNotIn(PREFIX + r'/[&<>"\']/g', result)
        self.assertNotIn(PREFIX + '/* APP TOAST */', result)

    def test_html_attributes_are_rewritten(self):
        source = b'<link href="/static/app.css"><img src="/images/logo.svg"><script src="/static/app.js"></script>'
        result = rewrite_public_body(source, 'text/html', PREFIX).decode()
        self.assertIn('href="/md-tahsen/sms-reader/static/app.css"', result)
        self.assertIn('src="/md-tahsen/sms-reader/images/logo.svg"', result)

    def test_css_urls_and_imports_but_not_comments(self):
        source = b'/* url(/keep/comment.png) */ body{background:url("/img/bg.png")} @import "/css/base.css";'
        result = rewrite_public_body(source, 'text/css; charset=utf-8', PREFIX).decode()
        self.assertIn('url(/keep/comment.png)', result)
        self.assertIn('url("/md-tahsen/sms-reader/img/bg.png")', result)
        self.assertIn('@import "/md-tahsen/sms-reader/css/base.css"', result)

    def test_javascript_content_type_is_untouched(self):
        source = b'const r = /[&<>"\']/g; /* APP TOAST */ fetch("/api/dashboard");'
        self.assertEqual(rewrite_public_body(source, 'application/javascript', PREFIX), source)

if __name__ == '__main__':
    unittest.main()
