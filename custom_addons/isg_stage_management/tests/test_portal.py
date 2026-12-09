import re

from odoo.tests import HttpCase, tagged


@tagged('post_install', '-at_install')
class TestIsgStagePortal(HttpCase):

    @classmethod
    def setUpClass(cls):
        super().setUpClass()
        cls.company = cls.env['res.partner'].create({'name': 'Portail SA', 'is_company': True})
        cls.other = cls.env['res.partner'].create({'name': 'Autre SA', 'is_company': True})
        cls.job = cls.env['hr.job'].create({'name': 'Stage Portail', 'partner_company_id': cls.company.id})
        cls.other_job = cls.env['hr.job'].create({'name': 'Stage Secret', 'partner_company_id': cls.other.id})
        cls.applicant = cls.env['hr.applicant'].create({
            'partner_name': 'Candidat Visible', 'email_from': 'cv@test.tn', 'job_id': cls.job.id})
        cls.other_applicant = cls.env['hr.applicant'].create({
            'partner_name': 'Candidat Cache', 'job_id': cls.other_job.id})
        cls.agreement = cls.env['isg.stage.agreement'].create({
            'applicant_id': cls.applicant.id, 'subject': 'Sujet portail',
            'start_date': '2027-02-01', 'end_date': '2027-03-01', 'supervisor': 'Enc'})
        cls.user = cls.env['res.users'].with_context(no_reset_password=True).create({
            'name': 'Contact Portail', 'login': 'portail_sa', 'password': 'portail_sa',
            'email': 'contact@portail.tn',
            'partner_id': cls.env['res.partner'].create({
                'name': 'Contact Portail', 'parent_id': cls.company.id}).id,
            'group_ids': [(6, 0, [cls.env.ref('base.group_portal').id])],
        })

    def _csrf(self):
        page = self.url_open('/my/stage/offers/%d' % self.job.id)
        match = re.search(r'name="csrf_token" value="([^"]+)"', page.text)
        self.assertTrue(match, "jeton CSRF introuvable dans le formulaire")
        return match.group(1)

    def test_portal_pages(self):
        self.authenticate('portail_sa', 'portail_sa')
        home = self.url_open('/my')
        self.assertEqual(home.status_code, 200)
        self.assertIn('/my/stage/offers', home.text)

        offers = self.url_open('/my/stage/offers')
        self.assertEqual(offers.status_code, 200)
        self.assertIn('Stage Portail', offers.text)
        self.assertNotIn('Stage Secret', offers.text)

        detail = self.url_open('/my/stage/offers/%d' % self.job.id)
        self.assertEqual(detail.status_code, 200)
        self.assertIn('Candidat Visible', detail.text)

        applicants = self.url_open('/my/stage/applicants')
        self.assertIn('Candidat Visible', applicants.text)
        self.assertNotIn('Candidat Cache', applicants.text)

        agreements = self.url_open('/my/stage/agreements')
        self.assertIn(self.agreement.name, agreements.text)

    def test_portal_cannot_open_foreign_offer(self):
        self.authenticate('portail_sa', 'portail_sa')
        resp = self.url_open('/my/stage/offers/%d' % self.other_job.id)
        self.assertNotIn('Stage Secret', resp.text)
        self.assertNotIn('Candidat Cache', resp.text)

    def test_portal_can_update_own_offer(self):
        self.authenticate('portail_sa', 'portail_sa')
        resp = self.url_open('/my/stage/offers/%d/update' % self.job.id, data={
            'csrf_token': self._csrf(),
            'name': 'Stage Portail V2', 'isg_city': 'Tunis', 'no_of_recruitment': '3',
        })
        self.assertEqual(resp.status_code, 200)
        self.job.invalidate_recordset()
        self.assertEqual(self.job.name, 'Stage Portail V2')
        self.assertEqual(self.job.isg_city, 'Tunis')
        self.assertEqual(self.job.no_of_recruitment, 3)

    def test_portal_cannot_update_foreign_offer(self):
        self.authenticate('portail_sa', 'portail_sa')
        self.url_open('/my/stage/offers/%d/update' % self.other_job.id, data={
            'csrf_token': self._csrf(), 'name': 'Piratage'})
        self.other_job.invalidate_recordset()
        self.assertEqual(self.other_job.name, 'Stage Secret')

    def test_agreement_pdf_download(self):
        self.authenticate('portail_sa', 'portail_sa')
        resp = self.url_open('/my/stage/agreements/%d/pdf' % self.agreement.id)
        self.assertEqual(resp.status_code, 200)
        self.assertEqual(resp.headers.get('Content-Type'), 'application/pdf')
        # En mode test, Odoo renvoie le HTML du rapport au lieu du PDF binaire.
        self.assertTrue(
            resp.content.startswith(b'%PDF') or b'CONVENTION DE STAGE' in resp.content)

