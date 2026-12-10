{
    'name': 'ISG Stage Management',
    'version': '19.0.1.1.0',
    'summary': 'Conventions de stage, matching candidats/offres et portail des entreprises partenaires',
    'description': """
Module de gestion des stages (ISG Sousse)
=========================================
* Compétences et score de matching candidat / offre
* Conventions de stage (brouillon, envoyée, signée, terminée) avec chatter
* Bouton « Générer la convention » relié au workflow n8n n°2 (webhook)
* Impression de la convention en PDF
* Tableau de matching : candidats par offre avec leur score
* Portail des entreprises partenaires (offres, candidats) et des étudiants (conventions)
    """,
    'category': 'Human Resources/Recruitment',
    'author': 'ISG Sousse',
    'license': 'LGPL-3',
    'depends': [
        'base',
        'mail',
        'portal',
        'web',
        'hr_recruitment',
        'website_hr_recruitment',
    ],
    'data': [
        'security/security.xml',
        'security/ir.model.access.csv',
        'data/sequence_data.xml',
        'data/skill_data.xml',
        'report/report_agreement.xml',
        'views/skill_views.xml',
        'views/internship_agreement_views.xml',
        'views/matching_views.xml',
        'views/menus.xml',
        'views/portal_templates.xml',
    ],
    'installable': True,
    'application': True,
}
