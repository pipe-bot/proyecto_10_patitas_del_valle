from django.contrib.admin.apps import AdminConfig


class PanelConfig(AdminConfig):
    default_site = "pr_patitas.panel.Panel"
