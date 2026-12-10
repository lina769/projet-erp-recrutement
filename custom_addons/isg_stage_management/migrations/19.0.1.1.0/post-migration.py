from odoo import SUPERUSER_ID, api


def migrate(cr, version):
    """Pondération 70/20/10 : recalcule le score des candidatures existantes."""
    env = api.Environment(cr, SUPERUSER_ID, {})
    applicants = env['hr.applicant'].with_context(active_test=False).search(
        [('job_id', '!=', False)])
    applicants._compute_isg_matching()
