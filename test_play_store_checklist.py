import os
import sys
import time
import json
import io
import csv
import struct
import unittest
from urllib.parse import urlparse

import app
from app import app as flask_app, db, User, Expense, Income, Bill, Goal, Budget, limiter

class FullPlayStoreAudit(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        flask_app.config['TESTING'] = True
        flask_app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///:memory:'
        flask_app.config['WTF_CSRF_ENABLED'] = False
        limiter.enabled = False
        with flask_app.app_context():
            db.create_all()

    def setUp(self):
        self.client = flask_app.test_client()
        with flask_app.app_context():
            db.session.remove()
            db.drop_all()
            db.create_all()
            u = User(name='Audit User', email='audit@example.com', password_hash='dummy')
            db.session.add(u)
            db.session.commit()
            self.user_id = u.id

        with self.client.session_transaction() as sess:
            sess['user_id'] = self.user_id
            sess.permanent = True

    # 1. JavaScript / ServiceWorker syntax
    def test_01_javascript_syntax(self):
        js_files = ['static/js/main.js', 'static/sw.js']
        for jf in js_files:
            self.assertTrue(os.path.exists(jf), f"File {jf} should exist")
            ret = os.system(f'node -c "{jf}"')
            self.assertEqual(ret, 0, f"JavaScript file {jf} failed syntax validation")

    # 2. Check for broken links or routes
    def test_02_all_routes_and_links(self):
        self.client.post('/add', data={'description': 'Groceries', 'amount': '50.00', 'category': 'Food', 'date': '2026-11-20'}, follow_redirects=True)
        self.client.post('/add-income', data={'description': 'Salary', 'amount': '3000.00', 'category': 'Salary', 'date': '2026-11-01'}, follow_redirects=True)
        self.client.post('/add-bill', data={'name': 'Rent', 'amount': '1000.00', 'category': 'Housing', 'due_date': '2026-11-25', 'recurring': 'Monthly'}, follow_redirects=True)
        self.client.post('/add-goal', data={'title': 'Car', 'target_amount': '5000.00', 'current_amount': '1500.00', 'category': 'Vehicle'}, follow_redirects=True)
        self.client.post('/add-budget', data={'category': 'Food', 'monthly_limit': '400.00'}, follow_redirects=True)

        routes = [
            '/dashboard', '/expenses', '/incomes', '/bills',
            '/goals', '/budgets', '/settings', '/privacy', '/terms',
            '/delete-account-request', '/.well-known/assetlinks.json',
            '/manifest.json', '/sw.js'
        ]
        for r in routes:
            res = self.client.get(r)
            self.assertEqual(res.status_code, 200, f"Route {r} returned {res.status_code}")

    # 3. Button and forms expected actions
    def test_03_buttons_and_actions(self):
        with flask_app.app_context():
            bill = Bill(user_id=self.user_id, name='Electricity', amount=80.0, category='Utilities', due_date='2026-12-01', recurring='Monthly', is_paid=False)
            goal = Goal(user_id=self.user_id, title='Laptop', target_amount=1500.0, current_amount=500.0, category='Tech & Electronics')
            db.session.add(bill)
            db.session.add(goal)
            db.session.commit()
            bill_id = bill.id
            goal_id = goal.id

        res = self.client.post(f'/toggle-bill/{bill_id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        with flask_app.app_context():
            b = db.session.get(Bill, bill_id)
            self.assertTrue(b.is_paid)

        res = self.client.post(f'/update-goal/{goal_id}', data={'current_amount': '950.00'}, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        with flask_app.app_context():
            g = db.session.get(Goal, goal_id)
            self.assertEqual(g.current_amount, 950.00)

    # 4. Form input validation
    def test_04_form_input_validation(self):
        # Negative expense
        res = self.client.post('/add', data={'description': 'Bad', 'amount': '-10.00', 'category': 'Food'}, follow_redirects=True)
        self.assertIn(b'valid positive amount', res.data)

        # NaN expense
        res = self.client.post('/add', data={'description': 'Bad', 'amount': 'abc', 'category': 'Food'}, follow_redirects=True)
        self.assertIn(b'valid positive amount', res.data)

        # Empty description
        res = self.client.post('/add', data={'description': '', 'amount': '10.00', 'category': 'Food'}, follow_redirects=True)
        self.assertIn(b'description is required', res.data.lower())

        # Invalid date
        res = self.client.post('/add', data={'description': 'Date Bad', 'amount': '10.00', 'category': 'Food', 'date': '2023-02-29'}, follow_redirects=True)
        self.assertIn(b'valid date', res.data.lower())

    # 6. Network request failure and error handling
    def test_06_error_handling(self):
        # 404 redirects gracefully to dashboard
        res = self.client.get('/edit/999999', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'could not be found', res.data)

    # 7. Images, icons, assets
    def test_07_assets_and_icons(self):
        for icon_path, expected_dim in [('static/icons/icon-192.png', (192, 192)), ('static/icons/icon-512.png', (512, 512))]:
            self.assertTrue(os.path.exists(icon_path))
            with open(icon_path, 'rb') as f:
                header = f.read(24)
                self.assertEqual(header[:8], b'\x89PNG\r\n\x1a\n', f"{icon_path} is not valid PNG")
                w, h = struct.unpack('>LL', header[16:24])
                self.assertEqual((w, h), expected_dim, f"{icon_path} dimensions mismatch")

        res_css = self.client.get('/static/css/style.css')
        self.assertEqual(res_css.status_code, 200)
        res_js = self.client.get('/static/js/main.js')
        self.assertEqual(res_js.status_code, 200)

    # 8. Responsive layout & viewport
    def test_08_responsive_layout(self):
        res = self.client.get('/dashboard')
        self.assertIn(b'name="viewport"', res.data)
        self.assertIn(b'viewport-fit=cover', res.data)
        self.assertIn(b'mobile-bottom-nav', res.data)

    # 9. Accessibility
    def test_09_accessibility(self):
        res_exp = self.client.get('/expenses')
        html_exp = res_exp.data.decode('utf-8')
        self.assertIn('aria-label="Search expenses"', html_exp)
        self.assertIn('aria-label="Filter expenses by category"', html_exp)

        res_inc = self.client.get('/incomes')
        html_inc = res_inc.data.decode('utf-8')
        self.assertIn('aria-label="Search incomes"', html_inc)
        self.assertIn('aria-label="Filter incomes by category"', html_inc)

        res_dash = self.client.get('/dashboard')
        html_dash = res_dash.data.decode('utf-8')
        self.assertIn('aria-label="Close dialog"', html_dash)
        self.assertIn('aria-label="Close expense modal"', html_dash)

    # 10. Page loading performance
    def test_10_performance(self):
        for p in ['/dashboard', '/expenses', '/incomes', '/bills', '/goals', '/budgets']:
            t0 = time.time()
            res = self.client.get(p)
            elapsed_ms = (time.time() - t0) * 1000
            self.assertEqual(res.status_code, 200)
            self.assertLess(elapsed_ms, 150, f"Page {p} took {elapsed_ms:.1f}ms, expected < 150ms")

    # 13. API error states and tenant protection
    def test_13_tenant_isolation(self):
        with flask_app.app_context():
            exp = Expense(user_id=self.user_id, description='Audit Private', amount=99.0, category='General', date='2026-11-20')
            u2 = User(name='User Two', email='user2_audit@example.com', password_hash='hash')
            db.session.add(exp)
            db.session.add(u2)
            db.session.commit()
            exp_id = exp.id
            u2_id = u2.id

        # Switch to User 2 session
        with self.client.session_transaction() as sess:
            sess['user_id'] = u2_id

        # User 2 tries to delete User 1's expense -> redirected with 404 handled gracefully
        res = self.client.post(f'/delete/{exp_id}', follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'could not be found', res.data)

        # Verify expense still exists
        with flask_app.app_context():
            exp_check = db.session.get(Expense, exp_id)
            self.assertIsNotNone(exp_check)
            self.assertEqual(exp_check.description, 'Audit Private')

    # 14. Empty states
    def test_14_empty_states(self):
        with flask_app.app_context():
            fresh_user = User(name='Fresh User', email='fresh_empty@example.com', password_hash='hash')
            db.session.add(fresh_user)
            db.session.commit()
            f_uid = fresh_user.id

        with self.client.session_transaction() as sess:
            sess['user_id'] = f_uid

        res = self.client.get('/expenses')
        self.assertIn(b'No expenses recorded yet', res.data)
        res_bills = self.client.get('/bills')
        self.assertIn(b'No bills or subscriptions tracked yet', res_bills.data)

    # 16. Authentication & Protected Routes
    def test_16_authentication(self):
        with self.client.session_transaction() as sess:
            sess.clear()

        protected = ['/dashboard', '/expenses', '/incomes', '/bills', '/goals', '/budgets', '/settings', '/export-csv']
        for p in protected:
            res = self.client.get(p)
            self.assertEqual(res.status_code, 302)
            self.assertIn('/login', res.headers.get('Location', ''))

    # 17. PWA requirements & assetlinks
    def test_17_pwa_requirements(self):
        res_man = self.client.get('/manifest.json')
        self.assertEqual(res_man.status_code, 200)
        manifest = json.loads(res_man.data.decode('utf-8'))
        self.assertIn('name', manifest)
        self.assertIn('short_name', manifest)
        self.assertEqual(manifest['display'], 'standalone')
        self.assertEqual(manifest['start_url'], '/')
        self.assertGreaterEqual(len(manifest['icons']), 2)

        res_links = self.client.get('/.well-known/assetlinks.json')
        self.assertEqual(res_links.status_code, 200)
        links = json.loads(res_links.data.decode('utf-8'))
        self.assertIsInstance(links, list)
        self.assertGreaterEqual(len(links), 1)

    # 18. Service worker
    def test_18_service_worker(self):
        res_sw = self.client.get('/sw.js')
        self.assertEqual(res_sw.status_code, 200)
        self.assertEqual(res_sw.headers.get('Service-Worker-Allowed'), '/')
        sw_code = res_sw.data.decode('utf-8')
        self.assertIn('caches.match', sw_code)
        self.assertIn('text/html', sw_code)

    # 19. Metadata
    def test_19_metadata(self):
        guest_client = flask_app.test_client()
        for p in ['/login', '/register', '/privacy', '/terms']:
            res = guest_client.get(p)
            html = res.data.decode('utf-8')
            self.assertIn('<meta name="description"', html)
            self.assertIn('<title>', html)
            self.assertIn('rel="shortcut icon"', html)

    # 20. End-to-end user journey
    def test_20_end_to_end_journey(self):
        journey_client = flask_app.test_client()

        # 1. Sign up
        res = journey_client.post('/register', data={
            'name': 'E2E Hero',
            'email': 'e2e_hero_run@example.com',
            'password': 'StrongPassword123!',
            'confirm_password': 'StrongPassword123!'
        }, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        self.assertIn(b'E2E Hero', res.data)

        # 2. Add income
        res = journey_client.post('/add-income', data={
            'description': 'Main Salary',
            'amount': '4500.00',
            'category': 'Salary',
            'date': '2026-11-01',
            'source': 'Bank Transfer'
        }, follow_redirects=True)
        self.assertIn(b'Main Salary', res.data)

        # 3. Add expense
        res = journey_client.post('/add', data={
            'description': 'Target Shopping',
            'amount': '120.50',
            'category': 'Shopping',
            'date': '2026-11-15',
            'payment_method': 'Card'
        }, follow_redirects=True)
        self.assertIn(b'Target Shopping', res.data)

        # 4. Add bill
        res = journey_client.post('/add-bill', data={
            'name': 'WiFi Fiber',
            'amount': '75.00',
            'category': 'Utilities',
            'due_date': '2026-11-28',
            'recurring': 'Monthly'
        }, follow_redirects=True)
        self.assertIn(b'WiFi Fiber', res.data)

        # 5. Add goal
        res = journey_client.post('/add-goal', data={
            'title': 'New Laptop',
            'target_amount': '1200.00',
            'current_amount': '300.00',
            'category': 'Tech & Electronics'
        }, follow_redirects=True)
        self.assertIn(b'New Laptop', res.data)

        # 6. Add budget
        res = journey_client.post('/add-budget', data={
            'category': 'Shopping',
            'monthly_limit': '250.00'
        }, follow_redirects=True)
        self.assertIn(b'Shopping', res.data)

        # 7. Check Dashboard metrics
        res_dash = journey_client.get('/dashboard')
        self.assertEqual(res_dash.status_code, 200)
        self.assertIn(b'Health Score', res_dash.data)
        self.assertIn(b'Daily Spending Allowance', res_dash.data)

        # 8. Export CSV
        res_csv = journey_client.get('/export-csv')
        self.assertEqual(res_csv.status_code, 200)
        self.assertIn(b'Target Shopping', res_csv.data)
        self.assertIn(b'Main Salary', res_csv.data)

        # 9. Update Profile in Settings
        res_set = journey_client.post('/settings', data={
            'action': 'update_profile',
            'name': 'E2E Hero Updated',
            'email': 'e2e_hero_updated@example.com'
        }, follow_redirects=True)
        self.assertIn(b'Profile updated successfully', res_set.data)

        # 10. Logout
        res_out = journey_client.post('/logout', follow_redirects=True)
        self.assertEqual(res_out.status_code, 200)
        self.assertIn(b'Sign In', res_out.data)

if __name__ == '__main__':
    unittest.main()
